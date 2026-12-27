"""Wiki Health Linter for Personal OKF / LLM Wiki.

Inspects the compiled Markdown vault and SQLite index for:
1. Broken [[wikilinks]] (including across `vault/INDEX.md`)
2. DB vs Disk consistency (`missing_file_on_disk` & `unindexed_vault_file`)
3. Orphan knowledge nodes (zero incoming and zero outgoing links)
4. Stale topics (source_latest_at older than `stale_days` threshold)
5. Missing provenance citations
6. Sanitization leak audit across every file in `vault/` and `data/graph.json`
7. Duplicate title / slug collisions
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .config import WikiConfig
from .sanitizer import Sanitizer
from .store import WikiStore, utc_now_iso


WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VAULT_CONTENT_SUBDIRS = ("concepts", "patterns", "decisions", "reviews", "drafts", "checklists")


def _strip_code_for_link_scan(markdown: str) -> str:
    """Remove fenced and inline code spans so syntax examples like `[[wikilink]]` are ignored."""
    text = FENCED_CODE_RE.sub("", markdown or "")
    return INLINE_CODE_RE.sub("", text)


def lint_wiki(
    config: WikiConfig,
    store: WikiStore,
    sanitizer: Optional[Sanitizer] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Run all Wiki health checks and compute a transparent 0-100 health score."""
    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
    today = reference_date or date.today()
    stale_days = config.stale_days
    vault_dir = config.vault_dir

    pages = store.list_wiki_pages()
    valid_ids: Set[str] = {p["page_id"] for p in pages}
    valid_slugs: Set[str] = {p["slug"] for p in pages}
    indexed_rel_paths: Set[str] = set()

    issues: List[Dict[str, Any]] = []
    broken_links = 0
    missing_files_on_disk = 0
    unindexed_vault_files = 0
    orphan_pages = 0
    stale_pages = 0
    missing_provenance = 0
    sanitization_leaks = 0
    duplicate_titles = 0

    # Compute node degrees from wiki_links
    degree: Dict[str, int] = {p["page_id"]: 0 for p in pages}
    for row in store.list_wiki_links():
        s, t = row["source_page_id"], row["target_page_id"]
        if s in degree:
            degree[s] += 1
        if t in degree:
            degree[t] += 1

    seen_titles: Dict[str, str] = {}
    for p in pages:
        rel_path = (p.get("file_path") or "").replace("\\", "/")
        if rel_path:
            indexed_rel_paths.add(rel_path)
            disk_file = vault_dir / rel_path
            if not disk_file.exists() or not disk_file.is_file():
                missing_files_on_disk += 1
                issues.append(
                    {
                        "severity": "error",
                        "code": "missing_file_on_disk",
                        "page_id": p["page_id"],
                        "file": rel_path,
                        "message": f"SQLite 存在索引记录但磁盘文件缺失：`vault/{rel_path}`",
                    }
                )

        # Duplicate title check
        t_norm = p["title"].strip().lower()
        if t_norm in seen_titles and seen_titles[t_norm] != p["page_id"]:
            duplicate_titles += 1
            issues.append(
                {
                    "severity": "warning",
                    "code": "duplicate_title",
                    "page_id": p["page_id"],
                    "message": f"标题与 {seen_titles[t_norm]} 重复：{p['title']}",
                }
            )
        else:
            seen_titles[t_norm] = p["page_id"]

        # 1. Broken [[wikilinks]] in indexed pages (ignoring code spans)
        for m in WIKILINK_RE.finditer(_strip_code_for_link_scan(p["body_markdown"] or "")):
            target = m.group(1).strip()
            if target not in valid_ids and target not in valid_slugs:
                broken_links += 1
                issues.append(
                    {
                        "severity": "error",
                        "code": "broken_wikilink",
                        "page_id": p["page_id"],
                        "target": target,
                        "message": f"存在断链 [[{target}]]",
                    }
                )

        # 2. Orphan core nodes
        if p["page_type"] in ("concept", "pattern", "decision") and degree.get(p["page_id"], 0) == 0:
            orphan_pages += 1
            issues.append(
                {
                    "severity": "warning",
                    "code": "orphan_node",
                    "page_id": p["page_id"],
                    "message": f"孤岛节点（无双向关联边）：{p['title']}",
                }
            )

        # 3. Missing provenance for core nodes
        if p["page_type"] in ("concept", "pattern", "decision") and not p["provenance"]:
            missing_provenance += 1
            issues.append(
                {
                    "severity": "error",
                    "code": "missing_provenance",
                    "page_id": p["page_id"],
                    "message": f"缺少来源溯源（Provenance）：{p['title']}",
                }
            )

        # 4. Staleness check (based on underlying source latest date)
        if p["page_type"] in ("concept", "pattern", "decision"):
            upd = (p.get("updated_at") or "")[:10]
            if DATE_RE.match(upd):
                try:
                    age_days = (today - date.fromisoformat(upd)).days
                except ValueError:
                    age_days = 0
                if age_days > stale_days:
                    stale_pages += 1
                    issues.append(
                        {
                            "severity": "info",
                            "code": "stale_topic",
                            "page_id": p["page_id"],
                            "age_days": age_days,
                            "message": f"主题已 {age_days} 天未有新来源更新（最近活跃 `{upd}`），建议择机复核是否仍适用。",
                        }
                    )

    # 5. Unindexed vault files on disk
    if vault_dir.exists():
        for subdir in VAULT_CONTENT_SUBDIRS:
            sub_path = vault_dir / subdir
            if not sub_path.exists():
                continue
            for md_file in sorted(sub_path.glob("*.md")):
                rel = str(md_file.relative_to(vault_dir)).replace("\\", "/")
                if rel not in indexed_rel_paths:
                    unindexed_vault_files += 1
                    issues.append(
                        {
                            "severity": "warning",
                            "code": "unindexed_vault_file",
                            "file": f"vault/{rel}",
                            "message": f"磁盘存在未入 SQLite 索引的 Markdown 文件：`vault/{rel}`（建议重新 compile 纳入索引）",
                        }
                    )

    # 6. Scan vault/INDEX.md for broken [[wikilinks]]
    index_md = vault_dir / "INDEX.md"
    if index_md.exists() and index_md.is_file():
        try:
            index_text = index_md.read_text(encoding="utf-8")
        except OSError:
            index_text = ""
        for m in WIKILINK_RE.finditer(_strip_code_for_link_scan(index_text)):
            target = m.group(1).strip()
            if target not in valid_ids and target not in valid_slugs:
                broken_links += 1
                issues.append(
                    {
                        "severity": "error",
                        "code": "broken_wikilink",
                        "file": "vault/INDEX.md",
                        "target": target,
                        "message": f"`vault/INDEX.md` 存在断链 [[{target}]]",
                    }
                )

    # 7. Vault & Graph Sanitization Leak Audit (shared authoritative Sanitizer rules)
    files_to_audit: List[Path] = []
    if vault_dir.exists():
        files_to_audit.extend(sorted(vault_dir.rglob("*.md")))
    if config.graph_path.exists():
        files_to_audit.append(config.graph_path)

    for fp in files_to_audit:
        try:
            text = fp.read_text(encoding="utf-8")
        except OSError:
            continue
        leaks = san.audit_text_for_leaks(text)
        for lk in leaks:
            sanitization_leaks += 1
            rel = str(fp.relative_to(config.root_dir)) if fp.is_relative_to(config.root_dir) else fp.name
            issues.append(
                {
                    "severity": "critical",
                    "code": "sanitization_leak",
                    "file": rel,
                    "category": lk["category"],
                    "message": f"文件 `{rel}` 检测到潜在脱敏遗漏（{lk['category']}）：`{lk['match']}`",
                }
            )

    # Transparent 0-100 health score
    penalty = (
        sanitization_leaks * 25.0
        + broken_links * 10.0
        + missing_files_on_disk * 10.0
        + missing_provenance * 10.0
        + unindexed_vault_files * 3.0
        + orphan_pages * 3.0
        + duplicate_titles * 3.0
        + stale_pages * 1.0
    )
    health_score = max(0, min(100, int(round(100.0 - penalty))))

    return {
        "checked_at": utc_now_iso(),
        "stale_threshold_days": stale_days,
        "pages_checked": len(pages),
        "files_audited": len(files_to_audit),
        "health_score": health_score,
        "summary": {
            "broken_links": broken_links,
            "missing_files_on_disk": missing_files_on_disk,
            "unindexed_vault_files": unindexed_vault_files,
            "orphan_pages": orphan_pages,
            "stale_pages": stale_pages,
            "missing_provenance": missing_provenance,
            "sanitization_leaks": sanitization_leaks,
            "duplicate_titles": duplicate_titles,
            "total_issues": len(issues),
        },
        "issues": issues,
    }
