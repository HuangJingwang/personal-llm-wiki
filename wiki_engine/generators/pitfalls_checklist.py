"""Domain Anti-Pattern & Pre-PR Pitfalls Checklist Generator (Security Hardened)."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional

from ..config import WikiConfig
from ..frontmatter import (
    atomic_write_text,
    build_page_record_from_disk,
    compose_partitioned_document,
    inspect_existing_vault_file,
)
from ..sanitizer import Sanitizer
from ..store import WikiStore, utc_now_iso
from ..taxonomy import DOMAIN_LABELS, is_auto_command_noise


SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
CHECKBOX_RE = re.compile(r"^- \[ \]\s+(.+)$", re.MULTILINE)
VALID_DOMAIN_RE = re.compile(r"^[a-z0-9-]+$")


def validate_checklist_domain(domain: Optional[str]) -> Optional[str]:
    """Validate and normalize checklist `domain` parameter against strict allowlist.

    Allowed: `None`, empty string, `"all"`, or a key in `DOMAIN_LABELS` matching `^[a-z0-9-]+$`.
    Raises `ValueError` for any path traversal or unknown domain input.
    """
    if domain is None:
        return None
    if not isinstance(domain, str):
        raise ValueError("Invalid domain: must be a string")
    norm = domain.strip().lower()
    if not norm or norm == "all":
        return None
    if not VALID_DOMAIN_RE.fullmatch(norm) or norm not in DOMAIN_LABELS:
        allowed = ", ".join(["all", *sorted(DOMAIN_LABELS.keys())])
        raise ValueError(f"Invalid domain '{domain}'. Allowed values: {allowed}")
    return norm


def generate_pitfalls_checklist(
    config: WikiConfig,
    store: WikiStore,
    domain: Optional[str] = None,
    reference_date: Optional[date] = None,
    sanitizer: Optional[Sanitizer] = None,
) -> Dict[str, Any]:
    """Distill compiled Patterns and sanitized Experience packs into a Pre-PR checklist."""
    started_at = utc_now_iso()
    today_iso = (reference_date or date.today()).isoformat()
    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)

    norm_domain = validate_checklist_domain(domain)
    slug = f"pitfalls-{norm_domain or 'all'}"
    page_id = f"checklist/{slug}"
    rel_path = f"checklists/{slug}.md"

    checklists_root = (config.vault_dir / "checklists").resolve()
    checklists_root.mkdir(parents=True, exist_ok=True)
    out_file = (checklists_root / f"{slug}.md").resolve()
    if not out_file.is_relative_to(checklists_root):
        raise ValueError("Invalid checklist output path outside vault/checklists")

    existing_info = inspect_existing_vault_file(out_file)
    if existing_info and existing_info["is_protected"]:
        rec, out_lks = build_page_record_from_disk(
            existing_info, config.vault_dir, "checklist", today_iso
        )
        store.upsert_wiki_page(rec, outgoing_links=out_lks)
        return {
            "page_id": rec["page_id"],
            "domain": norm_domain or "all",
            "total_items": len(CHECKBOX_RE.findall(rec["body_markdown"])),
            "domains_covered": [rec["domain"]],
            "file_path": str(out_file),
            "preserved_human": True,
        }

    patterns = store.list_wiki_pages(page_type="pattern", domain=norm_domain)
    exp_sources = [
        s
        for s in store.list_sources(source_kind="experience_entry")
        if (not norm_domain or s["domain"] == norm_domain) and not is_auto_command_noise(s)
    ]

    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    seen_texts = set()
    link_strings: List[str] = []
    out_links: List[Dict[str, Any]] = []

    # 1. Curated checkboxes from compiled Pattern cards
    for p in patterns:
        p_sev = "high"
        for tag in p.get("tags") or []:
            if tag in SEVERITY_ORDER:
                p_sev = tag
                break
        link_strings.append(f"[[{p['page_id']}|{p['title']}]]")
        out_links.append(
            {"source_page_id": page_id, "target_page_id": p["page_id"], "relation": "checks", "weight": 2.0}
        )
        for m in CHECKBOX_RE.finditer(p["body_markdown"] or ""):
            item_text = m.group(1).strip()
            key = item_text.lower()[:60]
            if key in seen_texts:
                continue
            seen_texts.add(key)
            grouped[p["domain"]].append(
                {
                    "severity": p_sev,
                    "text": item_text,
                    "source_ref": f"[[{p['page_id']}|{p['title']}]]",
                    "origin": "pattern",
                }
            )

    # 2. Concrete must-check rules from sanitized experience entries (excluding command noise)
    for e in exp_sources:
        meta = e.get("metadata") or {}
        sev = str(meta.get("severity") or "medium").lower()
        must = str(meta.get("must_check") or "").strip()
        if not must:
            continue
        compact = re.sub(r"\s+", " ", must)
        if len(compact) > 170:
            compact = compact[:167].rstrip("，。；; ") + "..."
        item_text = f"**{e['title']}**：{compact}"
        key = e["title"].lower()[:50]
        if key in seen_texts:
            continue
        seen_texts.add(key)
        grouped[e["domain"]].append(
            {
                "severity": sev if sev in SEVERITY_ORDER else "medium",
                "text": item_text,
                "source_ref": f"`{e['source_id']}`",
                "origin": "experience",
            }
        )

    total_items = sum(len(v) for v in grouped.values())
    title_scope = DOMAIN_LABELS.get(norm_domain, norm_domain) if norm_domain else "全领域"
    title = f"PR 前领域反模式与避坑自查清单（{title_scope}）"

    provenance = [
        {
            "source_id": e["source_id"],
            "title": e["title"],
            "date": (e.get("published_at") or today_iso)[:10],
            "kind": e["source_kind"],
        }
        for e in exp_sources[:8]
    ]

    lines = [
        f"# {title}",
        "",
        f"> **覆盖范围**：`{title_scope}` ｜ **可勾选检查项**：{total_items} 条 ｜ **关联工程模式**：{len(patterns)} 份 ｜ **生成日期**：`{today_iso}`",
        "",
        "使用方式：提 PR 或合入关键架构改动前，按受影响领域勾选对应条目；`[CRITICAL]` 项一票否决，严禁绕过。",
        "",
    ]

    for dom in sorted(grouped.keys(), key=lambda d: (-len(grouped[d]), d)):
        dom_items = sorted(
            grouped[dom],
            key=lambda x: (SEVERITY_ORDER.get(x["severity"], 9), 0 if x["origin"] == "pattern" else 1),
        )
        lines.append(f"## {DOMAIN_LABELS.get(dom, dom)} (`{dom}` · {len(dom_items)} 项)")
        lines.append("")
        for it in dom_items:
            sev_badge = it["severity"].upper()
            lines.append(f"- [ ] `[{sev_badge}]` {it['text']}  — *依据：{it['source_ref']}*")
        lines.append("")

    if not grouped:
        lines.extend(["*当前筛选领域暂无匹配的踩坑记录。请放宽 `--domain` 参数或补充 `inbox/` 笔记。*", ""])

    auto_body = san.sanitize_text("\n".join(lines)).text
    meta = {
        "okf_version": "0.2",
        "type": "Checklist",
        "id": page_id,
        "slug": slug,
        "title": title,
        "description": f"汇总 {total_items} 条来自历史故障、脱敏经验包与工程模式的 PR 前可勾选检查项。",
        "domain": norm_domain or "general-engineering",
        "tags": ["避坑清单", "PR自查", "Anti-Pattern", norm_domain or "all"],
        "status": "active",
        "confidence": "high",
        "sources_count": len(patterns) + len(exp_sources),
        "updated_at": today_iso,
        "last_verified": today_iso,
        "provenance": provenance,
        "links": link_strings,
    }
    existing_raw = existing_info["raw"] if existing_info else None
    body_md, managed_by = compose_partitioned_document(
        meta, auto_body, existing_markdown=existing_raw
    )
    atomic_write_text(out_file, body_md)

    store.upsert_wiki_page(
        {
            "page_id": page_id,
            "page_type": "checklist",
            "slug": slug,
            "title": title,
            "description": f"包含 {total_items} 条 PR 前可勾选反模式检查项（{title_scope}）。",
            "domain": norm_domain or "general-engineering",
            "tags": ["避坑清单", "PR自查", norm_domain or "all"],
            "status": "active",
            "confidence": "high",
            "managed_by": managed_by,
            "locked": False,
            "file_path": rel_path,
            "body_markdown": body_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(patterns) + len(exp_sources),
            "updated_at": today_iso,
            "last_verified": today_iso,
        },
        outgoing_links=out_links,
    )

    store.record_run(
        action="pitfalls",
        mode="local",
        ingested_count=1,
        details={"domain": norm_domain or "all", "total_items": total_items, "file_path": str(out_file)},
        started_at=started_at,
    )

    return {
        "page_id": page_id,
        "domain": norm_domain or "all",
        "total_items": total_items,
        "domains_covered": sorted(grouped.keys()),
        "file_path": str(out_file),
    }
