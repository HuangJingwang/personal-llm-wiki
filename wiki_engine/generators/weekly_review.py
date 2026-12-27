"""Weekly Review & 300-Character Personal Reflection Generator (Human-Safe & Atomic)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from ..config import WikiConfig
from ..frontmatter import (
    atomic_write_text,
    build_page_record_from_disk,
    compose_partitioned_document,
    inspect_existing_vault_file,
)
from ..llm_client import OptionalLLMClient
from ..sanitizer import Sanitizer
from ..store import WikiStore, utc_now_iso
from ..taxonomy import DOMAIN_LABELS, is_auto_command_noise


def _count_cjk_and_words(text: str) -> int:
    return len("".join(text.split()))


def _compose_local_reflection(
    *,
    days: int,
    top_themes: List[Dict[str, Any]],
    recent_posts: List[Dict[str, Any]],
    recent_experiences: List[Dict[str, Any]],
    patterns_count: int,
    concepts_count: int,
) -> str:
    """Compose a grounded ~300-character personal engineering reflection in direct prose."""
    theme_names = [t["label"] for t in top_themes[:2]]
    post_titles = [p["title"] for p in recent_posts[:2]]

    lead_part = (
        f"过去 {days} 天，我的工程精力主要集中在「{theme_names[0]}」"
        + (f"与「{theme_names[1]}」" if len(theme_names) > 1 else "")
        + "两条主线上。"
        if theme_names
        else f"过去 {days} 天，我围绕现有系统的稳定性打磨与知识体系沉淀持续推进。"
    )

    pub_part = (
        f"内容输出方面，完成了《{post_titles[0]}》等技术沉淀，把一线实践中的边界条件讲透。"
        if post_titles
        else "内容输出方面，这段时间以工程攻坚和原始素材积累为主，已有数个高频实战主题具备成文条件。"
    )

    pitfall_part = (
        f"在故障与体验治理中，新增并复盘了 {len(recent_experiences)} 条一线防坑经验，"
        "越发感到单靠事后补丁或脆弱规则很难兜住复杂系统，必须把确定性约束、可观测性与自动化评测前置到研发闭环里。"
        if recent_experiences
        else "回顾近期排障与架构取舍，一个越来越清晰的体感是：临时补丁只能掩盖表象，把高频踩坑沉淀成确定性护栏和自动化回归才是真正的复利。"
    )

    closing_part = (
        f"目前个人知识库已稳定编译出 {concepts_count} 个核心概念与 {patterns_count} 条可复用模式卡片。"
        "下一阶段我会继续坚持「原文只读、结论溯源、持续巡检」的编译型知识习惯，把零散的提交与踩坑稳定转化为长期可复用的工程资产与高质量公开文章。"
    )

    return f"{lead_part}{pub_part}{pitfall_part}{closing_part}"


def generate_weekly_review(
    config: WikiConfig,
    store: WikiStore,
    days: int = 7,
    mode: str = "local",
    reference_date: Optional[date] = None,
    sanitizer: Optional[Sanitizer] = None,
    llm_client: Optional[OptionalLLMClient] = None,
) -> Dict[str, Any]:
    """Generate a structured Weekly Review + ~300-char reflection to `vault/reviews/`."""
    started_at = utc_now_iso()
    days = max(1, min(int(days), 365))
    today = reference_date or date.today()
    since_day = today - timedelta(days=days)
    since_iso = since_day.isoformat()
    today_iso = today.isoformat()

    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
    llm = llm_client or OptionalLLMClient(
        timeout_seconds=int(config.llm_cfg.get("timeout_seconds", 45)),
        sanitizer=san,
        store=store,
    )
    if llm.store is None:
        llm.store = store

    mode_info = llm.resolve_mode(mode)
    requested_mode = mode_info["requested_mode"] or "local"
    effective_mode = mode_info["effective_mode"] or "local"
    fallback_reason = mode_info["fallback_reason"]
    use_llm = effective_mode == "llm"

    page_id = f"review/weekly-{today_iso}"
    rel_path = f"reviews/weekly-{today_iso}.md"
    out_file = config.vault_dir / rel_path
    existing_info = inspect_existing_vault_file(out_file)
    if existing_info and existing_info["is_protected"]:
        rec, out_lks = build_page_record_from_disk(
            existing_info, config.vault_dir, "review", today_iso
        )
        store.upsert_wiki_page(rec, outgoing_links=out_lks)
        return {
            "page_id": rec["page_id"],
            "file_path": str(out_file),
            "period": f"{since_iso} ~ {today_iso}",
            "reflection": rec["description"],
            "reflection_chars": _count_cjk_and_words(rec["description"]),
            "active_themes_count": 0,
            "recent_sources_count": rec["sources_count"],
            "preserved_human": True,
        }

    sources = store.list_sources()
    recent_sources = [
        s
        for s in sources
        if (s.get("published_at") or s.get("updated_at") or "")[:10] >= since_iso
    ]

    recent_posts = [s for s in recent_sources if s["source_kind"].startswith("aster_")]
    recent_inbox = [s for s in recent_sources if s["source_kind"].startswith("inbox_")]
    recent_exp = [
        s
        for s in recent_sources
        if s["source_kind"].startswith("experience") and not is_auto_command_noise(s)
    ]
    all_exp = [
        s
        for s in sources
        if s["source_kind"].startswith("experience") and not is_auto_command_noise(s)
    ]

    git_clusters = [s for s in sources if s["source_kind"] == "git_theme_cluster"]
    active_themes: List[Dict[str, Any]] = []
    for gc in git_clusters:
        meta = gc.get("metadata") or {}
        c7 = int(meta.get("commits_7d", 0))
        c30 = int(meta.get("commits_30d", 0))
        count = c7 if days <= 10 and c7 > 0 else c30
        if days <= 10 and c7 == 0 and (gc.get("published_at") or "")[:10] < since_iso:
            continue
        active_themes.append(
            {
                "slug": meta.get("theme_slug", gc["source_id"]),
                "label": meta.get("theme_label", gc["title"]),
                "domain": gc["domain"],
                "commits_7d": c7,
                "commits_30d": c30,
                "count": count,
                "samples": meta.get("sample_subjects") or [],
                "source_id": gc["source_id"],
            }
        )
    active_themes.sort(key=lambda x: (-x["commits_7d"], -x["commits_30d"]))
    if not active_themes and git_clusters:
        for gc in git_clusters[:4]:
            meta = gc.get("metadata") or {}
            active_themes.append(
                {
                    "slug": meta.get("theme_slug", gc["source_id"]),
                    "label": meta.get("theme_label", gc["title"]),
                    "domain": gc["domain"],
                    "commits_7d": int(meta.get("commits_7d", 0)),
                    "commits_30d": int(meta.get("commits_30d", 0)),
                    "count": int(meta.get("commits_30d", 0)),
                    "samples": meta.get("sample_subjects") or [],
                    "source_id": gc["source_id"],
                }
            )

    stats = store.get_stats()
    concepts = store.list_wiki_pages(page_type="concept")
    patterns = store.list_wiki_pages(page_type="pattern")
    decisions = store.list_wiki_pages(page_type="decision")

    reflection = _compose_local_reflection(
        days=days,
        top_themes=active_themes,
        recent_posts=recent_posts,
        recent_experiences=recent_exp if recent_exp else all_exp[:5],
        patterns_count=len(patterns),
        concepts_count=len(concepts),
    )
    if use_llm:
        digest = "\n".join(
            [f"- 工程主题：{t['label']} ({t['commits_7d']}次/7d, {t['commits_30d']}次/30d)" for t in active_themes[:5]]
            + [f"- 文章：{p['title']}" for p in recent_posts[:3]]
            + [f"- 随笔：{n['title']}" for n in recent_inbox[:3]]
        )
        llm_refl = llm.complete(
            system_prompt=(
                "请用真诚、克制、工程师口吻写一段 280～330 字的中文周度个人复盘感悟。"
                "基于真实输入总结突破、反思与下周方向，不空喊口号，不编造数据。"
            ),
            user_prompt=f"周期：{since_iso} 至 {today_iso}\n素材：\n{digest}",
            max_tokens=500,
        )
        if llm_refl and len(llm_refl.strip()) >= 150:
            reflection = llm_refl.strip()

    reflection = san.sanitize_text(reflection).text

    recent_concepts = sorted(concepts, key=lambda c: (c["updated_at"], c["sources_count"]), reverse=True)[:5]
    top_patterns = sorted(patterns, key=lambda p: p["sources_count"], reverse=True)[:4]
    top_decisions = decisions[:3]

    provenance = [
        {
            "source_id": s["source_id"],
            "title": s["title"],
            "date": (s.get("published_at") or s.get("updated_at") or today_iso)[:10],
            "kind": s["source_kind"],
        }
        for s in (recent_posts + recent_inbox + git_clusters[:4] + (recent_exp or all_exp[:4]))[:10]
    ]

    link_strings: List[str] = []
    out_links: List[Dict[str, Any]] = []
    for p in recent_concepts + top_patterns[:3] + top_decisions[:2]:
        link_strings.append(f"[[{p['page_id']}|{p['title']}]]")
        out_links.append(
            {"source_page_id": page_id, "target_page_id": p["page_id"], "relation": "reviews", "weight": 1.5}
        )

    lines = [
        f"# 周度工程复盘与个人感悟（{since_iso} ~ {today_iso}）",
        "",
        f"> **复盘窗口**：近 {days} 天 ｜ **活跃来源**：{len(recent_sources)} 份 ｜ **知识库规模**：{len(concepts)} 概念 / {len(patterns)} 模式 / {len(decisions)} 决策 ｜ **累计脱敏拦截**：{stats['total_sanitized_redactions']} 处",
        "",
        "## 300 字个人感悟",
        "",
        f"> {reflection}",
        "",
        f"*（字数统计：约 {_count_cjk_and_words(reflection)} 字）*",
        "",
        "## 一、核心突破与产出",
        "",
    ]

    if active_themes:
        lines.extend(["### 高频工程演进主题", ""])
        for t in active_themes[:5]:
            dom_label = DOMAIN_LABELS.get(t["domain"], t["domain"])
            lines.append(
                f"- **{t['label']}**（`{dom_label}` · 近 7 天 {t['commits_7d']} 次 / 近 30 天 {t['commits_30d']} 次提交）"
            )
            for sample in t["samples"][:3]:
                lines.append(f"  - {sample}")
        lines.append("")

    if recent_posts:
        lines.extend(["### 公开技术文章与项目发布", ""])
        for p in recent_posts:
            lines.append(f"- `{p['published_at']}` **{p['title']}** — {p['summary'][:100]}")
        lines.append("")

    if recent_inbox:
        lines.extend(["### 个人思考与 Inbox 笔记沉淀", ""])
        for n in recent_inbox:
            lines.append(f"- `{n['published_at']}` **{n['title']}** — {n['summary'][:100]}")
        lines.append("")

    lines.extend(["## 二、踩坑沉淀与防线加固", ""])
    pitfall_pool = recent_exp if recent_exp else all_exp[:6]
    if pitfall_pool:
        for e in pitfall_pool[:6]:
            meta_e = e.get("metadata") or {}
            sev = str(meta_e.get("severity") or "medium").upper()
            must = str(meta_e.get("must_check") or e.get("summary") or "").strip()[:140]
            lines.append(f"- `[{sev}]` **{e['title']}**：{must}")
        lines.append("")
    if top_patterns:
        lines.extend(["### 已编译的核心工程模式卡片", ""])
        for pt in top_patterns:
            lines.append(f"- [[{pt['page_id']}|{pt['title']}]]（{pt['sources_count']} 份来源）")
        lines.append("")

    lines.extend(["## 三、活跃知识节点与架构决策", ""])
    for c in recent_concepts:
        lines.append(f"- 概念：[[{c['page_id']}|{c['title']}]]（最近活跃 `{c['updated_at']}`）")
    for d in top_decisions:
        lines.append(f"- 决策：[[{d['page_id']}|{d['title']}]]")
    lines.append("")

    next_focus: List[str] = []
    if active_themes:
        next_focus.append(
            f"**把一线攻坚转化为公开复利**：围绕本周高频主题「{active_themes[0]['label']}」，结合 `vault/drafts/` 生成的写作大纲补齐关键实测口径并输出一篇深度文章。"
        )
    next_focus.append(
        "**把反模式检查前置到 PR 评审**：合入涉及事务/ES 检索、LLM 结构化输出或复杂 UI 浮层的变更前，对照 `vault/checklists/` 逐项自查。"
    )
    next_focus.append(
        "**保持 Wiki 鲜活与防腐烂**：执行 `wiki_cli.py lint` 复核超过 90 天未更新的后端基础概念卡片，补充近期实践中的边界变化，并随手把读书笔记投入 `inbox/`。"
    )

    lines.extend(["## 四、下周聚焦建议", ""])
    for idx, item in enumerate(next_focus, 1):
        lines.append(f"{idx}. {item}")

    auto_body = san.sanitize_text("\n".join(lines)).text
    meta = {
        "okf_version": "0.2",
        "type": "Review",
        "id": page_id,
        "slug": f"weekly-{today_iso}",
        "title": f"周度工程复盘与个人感悟（{since_iso} ~ {today_iso}）",
        "description": f"覆盖近 {days} 天的核心突破、踩坑防线、300 字个人感悟与下周聚焦建议。",
        "domain": "general-engineering",
        "tags": ["周报", "复盘", "个人感悟", f"{days}d"],
        "status": "active",
        "confidence": "high",
        "sources_count": len(provenance),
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
            "page_type": "review",
            "slug": f"weekly-{today_iso}",
            "title": f"周度工程复盘与个人感悟（{since_iso} ~ {today_iso}）",
            "description": reflection[:160],
            "domain": "general-engineering",
            "tags": ["周报", "复盘", "个人感悟"],
            "status": "active",
            "confidence": "high",
            "managed_by": managed_by,
            "locked": False,
            "file_path": rel_path,
            "body_markdown": body_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(provenance),
            "updated_at": today_iso,
            "last_verified": today_iso,
        },
        outgoing_links=out_links,
    )

    if use_llm and llm.last_error and llm.api_calls > 0:
        fallback_reason = f"llm_partial_error({llm.last_error})"

    run_details = {
        "requested_mode": requested_mode,
        "effective_mode": effective_mode,
        "fallback_reason": fallback_reason,
        "llm_cache_hits": llm.cache_hits,
        "llm_api_calls": llm.api_calls,
        "days": days,
        "file_path": str(out_file),
        "reflection_chars": _count_cjk_and_words(reflection),
    }
    store.record_run(
        action="review",
        mode=effective_mode,
        ingested_count=1,
        details=run_details,
        started_at=started_at,
    )
    store.add_audit_log(
        event_type="review",
        summary=f"Generated weekly review ({since_iso} ~ {today_iso}, mode={effective_mode}).",
        payload=run_details,
    )

    return {
        "page_id": page_id,
        "file_path": str(out_file),
        "period": f"{since_iso} ~ {today_iso}",
        "reflection": reflection,
        "reflection_chars": _count_cjk_and_words(reflection),
        "active_themes_count": len(active_themes),
        "recent_sources_count": len(recent_sources),
        "requested_mode": requested_mode,
        "effective_mode": effective_mode,
        "fallback_reason": fallback_reason,
    }
