"""OKF 0.2 / LLM Wiki Incremental Compiler (Human-Safe & Atomic).

Compiles sanitized raw sources from SQLite into first-class Markdown knowledge
pages (Concepts + Dynamic Candidate Concepts, Patterns, Decisions) using the
Human-Machine Partition Protocol (`AUTO` / `HUMAN` blocks, `managed_by`, `locked`),
atomic `.tmp` + `os.replace()` writes, SQLite-cached optional LLM synthesis, and
post-render safe pruning of obsolete `managed_by: auto` artifacts only.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import WikiConfig
from .frontmatter import (
    atomic_write_text,
    build_page_record_from_disk,
    compose_partitioned_document,
    format_frontmatter as _format_frontmatter,
    inspect_existing_vault_file,
)
from .graph_builder import build_graph_json as _build_graph_json
from .index_writer import append_log_md as _append_log_md
from .index_writer import write_index_md as _write_index_md
from .llm_client import OptionalLLMClient
from .sanitizer import Sanitizer
from .store import WikiStore, utc_now_iso
from .taxonomy import (
    CONCEPT_SPECS,
    DECISION_SPECS,
    DOMAIN_LABELS,
    PATTERN_SPECS,
    ConceptSpec,
    discover_dynamic_concepts,
    extract_key_headings,
    extract_tradeoff_sentences,
    is_auto_command_noise,
    is_knowledge_source,
    match_score,
)


WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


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
    """Compiles sanitized sources into a human-safe OKF 0.2 Markdown Wiki + Graph JSON."""

    def __init__(
        self,
        config: WikiConfig,
        store: WikiStore,
        sanitizer: Optional[Sanitizer] = None,
        llm_client: Optional[OptionalLLMClient] = None,
    ) -> None:
        self.config = config
        self.store = store
        self.sanitizer = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
        self.llm_client = llm_client or OptionalLLMClient(
            timeout_seconds=int(config.llm_cfg.get("timeout_seconds", 45)),
            sanitizer=self.sanitizer,
            store=self.store,
        )
        if self.llm_client.store is None:
            self.llm_client.store = self.store

    def compile(
        self,
        mode: str = "local",
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        started_at = utc_now_iso()
        today = (reference_date or date.today()).isoformat()
        mode_info = self.llm_client.resolve_mode(mode)
        requested_mode = mode_info["requested_mode"] or "local"
        effective_mode = mode_info["effective_mode"] or "local"
        fallback_reason = mode_info["fallback_reason"]
        use_llm = effective_mode == "llm"

        all_sources = self.store.list_sources()
        # Exclude git_theme_7d / git_theme_30d (weekly review only) and auto-command noise
        knowledge_sources = [
            s
            for s in all_sources
            if is_knowledge_source(s) and not is_auto_command_noise(s)
        ]

        vault = self.config.vault_dir
        for sub in ("concepts", "patterns", "decisions", "reviews", "drafts", "checklists"):
            (vault / sub).mkdir(parents=True, exist_ok=True)

        # Step 0: Pre-scan existing files on disk (NEVER unlink before rendering completes!)
        folder_to_type = {"concepts": "concept", "patterns": "pattern", "decisions": "decision"}
        existing_by_rel: Dict[str, Dict[str, Any]] = {}
        protected_rel: Dict[str, Dict[str, Any]] = {}
        for folder, ptype in folder_to_type.items():
            for md_file in sorted((vault / folder).glob("*.md")):
                info = inspect_existing_vault_file(md_file)
                if not info:
                    continue
                rel = str(md_file.relative_to(vault))
                info["rel_path"] = rel
                info["default_type"] = ptype
                existing_by_rel[rel] = info
                if info["is_protected"]:
                    protected_rel[rel] = info

        # Step 1: Match sources to curated Concepts, Patterns, Decisions + Dynamic Candidate Concepts
        concept_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        covered_source_ids: Set[str] = set()
        for spec in CONCEPT_SPECS:
            scored = []
            for src in knowledge_sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(
                    key=lambda x: (
                        -x[0],
                        -(len(x[1].get("published_at") or "")),
                        x[1]["source_id"],
                    )
                )
                concept_matches[spec.slug] = scored
                for _, src in scored:
                    covered_source_ids.add(src["source_id"])

        dynamic_concepts = discover_dynamic_concepts(
            knowledge_sources, covered_source_ids, CONCEPT_SPECS, max_candidates=5
        )
        all_concept_specs: List[ConceptSpec] = list(CONCEPT_SPECS) + [sp for sp, _ in dynamic_concepts]
        for dyn_spec, dyn_sources in dynamic_concepts:
            concept_matches[dyn_spec.slug] = [(5, s) for s in dyn_sources]

        pattern_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        for spec in PATTERN_SPECS:
            scored = []
            for src in knowledge_sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(key=lambda x: (-x[0], x[1]["source_id"]))
                pattern_matches[spec.slug] = scored

        decision_matches: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}
        for spec in DECISION_SPECS:
            scored = []
            for src in knowledge_sources:
                sc = match_score(src, spec.keywords)
                if sc >= 5:
                    scored.append((sc, src))
            if scored:
                scored.sort(key=lambda x: (-x[0], x[1]["source_id"]))
                decision_matches[spec.slug] = scored

        # Build active IDs (curated + dynamic + protected human files) so we NEVER emit broken links
        active_concepts = {f"concept/{slug}" for slug in concept_matches}
        active_patterns = {f"pattern/{slug}" for slug in pattern_matches}
        active_decisions = {f"decision/{slug}" for slug in decision_matches}

        title_lookup: Dict[str, str] = {}
        for spec in all_concept_specs:
            title_lookup[f"concept/{spec.slug}"] = spec.title
        for spec in PATTERN_SPECS:
            title_lookup[f"pattern/{spec.slug}"] = spec.title
        for spec in DECISION_SPECS:
            title_lookup[f"decision/{spec.slug}"] = spec.title

        # Include protected/human-only cards in active ID lookup
        for rel, info in protected_rel.items():
            rec, _ = build_page_record_from_disk(info, vault, info["default_type"], today)
            pid = rec["page_id"]
            title_lookup[pid] = rec["title"]
            if rec["page_type"] == "concept":
                active_concepts.add(pid)
            elif rec["page_type"] == "pattern":
                active_patterns.add(pid)
            elif rec["page_type"] == "decision":
                active_decisions.add(pid)

        all_active_ids = active_concepts | active_patterns | active_decisions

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

        # Step 2: Render ALL pages in memory first (no disk mutation yet!)
        compiled_pages: List[Dict[str, Any]] = []
        compiled_links: List[Dict[str, Any]] = []
        files_to_write: List[Tuple[Path, str]] = []
        touched_rel_paths: Set[str] = set()
        preserved_human_count = 0

        # Concepts (curated + dynamic candidates)
        for spec in all_concept_specs:
            if spec.slug not in concept_matches:
                continue
            rel_path = f"concepts/{spec.slug}.md"
            touched_rel_paths.add(rel_path)
            if rel_path in protected_rel:
                rec, out_links = build_page_record_from_disk(
                    protected_rel[rel_path], vault, "concept", today
                )
                compiled_pages.append(rec)
                compiled_links.extend(out_links)
                preserved_human_count += 1
                continue

            matched = [src for _, src in concept_matches[spec.slug]]
            page_id = f"concept/{spec.slug}"
            existing_raw = existing_by_rel[rel_path]["raw"] if rel_path in existing_by_rel else None
            page, out_links = self._build_concept_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                related_patterns=concept_to_patterns.get(page_id, []),
                related_decisions=concept_to_decisions.get(page_id, []),
                today=today,
                use_llm=use_llm,
                existing_markdown=existing_raw,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)
            files_to_write.append((vault / rel_path, page["body_markdown"]))

        # Patterns
        for spec in PATTERN_SPECS:
            if spec.slug not in pattern_matches:
                continue
            rel_path = f"patterns/{spec.slug}.md"
            touched_rel_paths.add(rel_path)
            if rel_path in protected_rel:
                rec, out_links = build_page_record_from_disk(
                    protected_rel[rel_path], vault, "pattern", today
                )
                compiled_pages.append(rec)
                compiled_links.extend(out_links)
                preserved_human_count += 1
                continue

            matched = [src for _, src in pattern_matches[spec.slug]]
            existing_raw = existing_by_rel[rel_path]["raw"] if rel_path in existing_by_rel else None
            page, out_links = self._build_pattern_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                today=today,
                use_llm=use_llm,
                existing_markdown=existing_raw,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)
            files_to_write.append((vault / rel_path, page["body_markdown"]))

        # Decisions (ADRs)
        for spec in DECISION_SPECS:
            if spec.slug not in decision_matches:
                continue
            rel_path = f"decisions/{spec.slug}.md"
            touched_rel_paths.add(rel_path)
            if rel_path in protected_rel:
                rec, out_links = build_page_record_from_disk(
                    protected_rel[rel_path], vault, "decision", today
                )
                compiled_pages.append(rec)
                compiled_links.extend(out_links)
                preserved_human_count += 1
                continue

            matched = [src for _, src in decision_matches[spec.slug]]
            existing_raw = existing_by_rel[rel_path]["raw"] if rel_path in existing_by_rel else None
            page, out_links = self._build_decision_page(
                spec=spec,
                matched_sources=matched,
                active_ids=all_active_ids,
                title_lookup=title_lookup,
                today=today,
                use_llm=use_llm,
                existing_markdown=existing_raw,
            )
            compiled_pages.append(page)
            compiled_links.extend(out_links)
            files_to_write.append((vault / rel_path, page["body_markdown"]))

        # Index any extra protected/human/hybrid files on disk that were NOT part of auto specs
        prunable_paths: List[Path] = []
        for rel_path, info in existing_by_rel.items():
            if rel_path in touched_rel_paths:
                continue
            if info["is_protected"] or info["human_notes"] or info["managed_by"] in ("human", "hybrid"):
                rec, out_links = build_page_record_from_disk(
                    info, vault, info["default_type"], today
                )
                compiled_pages.append(rec)
                compiled_links.extend(out_links)
                preserved_human_count += 1
                if rec["page_type"] == "concept":
                    active_concepts.add(rec["page_id"])
                elif rec["page_type"] == "pattern":
                    active_patterns.add(rec["page_id"])
                elif rec["page_type"] == "decision":
                    active_decisions.add(rec["page_id"])
            elif info["can_auto_prune"]:
                prunable_paths.append(info["path"])

        # Step 3: Shared-source co-occurrence links between Concepts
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

        # Step 4: Atomically write all rendered files to disk
        for out_path, content in files_to_write:
            atomic_write_text(out_path, content)

        # Step 5: ONLY AFTER all writes succeeded, prune stale confirmed `managed_by: auto` files
        pruned_count = 0
        for stale_path in prunable_paths:
            try:
                if stale_path.exists():
                    stale_path.unlink()
                    pruned_count += 1
            except OSError:
                pass

        # Persist to SQLite + FTS5
        self.store.replace_wiki_pages_by_types(
            ("concept", "pattern", "decision"), compiled_pages, compiled_links
        )

        # Step 6: Build & atomically write data/graph.json
        graph = self.build_graph_json()
        atomic_write_text(
            self.config.graph_path,
            json.dumps(graph, ensure_ascii=False, indent=2),
        )

        # Record runtime fallback if LLM requested & available but failed mid-run
        if use_llm and self.llm_client.last_error and self.llm_client.api_calls > 0:
            fallback_reason = f"llm_partial_error({self.llm_client.last_error})"

        # Step 7: Refresh vault/INDEX.md first so stale links never distort health_score,
        # then run final linter & atomically write vault/INDEX.md and vault/LOG.md
        from .linter import lint_wiki

        pre_lint = lint_wiki(
            self.config, self.store, self.sanitizer, reference_date=reference_date
        )
        self.write_index_md(pre_lint, today)
        lint_report = lint_wiki(
            self.config, self.store, self.sanitizer, reference_date=reference_date
        )
        if lint_report["health_score"] != pre_lint["health_score"]:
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

        run_details = {
            "requested_mode": requested_mode,
            "effective_mode": effective_mode,
            "fallback_reason": fallback_reason,
            "llm_cache_hits": self.llm_client.cache_hits,
            "llm_api_calls": self.llm_client.api_calls,
            "concepts": len(active_concepts),
            "dynamic_concepts": len(dynamic_concepts),
            "patterns": len(active_patterns),
            "decisions": len(active_decisions),
            "preserved_human_pages": preserved_human_count,
            "pruned_auto_pages": pruned_count,
            "links": len(compiled_links),
            "graph_nodes": len(graph["nodes"]),
            "graph_edges": len(graph["edges"]),
            "health_score": lint_report["health_score"],
        }

        run_id = self.store.record_run(
            action="compile",
            mode=effective_mode,
            ingested_count=len(compiled_pages),
            details=run_details,
            started_at=started_at,
        )
        self.store.add_audit_log(
            event_type="compile",
            summary=(
                f"Compile run #{run_id} (req={requested_mode}, eff={effective_mode}"
                + (f", fallback={fallback_reason}" if fallback_reason else "")
                + f"): {len(active_concepts)} concepts ({len(dynamic_concepts)} dynamic), "
                f"{len(active_patterns)} patterns, {len(active_decisions)} decisions, "
                f"health={lint_report['health_score']}/100."
            ),
            payload={"run_id": run_id, **run_details},
        )

        return {
            "run_id": run_id,
            "mode": effective_mode,
            "requested_mode": requested_mode,
            "effective_mode": effective_mode,
            "fallback_reason": fallback_reason,
            "llm_cache_hits": self.llm_client.cache_hits,
            "llm_api_calls": self.llm_client.api_calls,
            "concepts": len(active_concepts),
            "dynamic_concepts": len(dynamic_concepts),
            "patterns": len(active_patterns),
            "decisions": len(active_decisions),
            "preserved_human_pages": preserved_human_count,
            "total_pages": len(compiled_pages),
            "links": len(compiled_links),
            "graph_path": str(self.config.graph_path),
            "index_path": str(vault / "INDEX.md"),
            "health_score": lint_report["health_score"],
        }

    def _build_concept_page(
        self,
        *,
        spec: ConceptSpec,
        matched_sources: List[Dict[str, Any]],
        active_ids: Set[str],
        title_lookup: Dict[str, str],
        related_patterns: List[str],
        related_decisions: List[str],
        today: str,
        use_llm: bool,
        existing_markdown: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        page_id = f"concept/{spec.slug}"
        latest_date = _latest_source_date(matched_sources, today)
        has_primary = any(
            s["source_kind"].startswith("aster_") or s["source_kind"].startswith("experience")
            for s in matched_sources
        )
        confidence = (
            "medium" if spec.is_dynamic and len(matched_sources) >= 3 else
            ("low" if spec.is_dynamic else _compute_confidence(len(matched_sources), has_primary))
        )
        status = "draft" if spec.is_dynamic else "active"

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
            out_links.append(
                {"source_page_id": page_id, "target_page_id": cid, "relation": "relates_to", "weight": 2.0}
            )
        for pid in related_patterns:
            link_strings.append(f"[[{pid}|{title_lookup[pid]}]]")
            out_links.append(
                {"source_page_id": page_id, "target_page_id": pid, "relation": "has_pattern", "weight": 2.5}
            )
        for did in related_decisions:
            link_strings.append(f"[[{did}|{title_lookup[did]}]]")
            out_links.append(
                {"source_page_id": page_id, "target_page_id": did, "relation": "governed_by", "weight": 2.5}
            )

        key_headings: List[str] = []
        tradeoffs: List[str] = []
        for s in matched_sources[:6]:
            for h in extract_key_headings(s["body_markdown"], limit=4, source_kind=s["source_kind"]):
                if h not in key_headings:
                    key_headings.append(h)
            for t in extract_tradeoff_sentences(s["body_markdown"], limit=2, source_kind=s["source_kind"]):
                if t not in tradeoffs:
                    tradeoffs.append(t)

        timeline = sorted(
            matched_sources,
            key=lambda s: (s.get("published_at") or s.get("updated_at") or "0000-00-00", s["source_id"]),
        )[-8:]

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

        lines = [
            f"# {spec.title}",
            "",
            f"> **领域**：`{DOMAIN_LABELS.get(spec.domain, spec.domain)}` ｜ **状态**：`{status}` ｜ **信任等级**：`{confidence}` ｜ **支撑来源**：{len(matched_sources)} 份 ｜ **最近活跃**：`{latest_date}`",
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
                lines.extend(["### 关联工程模式与反模式", ""])
                for pid in related_patterns:
                    lines.append(f"- [[{pid}|{title_lookup[pid]}]]")
                lines.append("")
            if related_decisions:
                lines.extend(["### 关联架构决策（ADR）", ""])
                for did in related_decisions:
                    lines.append(f"- [[{did}|{title_lookup[did]}]]")
                lines.append("")
            if related_concept_ids:
                lines.extend(["### 相邻概念节点", ""])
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

        auto_body = self.sanitizer.sanitize_text("\n".join(lines)).text
        meta = {
            "okf_version": "0.2",
            "type": "Concept",
            "id": page_id,
            "slug": spec.slug,
            "title": spec.title,
            "description": spec.description,
            "domain": spec.domain,
            "tags": list(spec.tags),
            "status": status,
            "confidence": confidence,
            "sources_count": len(matched_sources),
            "source_latest_at": latest_date,
            "updated_at": today,
            "last_verified": today,
            "provenance": provenance,
            "links": link_strings,
        }
        full_md, managed_by = compose_partitioned_document(
            meta, auto_body, existing_markdown=existing_markdown
        )

        page_record = {
            "page_id": page_id,
            "page_type": "concept",
            "slug": spec.slug,
            "title": spec.title,
            "description": spec.description,
            "domain": spec.domain,
            "tags": list(spec.tags),
            "status": status,
            "confidence": confidence,
            "managed_by": managed_by,
            "locked": False,
            "file_path": f"concepts/{spec.slug}.md",
            "body_markdown": full_md,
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
        existing_markdown: Optional[str] = None,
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
                out_links.append(
                    {"source_page_id": page_id, "target_page_id": cid, "relation": "applies_to", "weight": 2.5}
                )

        exp_evidence: List[Tuple[str, str, str]] = []
        for s in matched_sources:
            meta_s = s.get("metadata") or {}
            if s["source_kind"] == "experience_entry":
                miss = str(meta_s.get("miss_pattern") or "").strip()
                must = str(meta_s.get("must_check") or "").strip()
                if miss or must:
                    exp_evidence.append((s["title"], miss, must))

        llm_pattern_note = ""
        if use_llm:
            ev_digest = "\n".join(
                f"- {s['title']}: {s['summary']}" for s in matched_sources[:6]
            )
            llm_pattern_note = (
                self.llm_client.complete(
                    system_prompt=(
                        "你是个人工程模式知识库编审。基于给定真实踩坑与实践来源，提炼 150 字以内"
                        "的落地边界提醒与常见误用警示，不编造数据。"
                    ),
                    user_prompt=f"模式：{spec.title}\n场景：{spec.scenario}\n根因：{spec.root_cause}\n佐证：\n{ev_digest}",
                    max_tokens=360,
                )
                or ""
            )

        kind_label = "反模式防线 (Anti-Pattern)" if spec.pattern_kind == "anti-pattern" else "工程模式 (Pattern)"
        lines = [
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

        if llm_pattern_note:
            lines.extend(["", "### 落地边界与误用提醒（LLM 增强）", "", llm_pattern_note.strip()])

        lines.extend(["", "## 权衡取舍", ""])
        for tr in spec.tradeoffs:
            lines.append(f"- {tr}")

        lines.extend(["", "## PR 前自查清单", ""])
        for chk in spec.checklist_items:
            lines.append(f"- [ ] {chk}")

        if exp_evidence:
            lines.extend(["", "## 一线脱敏经验佐证", ""])
            for etitle, miss, must in exp_evidence[:5]:
                lines.extend([f"### {etitle}", ""])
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

        auto_body = self.sanitizer.sanitize_text("\n".join(lines)).text
        meta = {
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
            "provenance": provenance,
            "links": link_strings,
        }
        full_md, managed_by = compose_partitioned_document(
            meta, auto_body, existing_markdown=existing_markdown
        )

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
            "managed_by": managed_by,
            "locked": False,
            "file_path": f"patterns/{spec.slug}.md",
            "body_markdown": full_md,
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
        existing_markdown: Optional[str] = None,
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
                out_links.append(
                    {"source_page_id": page_id, "target_page_id": cid, "relation": "decides_for", "weight": 2.5}
                )
        for pslug in spec.related_patterns:
            pid = f"pattern/{pslug}"
            if pid in active_ids:
                link_strings.append(f"[[{pid}|{title_lookup[pid]}]]")
                out_links.append(
                    {"source_page_id": page_id, "target_page_id": pid, "relation": "enforces", "weight": 2.0}
                )

        llm_adr_note = ""
        if use_llm:
            ev_digest = "\n".join(
                f"- [{s['published_at']}] {s['title']}: {s['summary']}" for s in matched_sources[:6]
            )
            llm_adr_note = (
                self.llm_client.complete(
                    system_prompt=(
                        "你是个人架构决策记录（ADR）复盘顾问。请结合最新工程来源，给出 150 字以内的"
                        "假设失效信号与演进观察建议，保持克制与事实导向，不编造数据。"
                    ),
                    user_prompt=f"ADR：{spec.title}\n决策：{spec.decision}\n近期证据：\n{ev_digest}",
                    max_tokens=360,
                )
                or ""
            )

        lines = [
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

        if llm_adr_note:
            lines.extend(["", "### 演进观察与假设复核（LLM 增强）", "", llm_adr_note.strip()])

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

        auto_body = self.sanitizer.sanitize_text("\n".join(lines)).text
        meta = {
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
            "provenance": provenance,
            "links": link_strings,
        }
        full_md, managed_by = compose_partitioned_document(
            meta, auto_body, existing_markdown=existing_markdown
        )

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
            "managed_by": managed_by,
            "locked": False,
            "file_path": f"decisions/{spec.slug}.md",
            "body_markdown": full_md,
            "provenance": provenance,
            "links": link_strings,
            "sources_count": len(matched_sources),
            "updated_at": latest_date,
            "last_verified": today,
        }
        return page_record, out_links

    def build_graph_json(self) -> Dict[str, Any]:
        return _build_graph_json(self.store)

    def write_index_md(self, lint_report: Dict[str, Any], today: str) -> Path:
        return _write_index_md(self.config, self.store, lint_report, today)

    def append_log_md(self, today: str, mode: str, counts: Dict[str, Any]) -> Path:
        return _append_log_md(self.config, today, mode, counts)
