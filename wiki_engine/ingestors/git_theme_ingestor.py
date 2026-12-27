"""Read-only git commit-subject theme aggregator (7d / 30d).

STRICT DISCIPLINE:
- Executes read-only `git log --no-merges --pretty=format:%ad%x1f%s --date=short` ONLY.
- NEVER reads repository source code, diffs, or secret files.
- Sanitizes every commit subject before theme clustering and storage.
- Uses conventional commit scope priority + weighted keyword scoring for accurate
  theme classification.
"""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..sanitizer import SanitizeResult
from ..taxonomy import keyword_present
from .base import BaseIngestor, IngestStats


NOISE_SUBJECT_PATTERNS = (
    re.compile(r"^data:\s*sync\s+leetcode", re.IGNORECASE),
    re.compile(r"^merge\s+(branch|pull\s+request|remote-tracking)", re.IGNORECASE),
    re.compile(r"^chore\(deps\):", re.IGNORECASE),
    re.compile(r"^wip\b", re.IGNORECASE),
)

CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(?:feat|fix|refactor|perf|test|docs|chore|style|ci|build)(?:\(([^)]+)\))?!?:\s*(.*)$",
    re.IGNORECASE,
)

# High-confidence conventional commit scope -> theme slug mapping
SCOPE_TO_THEME: Dict[str, str] = {
    "evals": "ai-evals-and-virtual-replayer",
    "eval": "ai-evals-and-virtual-replayer",
    "grader": "ai-evals-and-virtual-replayer",
    "graders": "ai-evals-and-virtual-replayer",
    "judge": "ai-evals-and-virtual-replayer",
    "replayer": "ai-evals-and-virtual-replayer",
    "vision": "multimodal-vision-and-screen-capture",
    "video": "multimodal-vision-and-screen-capture",
    "screen": "multimodal-vision-and-screen-capture",
    "capture": "multimodal-vision-and-screen-capture",
    "voice": "voice-agent-and-realtime-pipeline",
    "voice-lab": "voice-agent-and-realtime-pipeline",
    "audio": "voice-agent-and-realtime-pipeline",
    "pipecat": "voice-agent-and-realtime-pipeline",
    "livekit": "voice-agent-and-realtime-pipeline",
    "rtc": "voice-agent-and-realtime-pipeline",
    "site": "knowledge-publishing-and-web",
    "web": "knowledge-publishing-and-web",
    "blog": "knowledge-publishing-and-web",
    "docs": "knowledge-publishing-and-web",
    "content": "knowledge-publishing-and-web",
    "home": "knowledge-publishing-and-web",
    "editorial": "knowledge-publishing-and-web",
    "k6": "performance-and-contract-testing",
    "perf": "performance-and-contract-testing",
    "contract": "performance-and-contract-testing",
    "e2e": "performance-and-contract-testing",
    "qa": "performance-and-contract-testing",
    "ws": "websocket-and-high-concurrency",
    "websocket": "websocket-and-high-concurrency",
    "gateway": "websocket-and-high-concurrency",
    "pulsar": "websocket-and-high-concurrency",
    "memory": "companion-agent-and-memory",
    "companion": "companion-agent-and-memory",
    "qq": "companion-agent-and-memory",
    "fish": "companion-agent-and-memory",
    "grounding": "llm-structured-output-and-grounding",
    "schema": "llm-structured-output-and-grounding",
    "outcomes": "llm-structured-output-and-grounding",
    "understanding": "llm-structured-output-and-grounding",
    "ai-core": "llm-structured-output-and-grounding",
    "summary": "llm-structured-output-and-grounding",
}

THEME_RULES: List[Tuple[str, str, str, List[str]]] = [
    (
        "llm-structured-output-and-grounding",
        "LLM 结构化输出容错、自愈重试与确定性 Grounding",
        "ai-agent",
        [
            "json_schema",
            "invalid_json",
            "grounding",
            "truncation",
            "backslash",
            "regex",
            "strict-schema",
            "strict schema",
            "countercheck",
            "outcomes",
            "stage-summary",
            "doc-revision",
            "double_check",
            "自愈重试",
            "未转义引号",
            "优雅降级",
            "优雅裁剪",
            "未决判定",
            "条件核验",
            "原话字面",
            "摘要安全回退",
            "citation",
            "prompt",
            "json",
        ],
    ),
    (
        "ai-evals-and-virtual-replayer",
        "AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）",
        "testing-qa",
        ["evals", "evaluation", "grader", "judge", "replayer", "benchmark", "评测", "实测报告", "calibration"],
    ),
    (
        "multimodal-vision-and-screen-capture",
        "多模态共享屏幕视觉采集、防抖与代表性配图选配",
        "ai-agent",
        ["vision", "video", "screenshot", "visualframe", "subtitle", "scroll settle", "配图", "补图", "投屏视觉", "视频采集", "vlm"],
    ),
    (
        "voice-agent-and-realtime-pipeline",
        "Voice Agent 实时语音链路与模型演进",
        "ai-agent",
        ["voice", "pipecat", "livekit", "mina agent", "speech", "audio", "语音", "voice-benchmark"],
    ),
    (
        "websocket-and-high-concurrency",
        "WebSocket 实时网关性能优化与断线补偿",
        "backend-distributed",
        ["websocket", "topicversion", "resync", "threadless", "gateway", "pulsar", "网关"],
    ),
    (
        "performance-and-contract-testing",
        "性能压测（k6）与接口契约自动化验证",
        "testing-qa",
        ["k6", "contract", "performance", "load", "suite", "e2e", "压测", "契约"],
    ),
    (
        "companion-agent-and-memory",
        "个人伴随式 Agent 与长期记忆实践",
        "ai-agent",
        ["qq", "whale", "companion", "self-learning", "memory", "fish"],
    ),
    (
        "knowledge-publishing-and-web",
        "技术写作发布、可视化图解与个人知识站建设",
        "knowledge-architecture",
        ["publish", "diagram", "article", "post", "homepage", "navigation", "taxonomy", "weekly", "架构流程图", "readme", "editorial", "site"],
    ),
]

