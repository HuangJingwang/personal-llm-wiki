"""Agent-ready context export (`llms.txt`, token-budgeted Context Packs) and Grounded Graph-RAG Q&A.

Zero external dependencies: relies solely on SQLite FTS5 + Personalized PageRank (PPR) +
Reciprocal Rank Fusion (RRF) from `WikiStore`, with optional LLM synthesis when configured.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Tuple

from .config import WikiConfig
from .frontmatter import AUTO_BLOCK_RE, AUTO_END, AUTO_START, HUMAN_END, HUMAN_PLACEHOLDER, HUMAN_START, extract_human_notes
from .llm_client import OptionalLLMClient
from .sanitizer import Sanitizer
from .store import WikiStore
from .taxonomy import DOMAIN_LABELS


FRONTMATTER_RE = re.compile(r"^---\s*\n[\s\S]*?\n---\s*\n?")
WIKILINK_PLAIN_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


def _clean_body(md: str) -> str:
    body = FRONTMATTER_RE.sub("", md or "")
    m = AUTO_BLOCK_RE.search(body)
    if m:
        auto_part = m.group(1).strip()
    else:
        auto_part = body
    for marker in (AUTO_START, AUTO_END, HUMAN_START, HUMAN_END, HUMAN_PLACEHOLDER):
        auto_part = auto_part.replace(marker, "")
    return auto_part.strip()


def _estimate_tokens(text: str) -> int:
    """Rough bilingual token estimator (CJK ~1.4 chars/token, ASCII ~4 chars/token)."""
    if not text:
        return 0
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = max(0, len(text) - cjk)
    return max(1, int(round(cjk / 1.4 + other / 4.0)))


def build_llms_txt(config: WikiConfig, store: WikiStore) -> str:
    """Build a standards-compliant `llms.txt` index of the compiled OKF / LLM Wiki."""
    pages = store.list_wiki_pages()
    stats = store.get_stats()

    by_type: Dict[str, List[Dict[str, Any]]] = {
        "concept": [],
        "pattern": [],
        "decision": [],
        "checklist": [],
        "review": [],
        "draft": [],
    }
    for p in pages:
        by_type.setdefault(p["page_type"], []).append(p)

    lines: List[str] = [
        f"# {config.wiki_title}",
        "",
        (
            f"> Personal OKF 0.2 compiled engineering knowledge wiki "
            f"({stats['pages_total']} pages, {stats['links_total']} bidirectional links, "
            f"{stats['sources_total']} sanitized sources)."
        ),
        "",
        "Use these structured cards for architecture grounding, engineering trade-offs, and pre-PR verification.",
        "",
    ]

    sections = [
        ("Core Concepts", "concept", 30),
        ("Engineering Patterns & Anti-Patterns", "pattern", 25),
        ("Architecture Decision Records (ADRs)", "decision", 20),
        ("Pre-PR Pitfalls Checklists", "checklist", 10),
        ("Recent Engineering Reviews", "review", 5),
    ]
    for heading, ptype, limit in sections:
        items = by_type.get(ptype) or []
        if not items:
            continue
        lines.append(f"## {heading}")
        lines.append("")
        for p in items[:limit]:
            desc = (p.get("description") or "").replace("\n", " ").strip()
            if len(desc) > 130:
                desc = desc[:127] + "..."
            rel_path = f"vault/{p['file_path']}"
            domain = DOMAIN_LABELS.get(p["domain"], p["domain"])
            meta_suffix = f"[{domain} · {p['sources_count']} sources · {p['confidence']}]"
            if desc:
                lines.append(f"- [{p['title']}]({rel_path}): {desc} {meta_suffix}")
            else:
                lines.append(f"- [{p['title']}]({rel_path}): {meta_suffix}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_context_pack(
    config: WikiConfig,
    store: WikiStore,
    *,
    page_id: Optional[str] = None,
    domain: Optional[str] = None,
    max_chars: int = 16000,
) -> Dict[str, Any]:
    """Build a token-budgeted Markdown Agent Context Pack for a page neighborhood, domain, or global overview."""
    budget = max(2000, min(60000, int(max_chars or 16000)))
    included: List[Dict[str, str]] = []
    chunks: List[str] = []
    scope = "global"

    if page_id:
        page = store.get_wiki_page(page_id)
        if not page:
            raise ValueError(f"Page not found: {page_id}")
        scope = f"page:{page['page_id']}"
        human = extract_human_notes(page["body_markdown"])
        header = [
            f"# Agent Context Pack: {page['title']}",
            "",
            f"- **Page ID**: `{page['page_id']}`",
            f"- **Domain**: `{DOMAIN_LABELS.get(page['domain'], page['domain'])}`",
            f"- **Confidence / Updated**: `{page['confidence']}` / `{page['updated_at']}`",
            f"- **Tags**: {', '.join(f'`{t}`' for t in (page.get('tags') or [])) or 'none'}",
            "",
            "---",
            "",
            _clean_body(page["body_markdown"]),
        ]
        if human:
            header.extend(["", "## Personal Annotations (HUMAN)", "", human])
        chunks.append("\n".join(header))
        included.append({"page_id": page["page_id"], "title": page["title"], "role": "primary"})

        # Gather 1-hop linked neighbor cards within remaining budget
        neighbor_ids: List[str] = []
        for rel in (page.get("outgoing") or []) + (page.get("backlinks") or []):
            nid = rel.get("target_page_id") or rel.get("source_page_id")
            if nid and nid != page["page_id"] and nid not in neighbor_ids:
                neighbor_ids.append(nid)

        if neighbor_ids:
            chunks.append("\n---\n\n## Connected 1-Hop Knowledge Neighborhood\n")
            used = sum(len(c) for c in chunks)
            for nid in neighbor_ids[:8]:
                nb = store.get_wiki_page(nid)
                if not nb:
                    continue
                nb_clean = _clean_body(nb["body_markdown"])
                # Remove verbose provenance table from neighbor summaries to maximize signal density
                nb_clean = re.split(r"\n##\s+来源溯源", nb_clean, maxsplit=1)[0].strip()
                snippet = nb_clean[:1600] + ("\n…(truncated)" if len(nb_clean) > 1600 else "")
                block = f"### [[{nb['page_id']}|{nb['title']}]] (`{nb['page_type']}`)\n\n{snippet}\n"
                if used + len(block) > budget:
                    break
                chunks.append(block)
                used += len(block)
                included.append({"page_id": nb["page_id"], "title": nb["title"], "role": "1-hop-neighbor"})

    elif domain and domain != "all":
        scope = f"domain:{domain}"
        dom_label = DOMAIN_LABELS.get(domain, domain)
        pages = [
            p
            for p in store.list_wiki_pages(domain=domain)
            if p["page_type"] in ("concept", "pattern", "decision", "checklist")
        ]
        chunks.append(f"# Agent Context Pack: {dom_label} (`{domain}`)\n")
        used = len(chunks[0])
        for p in pages:
            body = re.split(r"\n##\s+来源溯源", _clean_body(p["body_markdown"]), maxsplit=1)[0].strip()
            part = body[:2200] + ("\n…(truncated)" if len(body) > 2200 else "")
            block = f"\n---\n\n<!-- {p['page_id']} -->\n{part}\n"
            if used + len(block) > budget:
                break
            chunks.append(block)
            used += len(block)
            included.append({"page_id": p["page_id"], "title": p["title"], "role": p["page_type"]})

    else:
        scope = "global"
        chunks.append(build_llms_txt(config, store))
        top_pages = [
            p
            for p in store.list_wiki_pages()
            if p["page_type"] in ("pattern", "decision", "concept")
        ][:12]
        used = len(chunks[0])
        chunks.append("\n---\n\n## High-Signal Engineering Cards\n")
        for p in top_pages:
            desc = p.get("description") or ""
            block = f"- **[[{p['page_id']}|{p['title']}]]** (`{p['domain']}`, {p['sources_count']} sources): {desc}\n"
            if used + len(block) > budget:
                break
            chunks.append(block)
            used += len(block)
            included.append({"page_id": p["page_id"], "title": p["title"], "role": p["page_type"]})

    markdown = "\n".join(chunks).strip() + "\n"
    if len(markdown) > budget:
        markdown = markdown[: budget - 24].rstrip() + "\n\n…(budget truncated)\n"

    return {
        "scope": scope,
        "char_count": len(markdown),
        "approx_tokens": _estimate_tokens(markdown),
        "included_count": len(included),
        "included_pages": included,
        "markdown": markdown,
    }


def _extract_relevant_bullets(body_md: str, match_terms: List[str], limit: int = 4) -> List[str]:
    """Pull highest-signal sentences/bullets from a compiled page matching query tokens."""
    clean = re.split(r"\n##\s+来源溯源", _clean_body(body_md), maxsplit=1)[0]
    terms_low = [t.lower() for t in match_terms if len(t) >= 2]
    scored: List[Tuple[int, str]] = []
    seen = set()

    for raw_line in clean.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith(">") or line.startswith("|") or line.startswith("```"):
            continue
        item = re.sub(r"^[-*]\s+(\[[ xX]\]\s+)?", "", line).strip()
        if len(item) < 12 or len(item) > 260:
            continue
        low = item.lower()
        score = sum(2 for t in terms_low if t in low)
        # Prefer engineering rules / trade-offs / checklists
        if any(k in item for k in ("必须", "禁止", "防线", "取舍", "边界", "降级", "幂等", "隔离", "策略", "权衡")):
            score += 1
        norm = low[:60]
        if norm in seen:
            continue
        seen.add(norm)
        scored.append((score, item))

    scored.sort(key=lambda x: (-x[0], len(x[1])))
    return [text for _, text in scored[:limit]]


def ask_wiki(
    config: WikiConfig,
    store: WikiStore,
    question: str,
    *,
    sanitizer: Optional[Sanitizer] = None,
    llm_client: Optional[OptionalLLMClient] = None,
    mode: str = "local",
) -> Dict[str, Any]:
    """Grounded Graph-RAG Q&A over compiled Wiki pages + HippoRAG PPR multi-hop neighbors."""
    t0 = time.perf_counter()
    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
    q = san.sanitize_text((question or "").strip()).text
    if not q:
        raise ValueError("Question must not be empty.")

    search_res = store.search(query=q, limit=8, include_sources=True)
    wiki_hits = search_res.get("wiki_hits") or []
    graph_related = search_res.get("graph_related") or []
    source_hits = search_res.get("source_hits") or []
    match_terms = search_res.get("match_terms") or []

    client = llm_client or OptionalLLMClient(
        timeout_seconds=int(config.llm_cfg.get("timeout_seconds", 45)),
        sanitizer=san,
        store=store,
    )
    if client.store is None:
        client.store = store
    mode_info = client.resolve_mode(mode)
    effective_mode = mode_info["effective_mode"] or "local"

    # Fetch full bodies for top 4 Wiki hits
    top_pages: List[Dict[str, Any]] = []
    for h in wiki_hits[:4]:
        full = store.get_wiki_page(h["page_id"])
        if full:
            top_pages.append({**full, "hybrid_score": h.get("hybrid_score", h.get("score", 0))})

    citations_wiki = [
        {
            "page_id": h["page_id"],
            "title": h["title"],
            "page_type": h["page_type"],
            "domain": h["domain"],
            "score": h.get("hybrid_score", h.get("score", 0)),
            "via": "direct",
        }
        for h in wiki_hits[:5]
    ]
    for gr in graph_related[:4]:
        citations_wiki.append(
            {
                "page_id": gr["page_id"],
                "title": gr["title"],
                "page_type": gr["page_type"],
                "domain": gr["domain"],
                "score": gr.get("ppr_score", 0),
                "via": "ppr_multihop",
                "via_titles": gr.get("via_titles") or [],
            }
        )

    citations_sources = [
        {
            "source_id": s["source_id"],
            "title": s["title"],
            "source_kind": s["source_kind"],
            "published_at": s.get("published_at", ""),
        }
        for s in source_hits[:5]
    ]

    if not top_pages and not source_hits:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {
            "question": q,
            "mode": effective_mode,
            "answer_markdown": (
                f"当前知识库中暂未检索到与「**{q}**」直接相关的已编译卡片或原始来源。\n\n"
                "建议：点击右上角 **「+ 随笔」** 记录本次问题与踩坑现场，再执行 **「一键蒸馏」** 沉淀为新概念或模式卡片。"
            ),
            "citations_wiki": [],
            "citations_sources": [],
            "match_terms": match_terms,
            "retrieval_stats": {
                "match_mode": search_res.get("match_mode", "empty"),
                "fts_wiki_hits": 0,
                "ppr_multihop_hits": 0,
                "source_hits": 0,
                "latency_ms": elapsed_ms,
            },
        }

    answer_md = ""
    if effective_mode == "llm":
        context_blocks: List[str] = []
        for p in top_pages[:4]:
            clean = re.split(r"\n##\s+来源溯源", _clean_body(p["body_markdown"]), maxsplit=1)[0][:1800]
            context_blocks.append(f"### [[{p['page_id']}|{p['title']}]]\n{clean}")
        if graph_related:
            hop_text = "\n".join(
                f"- [[{g['page_id']}|{g['title']}]]: {g.get('description', '')}"
                for g in graph_related[:3]
            )
            context_blocks.append(f"### 图谱多跳关联卡片 (PPR)\n{hop_text}")
        if source_hits:
            src_text = "\n".join(
                f"- [{s['source_id']}] {s['title']}: {s.get('snippet', '')}"
                for s in source_hits[:4]
            )
            context_blocks.append(f"### 原始脱敏来源\n{src_text}")

        llm_reply = client.complete(
            system_prompt=(
                "你是个人 OKF / LLM Wiki 的图谱增强问答助手。请严格基于提供的知识卡片与来源作答，"
                "必须使用 `[[page_id|标题]]` 标注引用的知识卡片；严禁编造上下文未提及的数据。"
                "输出结构简洁清晰（核心结论、关键机制/防线、关联延伸），控制在 450 字以内。"
            ),
            user_prompt=f"用户问题：{q}\n\n检索上下文：\n" + "\n\n".join(context_blocks),
            max_tokens=900,
        )
        if llm_reply:
            answer_md = san.sanitize_text(llm_reply).text
        else:
            effective_mode = "local"

    if not answer_md:
        # Deterministic offline Graph-RAG grounded synthesis
        md_lines: List[str] = []
        if top_pages:
            lead = top_pages[0]
            lead_link = f"[[{lead['page_id']}|{lead['title']}]]"
            md_lines.append("### 核心结论")
            md_lines.append("")
            md_lines.append(
                f"基于个人知识库 FTS5 + 图谱 PPR 混合检索，与「**{q}**」最核心相关的卡片是 {lead_link}："
                f"{lead.get('description') or '详见卡片正文。'}"
            )
            md_lines.append("")

            md_lines.append("### 关键机制、取舍与防线")
            md_lines.append("")
            added_bullets = 0
            for p in top_pages[:3]:
                plink = f"[[{p['page_id']}|{p['title']}]]"
                bullets = _extract_relevant_bullets(p["body_markdown"], match_terms, limit=3)
                if bullets:
                    for b in bullets:
                        md_lines.append(f"- {b}（来源：{plink}）")
                        added_bullets += 1
                elif p.get("description"):
                    md_lines.append(f"- **{plink}**：{p['description']}")
                    added_bullets += 1
                human = extract_human_notes(p["body_markdown"])
                if human:
                    first_line = human.splitlines()[0].strip()[:140]
                    if first_line:
                        md_lines.append(f"- **个人批注 ({plink})**：{first_line}")
            if added_bullets == 0 and source_hits:
                for s in source_hits[:3]:
                    md_lines.append(f"- **{s['title']}** (`{s['source_id']}`): {s.get('snippet', '')}")
            md_lines.append("")

        if graph_related:
            md_lines.append("### 图谱多跳关联延伸（PPR 联想）")
            md_lines.append("")
            for g in graph_related[:4]:
                glink = f"[[{g['page_id']}|{g['title']}]]"
                via = " / ".join((g.get("via_titles") or [])[:2])
                via_tag = f"（经由 {via} 关联）" if via else ""
                desc = (g.get("description") or "").strip()[:110]
                md_lines.append(f"- {glink}{via_tag}：{desc}")
            md_lines.append("")

        if not top_pages and source_hits:
            md_lines.append("### 原始脱敏来源命中")
            md_lines.append("")
            for s in source_hits[:4]:
                md_lines.append(f"- **{s['title']}** (`{s['source_id']}` · `{s['source_kind']}`)：{s.get('snippet', '')}")
            md_lines.append("")

        answer_md = san.sanitize_text("\n".join(md_lines).strip()).text

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "question": q,
        "mode": effective_mode,
        "answer_markdown": answer_md,
        "citations_wiki": citations_wiki,
        "citations_sources": citations_sources,
        "match_terms": match_terms,
        "retrieval_stats": {
            "match_mode": search_res.get("match_mode", "fts_and"),
            "fts_wiki_hits": len(wiki_hits),
            "ppr_multihop_hits": len(graph_related),
            "source_hits": len(source_hits),
            "latency_ms": elapsed_ms,
        },
    }
