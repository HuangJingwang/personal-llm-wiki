"""OKF 0.2 / LLM Wiki Incremental Compiler & Knowledge Graph Builder.

Compiles sanitized raw sources from SQLite into first-class Markdown knowledge
pages (Concepts, Patterns, Decisions), computes bidirectional [[wikilinks]],
builds `data/graph.json` with weighted edges and community clusters, and writes
`vault/INDEX.md` + `vault/LOG.md`.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import WikiConfig
from .llm_client import OptionalLLMClient
from .sanitizer import Sanitizer
from .store import WikiStore, utc_now_iso
from .taxonomy import (
    CONCEPT_SPECS,
    DECISION_SPECS,
    DOMAIN_LABELS,
    PATTERN_SPECS,
    extract_key_headings,
    extract_tradeoff_sentences,
    match_score,
)


WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _format_frontmatter(meta: Dict[str, Any]) -> str:
    lines = ["---"]
    for key, val in meta.items():
        if isinstance(val, list):
            if not val:
                lines.append(f"{key}: []")
            elif all(isinstance(x, dict) for x in val):
                lines.append(f"{key}:")
                for item in val:
                    first = True
                    for ik, iv in item.items():
                        prefix = "  - " if first else "    "
                        first = False
                        lines.append(f"{prefix}{ik}: {_yaml_quote(str(iv))}")
            else:
                formatted = ", ".join(_yaml_quote(str(x)) for x in val)
                lines.append(f"{key}: [{formatted}]")
        elif isinstance(val, bool):
            lines.append(f"{key}: {'true' if val else 'false'}")
        elif isinstance(val, (int, float)):
            lines.append(f"{key}: {val}")
        else:
            lines.append(f"{key}: {_yaml_quote(str(val))}")
    lines.append("---")
    return "\n".join(lines)


def _compute_confidence(sources_count: int, has_experience_or_post: bool) -> str:
    if sources_count >= 4 or (sources_count >= 2 and has_experience_or_post):
        return "high"
    if sources_count >= 2:
        return "medium"
    return "low"


def _latest_source_date(sources: List[Dict[str, Any]], fallback: str) -> str:
    dates = [
        (s.get("updated_at") or s.get("published_at") or "")[:10]
        for s in sources
        if (s.get("updated_at") or s.get("published_at"))
    ]
    valid = [d for d in dates if re.match(r"^\d{4}-\d{2}-\d{2}$", d)]
    return max(valid) if valid else fallback


class WikiCompiler:
    """Compiles sanitized sources into an OKF 0.2 Markdown Wiki + Graph JSON."""

    def __init__(
        self,
        config: WikiConfig,
        store: WikiStore,
        sanitizer: Optional[Sanitizer] = None,
        llm_client: Optional[OptionalLLMClient] = None,
    ) -> None:
        self.config = config
        self.store = store
        self.sanitizer = sanitizer or Sanitizer(
            extra_internal_domains=config.sanitizer_cfg.get("extra_internal_domains"),
            extra_codenames=config.sanitizer_cfg.get("extra_codenames"),
        )
        self.llm_client = llm_client or OptionalLLMClient(
            timeout_seconds=int(config.llm_cfg.get("timeout_seconds", 45)),
            sanitizer=self.sanitizer,
        )

    def compile(
        self,
        mode: str = "local",
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        started_at = utc_now_iso()
        today = (reference_date or date.today()).isoformat()
        use_llm = mode == "llm" and self.llm_client.available
        effective_mode = "llm" if use_llm else "local"

        sources = self.store.list_sources()
        vault = self.config.vault_dir
        for sub in ("concepts", "patterns", "decisions", "reviews", "drafts", "checklists"):
            (vault / sub).mkdir(parents=True, exist_ok=True)

        # Step 1: Match sources to Concepts, Patterns, and Decisions
        concept_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        for spec in CONCEPT_SPECS:
            scored = []
            for src in sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(key=lambda x: (-x[0], -(len(x[1].get("published_at") or "")), x[1]["source_id"]))
                concept_matches[spec.slug] = scored

        pattern_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        for spec in PATTERN_SPECS:
            scored = []
            for src in sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(key=lambda x: (-x[0], x[1]["source_id"]))
                pattern_matches[spec.slug] = scored

        decision_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        for spec in DECISION_SPECS:
            scored = []
            for src in sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(key=lambda x: (-x[0], x[1]["source_id"]))
                decision_matches[spec.slug] = scored

        # Active IDs so we NEVER emit broken [[wikilinks]]
        active_concepts = {f"concept/{slug}" for slug in concept_matches}
        active_patterns = {f"pattern/{slug}" for slug in pattern_matches}
        active_decisions = {f"decision/{slug}" for slug in decision_matches}
        all_active_ids = active_concepts | active_patterns | active_decisions

        title_lookup: Dict[str, str] = {}
        for spec in CONCEPT_SPECS:
            title_lookup[f"concept/{spec.slug}"] = spec.title
        for spec in PATTERN_SPECS:
            title_lookup[f"pattern/{spec.slug}"] = spec.title
        for spec in DECISION_SPECS:
            title_lookup[f"decision/{spec.slug}"] = spec.title

        # Reverse mappings for bidirectional linking
        concept_to_patterns: Dict[str, List[str]] = defaultdict(list)
        for pspec in PATTERN_SPECS:
            pid = f"pattern/{pspec.slug}"
            if pid not in active_patterns:
                continue
            for cslug in pspec.related_concepts:
                cid = f"concept/{cslug}"
                if cid in active_concepts:
                    concept_to_patterns[cid].append(pid)

        concept_to_decisions: Dict[str, List[str]] = defaultdict(list)
        for dspec in DECISION_SPECS:
            did = f"decision/{dspec.slug}"
            if did not in active_decisions:
                continue
            for cslug in dspec.related_concepts:
                cid = f"concept/{cslug}"
                if cid in active_concepts:
                    concept_to_decisions[cid].append(did)

        # Clean stale compiled files before regenerating concepts/patterns/decisions
        for folder in ("concepts", "patterns", "decisions"):
            for existing_md in (vault / folder).glob("*.md"):
                existing_md.unlink()

        compiled_pages: List[Dict[str, Any]] = []
        compiled_links: List[Dict[str, Any]] = []

        # Step 2: Compile Concept Pages
        for spec in CONCEPT_SPECS:
            if spec.slug not in concept_matches:
                continue
            matched = [src for _, src in concept_matches[spec.slug]]
            page_id = f"concept/{spec.slug}"
            page, out_links = self._build_concept_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                related_patterns=concept_to_patterns.get(page_id, []),
                related_decisions=concept_to_decisions.get(page_id, []),
                today=today,
                use_llm=use_llm,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)

        # Step 3: Compile Pattern / Anti-Pattern Pages
        for spec in PATTERN_SPECS:
            if spec.slug not in pattern_matches:
                continue
            matched = [src for _, src in pattern_matches[spec.slug]]
            page, out_links = self._build_pattern_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                today=today,
                use_llm=use_llm,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)

        # Step 4: Compile Decision (ADR) Pages
        for spec in DECISION_SPECS:
            if spec.slug not in decision_matches:
                continue
            matched = [src for _, src in decision_matches[spec.slug]]
            page, out_links = self._build_decision_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                today=today,
                use_llm=use_llm,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)

        # Step 5: Compute shared-source co-occurrence links between Concepts
        concept_source_sets: Dict[str, Set[str]] = {
            f"concept/{slug}": {src["source_id"] for _, src in items}
            for slug, items in concept_matches.items()
        }
        concept_ids_sorted = sorted(concept_source_sets.keys())
        existing_edges = {(lk["source_page_id"], lk["target_page_id"]) for lk in compiled_links}
        for i, cid_a in enumerate(concept_ids_sorted):
            for cid_b in concept_ids_sorted[i + 1 :]:
                shared = concept_source_sets[cid_a] & concept_source_sets[cid_b]
                if len(shared) >= 2:
                    weight = round(1.0 + 0.5 * len(shared), 2)
                    if (cid_a, cid_b) not in existing_edges:
                        compiled_links.append(
                            {
                                "source_page_id": cid_a,
                                "target_page_id": cid_b,
                                "relation": "co_occurs_with",
                                "weight": weight,
                            }
                        )
                        existing_edges.add((cid_a, cid_b))

        # Step 6: Write compiled Markdown files to vault/ (sanitized final guard)
        for page in compiled_pages:
            clean_body = self.sanitizer.sanitize_text(page["body_markdown"]).text
            page["body_markdown"] = clean_body
            out_path = vault / page["file_path"]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(clean_body, encoding="utf-8")

        # Persist to SQLite + FTS5
        self.store.replace_wiki_pages_by_types(
            ("concept", "pattern", "decision"), compiled_pages, compiled_links
        )

        # Step 7: Build & write data/graph.json
        graph = self.build_graph_json()
        self.config.graph_path.parent.mkdir(parents=True, exist_ok=True)
        self.config.graph_path.write_text(
            json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Step 8: Run linter & write vault/INDEX.md and vault/LOG.md
        from .linter import lint_wiki

        lint_report = lint_wiki(self.config, self.store, self.sanitizer, reference_date=reference_date)
        self.write_index_md(lint_report, today)
        self.append_log_md(
            today=today,
            mode=effective_mode,
            counts={
                "concepts": len(active_concepts),
                "patterns": len(active_patterns),
                "decisions": len(active_decisions),
                "links": len(compiled_links),
                "health_score": lint_report["health_score"],
            },
        )

        run_id = self.store.record_run(
            action="compile",
            mode=effective_mode,
            ingested_count=len(compiled_pages),
            details={
                "concepts": len(active_concepts),
                "patterns": len(active_patterns),
                "decisions": len(active_decisions),
                "links": len(compiled_links),
                "graph_nodes": len(graph["nodes"]),
                "graph_edges": len(graph["edges"]),
                "health_score": lint_report["health_score"],
            },
            started_at=started_at,
        )
        self.store.add_audit_log(
            event_type="compile",
            summary=(
                f"Compile run #{run_id} ({effective_mode}): {len(active_concepts)} concepts, "
                f"{len(active_patterns)} patterns, {len(active_decisions)} decisions, "
                f"health={lint_report['health_score']}/100."
            ),
            payload={"run_id": run_id, "mode": effective_mode, "health_score": lint_report["health_score"]},
        )

        return {
            "run_id": run_id,
            "mode": effective_mode,
            "concepts": len(active_concepts),
            "patterns": len(active_patterns),
            "decisions": len(active_decisions),
            "total_pages": len(compiled_pages),
            "links": len(compiled_links),
            "graph_path": str(self.config.graph_path),
            "index_path": str(vault / "INDEX.md"),
            "health_score": lint_report["health_score"],
        }

    def _build_concept_page(
        self,
        *,
        spec: Any,
        matched_sources: List[Dict[str, Any]],
        active_ids: Set[str],
        title_lookup: Dict[str, str],
        related_patterns: List[str],
        related_decisions: List[str],
        today: str,
        use_llm: bool,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        page_id = f"concept/{spec.slug}"
        latest_date = _latest_source_date(matched_sources, today)
        has_primary = any(
            s["source_kind"].startswith("aster_") or s["source_kind"].startswith("experience")
            for s in matched_sources
        )
        confidence = _compute_confidence(len(matched_sources), has_primary)

        provenance = [
            {
                "source_id": s["source_id"],
                "title": s["title"],
                "date": (s.get("published_at") or s.get("updated_at") or today)[:10],
                "kind": s["source_kind"],
            }
            for s in matched_sources[:12]
        ]

        out_links: List[Dict[str, Any]] = []
        link_strings: List[str] = []

        related_concept_ids = [
            f"concept/{cslug}"
            for cslug in spec.related_concepts
            if f"concept/{cslug}" in active_ids and f"concept/{cslug}" != page_id
        ]
        for cid in related_concept_ids:
            link_strings.append(f"[[{cid}|{title_lookup[cid]}]]")
            out_links.append({"source_page_id": page_id, "target_page_id": cid, "relation": "relates_to", "weight": 2.0})
        for pid in related_patterns:
            link_strings.append(f"[[{pid}|{title_lookup[pid]}]]")
            out_links.append({"source_page_id": page_id, "target_page_id": pid, "relation": "has_pattern", "weight": 2.5})
        for did in related_decisions:
            link_strings.append(f"[[{did}|{title_lookup[did]}]]")
            out_links.append({"source_page_id": page_id, "target_page_id": did, "relation": "governed_by", "weight": 2.5})

        # Extract real mechanism headings & tradeoff insights from matched sources
        key_headings: List[str] = []
        tradeoffs: List[str] = []
        for s in matched_sources[:6]:
            for h in extract_key_headings(s["body_markdown"], limit=4):
                if h not in key_headings:
                    key_headings.append(h)
            for t in extract_tradeoff_sentences(s["body_markdown"], limit=2):
                if t not in tradeoffs:
                    tradeoffs.append(t)

        # Evolution timeline sorted chronologically
        timeline = sorted(
            matched_sources,
            key=lambda s: (s.get("published_at") or s.get("updated_at") or "0000-00-00", s["source_id"]),
        )[-8:]

        # Optional LLM synthesis enrichment
        llm_synthesis = ""
        if use_llm:
            src_digest = "\n".join(
                f"- [{s['published_at']}] {s['title']}: {s['summary']}" for s in matched_sources[:8]
            )
            llm_synthesis = (
                self.llm_client.complete(
                    system_prompt=(
                        "你是个人 OKF / LLM Wiki 知识编译器。请用简洁、克制、问题驱动的中文技术表达，"
                        "基于给定来源总结核心机制与边界，不编造未出现的数据或故事，不超过 220 字。"
                    ),
                    user_prompt=f"主题：{spec.title}\n定义：{spec.description}\n来源摘要：\n{src_digest}",
                    max_tokens=450,
                )
                or ""
            )

        fm = _format_frontmatter(
            {
                "okf_version": "0.2",
                "type": "Concept",
                "id": page_id,
                "slug": spec.slug,
                "title": spec.title,
                "description": spec.description,
                "domain": spec.domain,
                "tags": list(spec.tags),
                "status": "active",
                "confidence": confidence,
                "sources_count": len(matched_sources),
                "source_latest_at": latest_date,
                "updated_at": today,
                "last_verified": today,
                "provenance": provenance[:6],
                "links": link_strings,
            }
        )

        lines = [
            fm,
            "",
            f"# {spec.title}",
            "",
            f"> **领域**：`{DOMAIN_LABELS.get(spec.domain, spec.domain)}` ｜ **信任等级**：`{confidence}` ｜ **支撑来源**：{len(matched_sources)} 份 ｜ **最近活跃**：`{latest_date}`",
            "",
            "## 核心定义与边界",
            "",
            spec.description,
            "",
        ]
        if llm_synthesis:
            lines.extend(["### 跨文档综合洞察（LLM 增强）", "", llm_synthesis.strip(), ""])

        if key_headings:
            lines.extend(["## 核心机制与知识骨架", ""])
            for h in key_headings[:10]:
                lines.append(f"- {h}")
            lines.append("")

        if tradeoffs:
            lines.extend(["## 实践边界与关键取舍", ""])
            for t in tradeoffs[:6]:
                lines.append(f"- {t}")
            lines.append("")

        if timeline:
            lines.extend(["## 个人认知与实践演进时间线", ""])
            for s in timeline:
                d = (s.get("published_at") or s.get("updated_at") or today)[:10]
                summ = (s.get("summary") or "").replace("\n", " ").strip()[:110]
                tail = f" — {summ}" if summ else ""
                lines.append(f"- `{d}` **{s['title']}** (`{s['source_kind']}`){tail}")
            lines.append("")

        if related_patterns or related_decisions or related_concept_ids:
            lines.extend(["## 双向关联网络", ""])
            if related_patterns:
                lines.append("### 关联工程模式与反模式")
                for pid in related_patterns:
                    lines.append(f"- [[{pid}|{title_lookup[pid]}]]")
                lines.append("")
            if related_decisions:
                lines.append("### 关联架构决策（ADR）")
                for did in related_decisions:
                    lines.append(f"- [[{did}|{title_lookup[did]}]]")
                lines.append("")
            if related_concept_ids:
                lines.append("### 相邻概念节点")
                for cid in related_concept_ids:
                    lines.append(f"- [[{cid}|{title_lookup[cid]}]]")
                lines.append("")

        lines.extend(
            [
                "## 来源溯源 (Provenance)",
                "",
                "| 来源 ID | 标题 | 类型 | 日期 |",
                "|---|---|---|---|",
            ]
        )
        for p in provenance:
            lines.append(f"| `{p['source_id']}` | {p['title']} | `{p['kind']}` | `{p['date']}` |")
        lines.append("")

        body_md = "\n".join(lines)
        page_record = {
            "page_id": page_id,
            "page_type": "concept",
            "slug": spec.slug,
            "title": spec.title,
            "description": spec.description,
            "domain": spec.domain,
            "tags": list(spec.tags),
            "status": "active",
            "confidence": confidence,
            "file_path": f"concepts/{spec.slug}.md",
            "body_markdown": body_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(matched_sources),
            "updated_at": latest_date,
            "last_verified": today,
        }
        return page_record, out_links

    def _build_pattern_page(
        self,
        *,
        spec: Any,
        matched_sources: List[Dict[str, Any]],
        active_ids: Set[str],
        title_lookup: Dict[str, str],
        today: str,
        use_llm: bool,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        page_id = f"pattern/{spec.slug}"
        latest_date = _latest_source_date(matched_sources, today)
        confidence = _compute_confidence(len(matched_sources), True)

        provenance = [
            {
                "source_id": s["source_id"],
                "title": s["title"],
                "date": (s.get("published_at") or s.get("updated_at") or today)[:10],
                "kind": s["source_kind"],
            }
            for s in matched_sources[:10]
        ]

        out_links: List[Dict[str, Any]] = []
        link_strings: List[str] = []
        for cslug in spec.related_concepts:
            cid = f"concept/{cslug}"
            if cid in active_ids:
                link_strings.append(f"[[{cid}|{title_lookup[cid]}]]")
                out_links.append({"source_page_id": page_id, "target_page_id": cid, "relation": "applies_to", "weight": 2.5})

        # Collect concrete sanitized evidence snippets from experience packs
        exp_evidence: List[Tuple[str, str, str]] = []
        for s in matched_sources:
            meta = s.get("metadata") or {}
            if s["source_kind"] == "experience_entry":
                miss = str(meta.get("miss_pattern") or "").strip()
                must = str(meta.get("must_check") or "").strip()
                if miss or must:
                    exp_evidence.append((s["title"], miss, must))

        fm = _format_frontmatter(
            {
                "okf_version": "0.2",
                "type": "Pattern",
                "pattern_kind": spec.pattern_kind,
                "severity": spec.severity,
                "id": page_id,
                "slug": spec.slug,
                "title": spec.title,
                "description": spec.description,
                "domain": spec.domain,
                "tags": [spec.pattern_kind, spec.severity, spec.domain],
                "status": "active",
                "confidence": confidence,
                "sources_count": len(matched_sources),
                "source_latest_at": latest_date,
                "updated_at": today,
                "last_verified": today,
                "provenance": provenance[:6],
                "links": link_strings,
            }
        )

        kind_label = "反模式防线 (Anti-Pattern)" if spec.pattern_kind == "anti-pattern" else "工程模式 (Pattern)"
        lines = [
            fm,
            "",
            f"# {spec.title}",
            "",
            f"> **卡片类型**：`{kind_label}` ｜ **风险等级**：`{spec.severity}` ｜ **领域**：`{DOMAIN_LABELS.get(spec.domain, spec.domain)}` ｜ **来源证据**：{len(matched_sources)} 份",
            "",
            "## 问题场景",
            "",
            spec.scenario,
            "",
            "## 根因剖析",
            "",
            spec.root_cause,
            "",
            "## 解法要点与防线",
            "",
        ]
        for pt in spec.solution_points:
            lines.append(f"- {pt}")
        lines.extend(["", "## 权衡取舍", ""])
        for tr in spec.tradeoffs:
            lines.append(f"- {tr}")

        lines.extend(["", "## PR 前自查清单", ""])
        for chk in spec.checklist_items:
            lines.append(f"- [ ] {chk}")

        if exp_evidence:
            lines.extend(["", "## 一线脱敏经验佐证", ""])
            for etitle, miss, must in exp_evidence[:5]:
                lines.append(f"### {etitle}")
                if miss:
                    lines.append(f"- **漏检/踩坑特征**：{miss}")
                if must:
                    lines.append(f"- **必查防线**：{must}")
                lines.append("")

        if link_strings:
            lines.extend(["## 关联概念", ""])
            for lk in link_strings:
                lines.append(f"- {lk}")
            lines.append("")

        lines.extend(
            [
                "## 来源溯源 (Provenance)",
                "",
                "| 来源 ID | 标题 | 类型 | 日期 |",
                "|---|---|---|---|",
            ]
        )
        for p in provenance:
            lines.append(f"| `{p['source_id']}` | {p['title']} | `{p['kind']}` | `{p['date']}` |")
        lines.append("")

        body_md = "\n".join(lines)
        page_record = {
            "page_id": page_id,
            "page_type": "pattern",
            "slug": spec.slug,
            "title": spec.title,
            "description": spec.description,
            "domain": spec.domain,
            "tags": [spec.pattern_kind, spec.severity, spec.domain],
            "status": "active",
            "confidence": confidence,
            "file_path": f"patterns/{spec.slug}.md",
            "body_markdown": body_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(matched_sources),
            "updated_at": latest_date,
            "last_verified": today,
        }
        return page_record, out_links

    def _build_decision_page(
        self,
        *,
        spec: Any,
        matched_sources: List[Dict[str, Any]],
        active_ids: Set[str],
        title_lookup: Dict[str, str],
        today: str,
        use_llm: bool,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        page_id = f"decision/{spec.slug}"
        latest_date = _latest_source_date(matched_sources, today)
        confidence = _compute_confidence(len(matched_sources), True)

        provenance = [
            {
                "source_id": s["source_id"],
                "title": s["title"],
                "date": (s.get("published_at") or s.get("updated_at") or today)[:10],
                "kind": s["source_kind"],
            }
            for s in matched_sources[:8]
        ]

        out_links: List[Dict[str, Any]] = []
        link_strings: List[str] = []
        for cslug in spec.related_concepts:
            cid = f"concept/{cslug}"
            if cid in active_ids:
                link_strings.append(f"[[{cid}|{title_lookup[cid]}]]")
                out_links.append({"source_page_id": page_id, "target_page_id": cid, "relation": "decides_for", "weight": 2.5})
        for pslug in spec.related_patterns:
            pid = f"pattern/{pslug}"
            if pid in active_ids:
                link_strings.append(f"[[{pid}|{title_lookup[pid]}]]")
                out_links.append({"source_page_id": page_id, "target_page_id": pid, "relation": "enforces", "weight": 2.0})

        fm = _format_frontmatter(
            {
                "okf_version": "0.2",
                "type": "Decision",
                "id": page_id,
                "slug": spec.slug,
                "title": spec.title,
                "description": spec.description,
                "domain": spec.domain,
                "tags": ["ADR", "架构决策", spec.domain],
                "status": "accepted",
                "confidence": confidence,
                "sources_count": len(matched_sources),
                "source_latest_at": latest_date,
                "updated_at": today,
                "last_verified": today,
                "provenance": provenance[:6],
                "links": link_strings,
            }
        )

        lines = [
            fm,
            "",
            f"# {spec.title}",
            "",
            f"> **决策状态**：`Accepted` ｜ **领域**：`{DOMAIN_LABELS.get(spec.domain, spec.domain)}` ｜ **依据来源**：{len(matched_sources)} 份",
            "",
            "## 背景与约束 (Context)",
            "",
            spec.context,
            "",
            "## 核心决策 (Decision)",
            "",
            spec.decision,
            "",
            "## 放弃的备选方案",
            "",
        ]
        for alt in spec.alternatives_rejected:
            lines.append(f"- {alt}")
        lines.extend(["", "## 权衡取舍与代价 (Trade-offs)", ""])
        for tr in spec.tradeoffs:
            lines.append(f"- {tr}")
        lines.extend(["", "## 何时重新评估 (Revisit Conditions)", ""])
        for rv in spec.revisit_when:
            lines.append(f"- {rv}")

        if link_strings:
            lines.extend(["", "## 关联知识节点", ""])
            for lk in link_strings:
                lines.append(f"- {lk}")

        lines.extend(
            [
                "",
                "## 来源溯源 (Provenance)",
                "",
                "| 来源 ID | 标题 | 类型 | 日期 |",
                "|---|---|---|---|",
            ]
        )
        for p in provenance:
            lines.append(f"| `{p['source_id']}` | {p['title']} | `{p['kind']}` | `{p['date']}` |")
        lines.append("")

        body_md = "\n".join(lines)
        page_record = {
            "page_id": page_id,
            "page_type": "decision",
            "slug": spec.slug,
            "title": spec.title,
            "description": spec.description,
            "domain": spec.domain,
            "tags": ["ADR", "架构决策", spec.domain],
            "status": "accepted",
            "confidence": confidence,
            "file_path": f"decisions/{spec.slug}.md",
            "body_markdown": body_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(matched_sources),
            "updated_at": latest_date,
            "last_verified": today,
        }
        return page_record, out_links

    def build_graph_json(self) -> Dict[str, Any]:
        """Construct `data/graph.json` with nodes, weighted edges, degree stats, and community clusters."""
        pages = self.store.list_wiki_pages()
        core_pages = [p for p in pages if p["page_type"] in ("concept", "pattern", "decision")]
        page_map = {p["page_id"]: p for p in core_pages}

        edges_dict: Dict[Tuple[str, str], Dict[str, Any]] = {}
        degree_counter: Counter = Counter()

        with self.store._connect() as conn:
            rows = conn.execute(
                "SELECT source_page_id, target_page_id, relation, weight FROM wiki_links"
            ).fetchall()

        for r in rows:
            s, t = r["source_page_id"], r["target_page_id"]
            if s not in page_map or t not in page_map or s == t:
                continue
            pair = (min(s, t), max(s, t))
            if pair in edges_dict:
                edges_dict[pair]["weight"] = round(
                    max(edges_dict[pair]["weight"], float(r["weight"])), 2
                )
            else:
                edges_dict[pair] = {
                    "source": s,
                    "target": t,
                    "relation": r["relation"],
                    "weight": round(float(r["weight"]), 2),
                }
                degree_counter[s] += 1
                degree_counter[t] += 1

        # Domain-based + connectivity community clustering
        communities_map: Dict[str, List[str]] = defaultdict(list)
        nodes: List[Dict[str, Any]] = []
        for p in core_pages:
            domain = p["domain"]
            communities_map[domain].append(p["page_id"])
            nodes.append(
                {
                    "id": p["page_id"],
                    "type": p["page_type"],
                    "slug": p["slug"],
                    "title": p["title"],
                    "description": p["description"],
                    "domain": domain,
                    "community": DOMAIN_LABELS.get(domain, domain),
                    "confidence": p["confidence"],
                    "status": p["status"],
                    "sources_count": p["sources_count"],
                    "degree": degree_counter[p["page_id"]],
                    "updated_at": p["updated_at"],
                    "tags": p["tags"],
                }
            )

        communities = [
            {
                "id": domain,
                "label": DOMAIN_LABELS.get(domain, domain),
                "size": len(member_ids),
                "members": member_ids,
            }
            for domain, member_ids in sorted(
                communities_map.items(), key=lambda kv: -len(kv[1])
            )
        ]

        return {
            "generated_at": utc_now_iso(),
            "stats": {
                "nodes": len(nodes),
                "edges": len(edges_dict),
                "communities": len(communities),
            },
            "communities": communities,
            "nodes": nodes,
            "edges": list(edges_dict.values()),
        }

    def write_index_md(self, lint_report: Dict[str, Any], today: str) -> Path:
        """Generate `vault/INDEX.md` — the OKF 0.2 Bundle master index and health overview."""
        stats = self.store.get_stats()
        pages = self.store.list_wiki_pages()
        by_type: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for p in pages:
            by_type[p["page_type"]].append(p)

        lines = [
            "---",
            'okf_version: "0.2"',
            'type: "Index"',
            f'title: "{self.config.wiki_title} — 全局目录与健康巡检"',
            f'updated_at: "{today}"',
            f"health_score: {lint_report['health_score']}",
            "---",
            "",
            f"# {self.config.wiki_title} — 全局知识目录",
            "",
            "> **编译型 OKF 0.2 个人知识库**：所有 Markdown 卡片均为人类与 AI 共享的一等公民，支持 `[[wikilink]]` 双向跳转、来源溯源（Provenance）与 SQLite FTS5 毫秒检索。",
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
            lines.append(
                f"- [[{p['page_id']}|{p['title']}]] (`{p['domain']}` · {p['sources_count']} 份来源 · 最近活跃 `{p['updated_at']}`)"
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
                lines.append(f"- [[{p['page_id']}|{p['title']}]] (`{p['page_type']}` · `{p['updated_at']}`)")

        lines.extend(
            [
                "",
                "## Wiki 健康巡检摘要 (`lint`)",
                "",
                f"- **健康度评分**：`{lint_report['health_score']}/100`",
                f"- **断链检测**：{lint_report['summary']['broken_links']} 处",
                f"- **孤岛节点**：{lint_report['summary']['orphan_pages']} 处",
                f"- **长期未更新主题（>{self.config.stale_days} 天）**：{lint_report['summary']['stale_pages']} 处",
                f"- **脱敏泄露复核**：{lint_report['summary']['sanitization_leaks']} 处（目标恒为 0）",
                "",
            ]
        )

        index_path = self.config.vault_dir / "INDEX.md"
        index_path.write_text("\n".join(lines), encoding="utf-8")
        return index_path

    def append_log_md(self, today: str, mode: str, counts: Dict[str, Any]) -> Path:
        """Maintain `vault/LOG.md` per OKF 0.2 change-log convention."""
        log_path = self.config.vault_dir / "LOG.md"
        if not log_path.exists():
            header = (
                "---\n"
                'okf_version: "0.2"\n'
                'type: "Log"\n'
                'title: "Wiki Compilation & Distillation Log"\n'
                "---\n\n"
                "# OKF Wiki 编译与蒸馏变更日志\n\n"
                "| 时间 (UTC) | 模式 | 概念 | 模式 | 决策 | 关联边 | 健康分 |\n"
                "|---|---|---|---|---|---|---|\n"
            )
            log_path.write_text(header, encoding="utf-8")
        entry = (
            f"| `{utc_now_iso()}` | `{mode}` | {counts['concepts']} | "
            f"{counts['patterns']} | {counts['decisions']} | {counts['links']} | "
            f"{counts['health_score']}/100 |\n"
        )
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(entry)
        return log_path