THEME_META_BY_SLUG: Dict[str, Tuple[str, str]] = {
    slug: (label, domain) for slug, label, domain, _ in THEME_RULES
}


def classify_commit_theme(subject: str) -> Tuple[str, str, str]:
    """Classify a git commit subject using conventional-scope priority + weighted scoring."""
    raw = (subject or "").strip()
    low = raw.lower()

    scope_bonus_slug: Optional[str] = None
    body_part = low
    m = CONVENTIONAL_COMMIT_RE.match(raw)
    if m:
        raw_scope = (m.group(1) or "").strip().lower()
        body_part = (m.group(2) or "").lower()
        if raw_scope:
            if raw_scope in SCOPE_TO_THEME:
                scope_bonus_slug = SCOPE_TO_THEME[raw_scope]
            else:
                for token in re.split(r"[/,_-]+", raw_scope):
                    if token in SCOPE_TO_THEME:
                        scope_bonus_slug = SCOPE_TO_THEME[token]
                        break

    best_slug = "general-engineering-iteration"
    best_label = "通用工程重构与日常迭代"
    best_domain = "general-engineering"
    best_score = 0

    for slug, label, domain, keywords in THEME_RULES:
        score = 10 if slug == scope_bonus_slug else 0
        for kw in keywords:
            if keyword_present(body_part, kw):
                score += 3 if len(kw) >= 4 else 2
            elif keyword_present(low, kw):
                score += 2
        if score > best_score:
            best_score = score
            best_slug = slug
            best_label = label
            best_domain = domain

    return best_slug, best_label, best_domain


