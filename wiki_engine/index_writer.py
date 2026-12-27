"""Master `vault/INDEX.md` and `vault/LOG.md` atomic writers."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from .config import WikiConfig
from .frontmatter import atomic_write_text
from .store import WikiStore, utc_now_iso


def write_index_md(
    config: WikiConfig,
    store: WikiStore,
    lint_report: Dict[str, Any],
    today: str,
) -> Path:
    """Atomically generate `vault/INDEX.md` — the OKF 0.2 Bundle master index and health overview."""
    stats = store.get_stats()
    pages = store.list_wiki_pages()
    by_type: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for p in pages:
        by_type[p["page_type"]].append(p)

    lines = [
        "---",
        'okf_version: "0.2"',
        'type: "Index"',
        f'title: "{config.wiki_title} — 全局目录与健康巡检"',
        f'updated_at: "{today}"',
        'managed_by: "auto"',
        "locked: false",
        f"health_score: {lint_report['health_score']}",
        "---",
        "",
        f"# {config.wiki_title} — 全局知识目录",
        "",
        "> **编译型 OKF 0.2 个人知识库**：所有 Markdown 卡片均为人类与 AI 共享的一等公民，支持 `[[wikilink]]` 双向跳转、人机分区保护、来源溯源（Provenance）与 SQLite FTS5 毫秒检索。",
        "",
        "## 拓扑与安全脱敏总览",
        "",
        "| 指标 | 数值 |",
        "|---|---|",
        f"| 原始入库来源（已增量哈希追踪） | {stats['sources_total']} 份 |",
        f"| 脱敏清洗拦截总计 | {stats['total_sanitized_redactions']} 处 |",
        f"| 核心概念卡片 (`concepts/`) | {len(by_type['concept'])} 篇 |",
        f"| 工程模式 / 反模式卡片 (`patterns/`) | {len(by_type['pattern'])} 篇 |",
        f"| 个人架构决策 ADR (`decisions/`) | {len(by_type['decision'])} 篇 |",
        f"| 双向关联边数 | {stats['links_total']} 条 |",
        f"| Wiki Lint 健康评分 | **{lint_report['health_score']} / 100** |",
        "",
        "## 核心概念图谱 (`concepts/`)",
        "",
    ]
    for p in by_type["concept"]:
        status_note = " · `draft`" if p.get("status") == "draft" else ""
        lines.append(
            f"- [[{p['page_id']}|{p['title']}]] (`{p['domain']}`{status_note} · {p['sources_count']} 份来源 · 最近活跃 `{p['updated_at']}`)"
        )

    lines.extend(["", "## 可复用工程模式与反模式 (`patterns/`)", ""])
    for p in by_type["pattern"]:
        lines.append(
            f"- [[{p['page_id']}|{p['title']}]] (`{p['domain']}` · {p['sources_count']} 份来源)"
        )

    lines.extend(["", "## 个人架构决策记录 ADR (`decisions/`)", ""])
    for p in by_type["decision"]:
        lines.append(
            f"- [[{p['page_id']}|{p['title']}]] (`{p['domain']}` · {p['sources_count']} 份来源)"
        )

    if by_type["review"] or by_type["draft"] or by_type["checklist"]:
        lines.extend(["", "## 高复利产出（复盘 / 博客工坊 / 避坑清单）", ""])
        for p in by_type["review"] + by_type["draft"] + by_type["checklist"]:
            lines.append(
                f"- [[{p['page_id']}|{p['title']}]] (`{p['page_type']}` · `{p['updated_at']}`)"
            )

    summary = lint_report["summary"]
    lines.extend(
        [
            "",
            "## Wiki 健康巡检摘要 (`lint`)",
            "",
            f"- **健康度评分**：`{lint_report['health_score']}/100`",
            f"- **断链检测**：{summary['broken_links']} 处",
            f"- **磁盘缺失页**：{summary.get('missing_files_on_disk', 0)} 处",
            f"- **未索引文件**：{summary.get('unindexed_vault_files', 0)} 处",
            f"- **孤岛节点**：{summary['orphan_pages']} 处",
            f"- **长期未更新主题（>{config.stale_days} 天）**：{summary['stale_pages']} 处",
            f"- **脱敏泄露复核**：{summary['sanitization_leaks']} 处（目标恒为 0）",
            "",
        ]
    )

    index_path = config.vault_dir / "INDEX.md"
    atomic_write_text(index_path, "\n".join(lines))
    return index_path


def append_log_md(
    config: WikiConfig,
    today: str,
    mode: str,
    counts: Dict[str, Any],
) -> Path:
    """Atomically append an entry to `vault/LOG.md` per OKF 0.2 change-log convention."""
    log_path = config.vault_dir / "LOG.md"
    if log_path.exists():
        existing = log_path.read_text(encoding="utf-8")
        if existing and not existing.endswith("\n"):
            existing += "\n"
    else:
        existing = (
            "---\n"
            'okf_version: "0.2"\n'
            'type: "Log"\n'
            'title: "Wiki Compilation & Distillation Log"\n'
            'managed_by: "auto"\n'
            "locked: false\n"
            "---\n\n"
            "# OKF Wiki 编译与蒸馏变更日志\n\n"
            "| 时间 (UTC) | 模式 | 概念 | 模式 | 决策 | 关联边 | 健康分 |\n"
            "|---|---|---|---|---|---|---|\n"
        )
    entry = (
        f"| `{utc_now_iso()}` | `{mode}` | {counts['concepts']} | "
        f"{counts['patterns']} | {counts['decisions']} | {counts['links']} | "
        f"{counts['health_score']}/100 |\n"
    )
    atomic_write_text(log_path, existing + entry)
    return log_path