class GitThemeIngestor(BaseIngestor):
    name = "git_theme"

    def ingest_repos(
        self,
        repo_configs: List[Dict[str, Any]],
        reference_date: Optional[date] = None,
    ) -> IngestStats:
        stats = IngestStats(ingestor=self.name)
        prepared: List[Tuple[Dict[str, Any], SanitizeResult]] = []
        ref_day = reference_date or date.today()
        since_30d = (ref_day - timedelta(days=30)).isoformat()
        since_7d = (ref_day - timedelta(days=7)).isoformat()

        global_themes_30d: Dict[str, Dict[str, Any]] = {}
        global_themes_7d: Dict[str, Dict[str, Any]] = {}

        for cfg in repo_configs:
            if not cfg.get("enabled", True):
                continue
            raw_path = cfg.get("resolved_path") or cfg.get("path")
            if not raw_path:
                continue
            repo_path = Path(raw_path)
            alias = str(cfg.get("alias") or repo_path.name).strip()
            if not (repo_path / ".git").exists():
                stats.warnings.append(f"Git repo not found or not a git repository: {alias}")
                continue

            commits_30d = self._read_commit_subjects(repo_path, since_30d, stats, alias)
            commits_7d = [(d, s) for d, s in commits_30d if d >= since_7d]

            for window_label, commits, bucket_map in (
                ("30d", commits_30d, global_themes_30d),
                ("7d", commits_7d, global_themes_7d),
            ):
                if not commits:
                    continue
                by_theme: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
                theme_meta: Dict[str, Tuple[str, str]] = {}
                for cdate, raw_subj in commits:
                    clean_subj = self.sanitizer.sanitize_text(raw_subj).text
                    tslug, tlabel, tdomain = classify_commit_theme(clean_subj)
                    by_theme[tslug].append((cdate, raw_subj))
                    theme_meta[tslug] = (tlabel, tdomain)

                    entry = bucket_map.setdefault(
                        tslug,
                        {
                            "slug": tslug,
                            "label": tlabel,
                            "domain": tdomain,
                            "commits": [],
                            "repos": set(),
                        },
                    )
                    entry["commits"].append((cdate, alias, raw_subj))
                    entry["repos"].add(alias)

                latest_date = max(d for d, _ in commits)
                lines = [
                    f"# 工程提交主题聚合：{alias}（近 {window_label}）",
                    "",
                    f"- 时间窗口：`{since_7d if window_label == '7d' else since_30d}` 至 `{ref_day.isoformat()}`",
                    f"- 有效提交数：{len(commits)} 条（已过滤机械同步记录，且仅采集脱敏后的主题摘要）",
                    "",
                ]
                tags = ["git-theme", window_label, alias]
                for tslug, items in sorted(by_theme.items(), key=lambda kv: -len(kv[1])):
                    tlabel, _ = theme_meta[tslug]
                    tags.append(tslug)
                    lines.append(f"## {tlabel}（{len(items)} 次提交）")
                    lines.append("")
                    for cdate, subj in items[:15]:
                        lines.append(f"- `{cdate}` {subj}")
                    lines.append("")

                summary = (
                    f"{alias} 近 {window_label} 共聚合 {len(commits)} 条工程主题提交，"
                    f"覆盖 {len(by_theme)} 个技术方向。"
                )
                prepared.append(
                    self.prepare_sanitized_record(
                        source_id=f"git:{alias}:{window_label}",
                        source_kind=f"git_theme_{window_label}",
                        title=f"{alias} 近 {window_label} 工程演进主题",
                        source_ref=f"git://{alias}/log/{window_label}",
                        published_at=latest_date,
                        updated_at=ref_day.isoformat(),
                        tags=tags,
                        summary=summary,
                        body_markdown="\n".join(lines).strip(),
                        metadata={
                            "repo_alias": alias,
                            "window": window_label,
                            "commit_count": len(commits),
                            "themes": {k: len(v) for k, v in by_theme.items()},
                        },
                    )
                )

        # Cross-repo engineering theme rollups for 30d (sole git source for cards & blog ideas)
        for tslug, info in global_themes_30d.items():
            commits = info["commits"]
            if not commits:
                continue
            commits_7d_count = len(global_themes_7d.get(tslug, {}).get("commits", []))
            latest_date = max(c[0] for c in commits)
            lines = [
                f"# 跨仓库工程高频主题：{info['label']}",
                "",
                f"- 近 30 天提交频次：{len(commits)} 次（其中近 7 天：{commits_7d_count} 次）",
                f"- 涉及工作区：{', '.join(sorted(info['repos']))}",
                "",
                "## 代表性演进记录（仅脱敏主题）",
                "",
            ]
            for cdate, alias, subj in commits[:20]:
                lines.append(f"- `{cdate}` [{alias}] {subj}")

            prepared.append(
                self.prepare_sanitized_record(
                    source_id=f"git-cluster:{tslug}",
                    source_kind="git_theme_cluster",
                    title=f"高频工程主题：{info['label']}",
                    source_ref=f"git://clusters/{tslug}",
                    published_at=latest_date,
                    updated_at=ref_day.isoformat(),
                    tags=["git-cluster", tslug, info["domain"]] + sorted(info["repos"]),
                    summary=(
                        f"近 30 天高频工程主题「{info['label']}」，"
                        f"累计 {len(commits)} 次有效提交（近 7 天 {commits_7d_count} 次）。"
                    ),
                    body_markdown="\n".join(lines).strip(),
                    domain=info["domain"],
                    metadata={
                        "theme_slug": tslug,
                        "theme_label": info["label"],
                        "commits_30d": len(commits),
                        "commits_7d": commits_7d_count,
                        "repos": sorted(info["repos"]),
                        "sample_subjects": [subj for _, _, subj in commits[:10]],
                    },
                )
            )

        self.flush_prepared_records(prepared, stats)
        return stats

    def _read_commit_subjects(
        self,
        repo_path: Path,
        since_iso: str,
        stats: IngestStats,
        alias: str,
    ) -> List[Tuple[str, str]]:
        try:
            proc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_path),
                    "log",
                    "--no-merges",
                    f"--since={since_iso}",
                    "--pretty=format:%ad\x1f%s",
                    "--date=short",
                    "-n",
                    "200",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            stats.warnings.append(f"Git log failed for {alias}: {exc}")
            return []

        if proc.returncode != 0:
            stats.warnings.append(f"Git log exited {proc.returncode} for {alias}")
            return []

        results: List[Tuple[str, str]] = []
        for line in proc.stdout.splitlines():
            if "\x1f" not in line:
                continue
            cdate, subj = line.split("\x1f", 1)
            subj = subj.strip()
            if not subj:
                continue
            if any(pat.search(subj) for pat in NOISE_SUBJECT_PATTERNS):
                continue
            results.append((cdate.strip(), subj))
        return results
