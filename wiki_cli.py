#!/usr/bin/env python3
"""Unified CLI for Personal OKF / LLM Wiki Knowledge Distillation & Review Engine.

Subcommands:
  ingest      Read-only incremental ingestion with mandatory privacy sanitization
  compile     Compile sanitized sources into OKF 0.2 Markdown Wiki + Graph JSON
  search      Millisecond SQLite FTS5 bilingual search over Wiki pages & sources
  review      Generate structured Weekly Review + ~300-char personal reflection
  blog-ideas  Cross-compare recent engineering themes vs Aster posts -> topic pool + 3 outlines
  pitfalls    Distill anti-patterns & experiences into a checkable Pre-PR checklist
  lint        Run Wiki health checks (orphans, broken links, disk sync, staleness, leak audit)
  stats       Display knowledge topology & sanitization metrics
  sync-blog   One-command incremental sync from Aster public-content.json (with optional --distill)
  ask         Grounded Graph-RAG Q&A over Hybrid FTS5 + HippoRAG PPR retrieval
  llms-txt    Export standard llms.txt directory index for AI coding agents
  distill     Run full pipeline: ingest -> compile -> review -> blog-ideas -> pitfalls -> lint
  serve       Launch zero-dependency interactive Web Workbench (default port 8790)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from wiki_engine.compiler import WikiCompiler
from wiki_engine.config import load_config
from wiki_engine.generators import (
    generate_blog_ideas,
    generate_pitfalls_checklist,
    generate_weekly_review,
)
from wiki_engine.ingestors import run_all_ingestors
from wiki_engine.ingestors.aster_ingestor import AsterIngestor
from wiki_engine.linter import lint_wiki
from wiki_engine.rag_export import ask_wiki, build_llms_txt
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.server import run_server
from wiki_engine.store import WikiStore, utc_now_iso


def _make_runtime(config_path: Optional[str]) -> tuple:
    config = load_config(config_path=config_path)
    store = WikiStore(config.db_path)
    sanitizer = Sanitizer.from_config(config.sanitizer_cfg)
    return config, store, sanitizer


def _print_result(data: Dict[str, Any], as_json: bool, formatter) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        formatter(data)


def cmd_ingest(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    res = run_all_ingestors(config, store, sanitizer)

    def _fmt(d: Dict[str, Any]) -> None:
        print(f"=== Ingest Run #{d['run_id']} ===")
        print(
            f"Inserted: {d['inserted']} | Updated: {d['updated']} | Skipped (unchanged): {d['skipped']}"
        )
        print(f"Sanitized Redactions: {d['total_redactions']} {d['redactions_map']}")
        for ing in d["ingestors"]:
            print(
                f"  - [{ing['ingestor']}] +{ing['inserted']} ~{ing['updated']} ={ing['skipped']} "
                f"(redactions={ing['total_redactions']}, blocked={ing['blocked_files']})"
            )
            for w in ing.get("warnings", []):
                print(f"      ! {w}")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    compiler = WikiCompiler(config, store, sanitizer)
    res = compiler.compile(mode=args.mode)

    def _fmt(d: Dict[str, Any]) -> None:
        fb = f", fallback={d['fallback_reason']}" if d.get("fallback_reason") else ""
        print(f"=== Compile Run #{d['run_id']} (requested={d['requested_mode']}, effective={d['effective_mode']}{fb}) ===")
        print(
            f"Concepts: {d['concepts']} (dynamic={d.get('dynamic_concepts', 0)}) | "
            f"Patterns: {d['patterns']} | Decisions: {d['decisions']} | Links: {d['links']}"
        )
        print(f"Graph JSON : {d['graph_path']}")
        print(f"Index MD   : {d['index_path']}")
        print(f"Health Score: {d['health_score']}/100")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    config, store, _ = _make_runtime(args.config)
    query = " ".join(args.query).strip()
    res = store.search(query=query, page_type=args.type, limit=args.limit)

    def _fmt(d: Dict[str, Any]) -> None:
        print(f"=== FTS5 Search: {d['query']} (mode={d.get('match_mode', 'fts_and')}) ===")
        print(f"Wiki Pages ({len(d['wiki_hits'])}):")
        for h in d["wiki_hits"]:
            print(f"  [{h['page_type']:8s}] {h['page_id']} — {h['title']}")
            if h.get("snippet"):
                print(f"             {h['snippet'][:140]}")
        if d["source_hits"]:
            print(f"\nRaw Sanitized Sources ({len(d['source_hits'])}):")
            for s in d["source_hits"][:5]:
                print(f"  [{s['source_kind']:14s}] {s['source_id']} — {s['title']} ({s['published_at']})")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    res = generate_weekly_review(
        config, store, days=args.days, mode=args.mode, sanitizer=sanitizer
    )
    compiler = WikiCompiler(config, store, sanitizer)
    compiler.write_index_md(lint_wiki(config, store, sanitizer), res["period"].split("~")[-1].strip())

    def _fmt(d: Dict[str, Any]) -> None:
        print(f"=== Weekly Review ({d['period']}) ===")
        print(f"Saved to: {d['file_path']}")
        print(f"Reflection (~{d['reflection_chars']} chars):\n  {d['reflection']}")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_blog_ideas(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    res = generate_blog_ideas(
        config, store, mode=args.mode, top_outlines=args.top, sanitizer=sanitizer
    )
    compiler = WikiCompiler(config, store, sanitizer)
    lint_rep = lint_wiki(config, store, sanitizer)
    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])

    def _fmt(d: Dict[str, Any]) -> None:
        print("=== Blog Ideas & Practical-Tech-Writing Outlines ===")
        print(f"Aster posts analyzed: {d['aster_posts_analyzed']} | Ranked gaps: {d['candidates_count']}")
        print(f"Topic Pool: {d['pool_file']}")
        for o in d["outlines"]:
            print(f"  #{o['rank']} [{o['gap_type']} | score={o['score']}] {o['title']}")
            print(f"      -> {o['file_path']}")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_pitfalls(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    try:
        res = generate_pitfalls_checklist(
            config, store, domain=args.domain, sanitizer=sanitizer
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    compiler = WikiCompiler(config, store, sanitizer)
    lint_rep = lint_wiki(config, store, sanitizer)
    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])

    def _fmt(d: Dict[str, Any]) -> None:
        print(f"=== Pre-PR Pitfalls Checklist (domain={d['domain']}) ===")
        print(f"Items: {d['total_items']} | Domains: {', '.join(d['domains_covered'])}")
        print(f"Saved to: {d['file_path']}")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    res = lint_wiki(config, store, sanitizer)

    def _fmt(d: Dict[str, Any]) -> None:
        s = d["summary"]
        print("=== Wiki Health Lint Report ===")
        print(f"Health Score         : {d['health_score']}/100")
        print(f"Pages Checked        : {d['pages_checked']} | Vault Files Audited: {d['files_audited']}")
        print(f"Broken Wikilinks     : {s['broken_links']}")
        print(f"Missing Disk Files   : {s.get('missing_files_on_disk', 0)}")
        print(f"Unindexed Vault Files: {s.get('unindexed_vault_files', 0)}")
        print(f"Orphan Nodes         : {s['orphan_pages']}")
        print(f"Missing Provenance   : {s['missing_provenance']}")
        print(f"Stale Topics (>{d['stale_threshold_days']}d)  : {s['stale_pages']}")
        print(f"Sanitization Leaks   : {s['sanitization_leaks']}")
        if d["issues"]:
            print("\nFindings:")
            for iss in d["issues"]:
                loc = iss.get("page_id") or iss.get("file") or ""
                prefix = f"{loc} — " if loc else ""
                print(f"  [{iss['severity'].upper():8s}] ({iss['code']}) {prefix}{iss['message']}")

    _print_result(res, args.json, _fmt)
    bad = (
        res["summary"]["sanitization_leaks"] > 0
        or res["summary"]["broken_links"] > 0
        or res["summary"].get("missing_files_on_disk", 0) > 0
    )
    return 1 if bad else 0


def cmd_stats(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    stats = store.get_stats()
    lint_rep = lint_wiki(config, store, sanitizer)
    stats["health_score"] = lint_rep["health_score"]
    stats["lint_summary"] = lint_rep["summary"]

    def _fmt(d: Dict[str, Any]) -> None:
        print("=== Personal OKF / LLM Wiki Stats ===")
        print(f"Sources Total       : {d['sources_total']} {d['sources_by_ingestor']}")
        print(f"Sanitized Redactions: {d['total_sanitized_redactions']} {d['redactions_by_category']}")
        print(f"Wiki Pages Total    : {d['pages_total']} {d['pages_by_type']}")
        print(f"Domains             : {d['pages_by_domain']}")
        print(f"Bidirectional Links : {d['links_total']}")
        print(f"Health Score        : {d['health_score']}/100")

    _print_result(stats, args.json, _fmt)
    return 0


def cmd_distill(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    ing = run_all_ingestors(config, store, sanitizer)
    compiler = WikiCompiler(config, store, sanitizer)
    comp = compiler.compile(mode=args.mode)
    rev = generate_weekly_review(config, store, days=args.days, mode=args.mode, sanitizer=sanitizer)
    ideas = generate_blog_ideas(config, store, mode=args.mode, sanitizer=sanitizer)
    pit = generate_pitfalls_checklist(config, store, sanitizer=sanitizer)
    lint_rep = lint_wiki(config, store, sanitizer)
    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
    # Re-lint after INDEX.md update so reported lint includes final INDEX.md
    lint_rep = lint_wiki(config, store, sanitizer)

    payload = {
        "ingest": ing,
        "compile": comp,
        "review": rev,
        "blog_ideas": ideas,
        "pitfalls": pit,
        "lint": lint_rep,
    }

    def _fmt(d: Dict[str, Any]) -> None:
        print("=== Full Distillation Complete ===")
        print(
            f"Ingest : +{d['ingest']['inserted']} ~{d['ingest']['updated']} ={d['ingest']['skipped']} "
            f"(redactions={d['ingest']['total_redactions']})"
        )
        print(
            f"Compile: {d['compile']['concepts']} concepts (dynamic={d['compile'].get('dynamic_concepts', 0)}), "
            f"{d['compile']['patterns']} patterns, {d['compile']['decisions']} decisions, "
            f"{d['compile']['links']} links"
        )
        print(f"Review : {d['review']['file_path']} (~{d['review']['reflection_chars']} chars)")
        print(f"Blogs  : {d['blog_ideas']['pool_file']} + {len(d['blog_ideas']['outlines'])} outlines")
        print(f"Pitfall: {d['pitfalls']['file_path']} ({d['pitfalls']['total_items']} items)")
        print(
            f"Lint   : {d['lint']['health_score']}/100 "
            f"(broken={d['lint']['summary']['broken_links']}, "
            f"missing_disk={d['lint']['summary'].get('missing_files_on_disk', 0)}, "
            f"leaks={d['lint']['summary']['sanitization_leaks']})"
        )

    _print_result(payload, args.json, _fmt)
    return 0


def cmd_sync_blog(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    raw_source = args.source
    if not raw_source:
        raw_source = str(config.sources.get("aster_public_content", {}).get("path") or "").strip()
    if not raw_source:
        print("Error: Provide a path to public-content.json or configure sources.aster_public_content.path.", file=sys.stderr)
        return 2

    source_path = Path(os.path.expanduser(os.path.expandvars(raw_source)))
    if not source_path.is_absolute():
        source_path = (Path.cwd() / source_path).resolve()
    if not source_path.exists() or not source_path.is_file():
        print(f"Error: Blog content JSON not found: {source_path}", file=sys.stderr)
        return 2

    started_at = utc_now_iso()
    stats = AsterIngestor(store, sanitizer).ingest(
        source_path, include_drafts=bool(args.include_drafts)
    )
    st_dict = stats.to_dict()
    run_id = store.record_run(
        action="sync-blog",
        mode=args.mode,
        ingested_count=st_dict["inserted"],
        skipped_count=st_dict["skipped"],
        updated_count=st_dict["updated"],
        total_redactions=st_dict["total_redactions"],
        redactions_map=st_dict["redactions_map"],
        details={"source_file": source_path.name, "include_drafts": bool(args.include_drafts)},
        started_at=started_at,
    )
    store.add_audit_log(
        event_type="sync-blog",
        summary=(
            f"Blog sync run #{run_id} ({source_path.name}): +{st_dict['inserted']} new, "
            f"~{st_dict['updated']} updated, ={st_dict['skipped']} skipped, "
            f"{st_dict['total_redactions']} sanitized redactions."
        ),
        payload={"run_id": run_id, "redactions": st_dict["redactions_map"]},
    )

    saved_config_path: Optional[str] = None
    if args.save_local_config:
        local_cfg_path = config.root_dir / "config.local.json"
        existing: Dict[str, Any] = {}
        if local_cfg_path.exists():
            try:
                loaded = json.loads(local_cfg_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing = loaded
            except (OSError, json.JSONDecodeError):
                existing = {}
        sources_block = existing.setdefault("sources", {})
        if not isinstance(sources_block, dict):
            sources_block = {}
            existing["sources"] = sources_block
        sources_block["aster_public_content"] = {
            "enabled": True,
            "path": str(source_path),
        }
        local_cfg_path.write_text(
            json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        saved_config_path = str(local_cfg_path)

    payload: Dict[str, Any] = {
        "run_id": run_id,
        "source_file": source_path.name,
        "sync": st_dict,
        "saved_local_config": saved_config_path,
    }

    if args.distill:
        compiler = WikiCompiler(config, store, sanitizer)
        comp = compiler.compile(mode=args.mode)
        rev = generate_weekly_review(config, store, days=args.days, mode=args.mode, sanitizer=sanitizer)
        ideas = generate_blog_ideas(config, store, mode=args.mode, sanitizer=sanitizer)
        pit = generate_pitfalls_checklist(config, store, sanitizer=sanitizer)
        lint_rep = lint_wiki(config, store, sanitizer)
        compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
        lint_rep = lint_wiki(config, store, sanitizer)
        payload["distill"] = {
            "compile": comp,
            "review": rev,
            "blog_ideas": ideas,
            "pitfalls": pit,
            "lint": lint_rep,
        }

    def _fmt(d: Dict[str, Any]) -> None:
        s = d["sync"]
        print(f"=== Sync Blog Run #{d['run_id']} ({d['source_file']}) ===")
        print(
            f"Inserted: {s['inserted']} | Updated: {s['updated']} | "
            f"Skipped (unchanged): {s['skipped']} | Redactions: {s['total_redactions']}"
        )
        if d.get("saved_local_config"):
            print(f"Saved local config: {d['saved_local_config']}")
        if "distill" in d:
            dist = d["distill"]
            print(
                f"Compiled: {dist['compile']['concepts']} concepts, "
                f"{dist['compile']['patterns']} patterns, {dist['compile']['decisions']} decisions, "
                f"{dist['compile']['links']} links"
            )
            print(
                f"Lint    : {dist['lint']['health_score']}/100 "
                f"(broken={dist['lint']['summary']['broken_links']}, "
                f"leaks={dist['lint']['summary']['sanitization_leaks']})"
            )

    _print_result(payload, args.json, _fmt)
    if "distill" in payload and payload["distill"]["lint"]["summary"]["sanitization_leaks"] > 0:
        return 1
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    question = " ".join(args.question).strip()
    try:
        res = ask_wiki(config, store, question, sanitizer=sanitizer, mode=args.mode)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    def _fmt(d: Dict[str, Any]) -> None:
        rs = d.get("retrieval_stats") or {}
        print(
            f"=== Graph-RAG Ask (mode={d.get('mode')}, search={rs.get('match_mode')}, "
            f"fts={rs.get('fts_wiki_hits', 0)}, ppr={rs.get('ppr_multihop_hits', 0)}, "
            f"{rs.get('latency_ms', 0)}ms) ==="
        )
        print(d.get("answer_markdown", ""))
        cites = d.get("citations_wiki") or []
        if cites:
            print("\nWiki Citations:")
            for c in cites:
                print(f"  - [{c.get('page_type', 'page')}] {c.get('page_id')} — {c.get('title')}")

    _print_result(res, args.json, _fmt)
    return 0


def cmd_llms_txt(args: argparse.Namespace) -> int:
    config, store, _ = _make_runtime(args.config)
    text = build_llms_txt(config, store)
    if args.out:
        out_path = Path(os.path.expanduser(args.out)).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        if args.json:
            print(json.dumps({"out": str(out_path), "char_count": len(text)}, ensure_ascii=False, indent=2))
        else:
            print(f"Wrote llms.txt ({len(text)} chars) -> {out_path}")
        return 0
    if args.json:
        print(json.dumps({"content": text, "char_count": len(text)}, ensure_ascii=False, indent=2))
    else:
        print(text, end="" if text.endswith("\n") else "\n")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    config, store, sanitizer = _make_runtime(args.config)
    run_server(config=config, store=store, sanitizer=sanitizer, host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wiki_cli.py",
        description="Personal OKF / LLM Wiki Knowledge Distillation & Review Engine",
    )
    parser.add_argument("--config", default=None, help="Path to custom JSON config file")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    sub = parser.add_subparsers(dest="command", required=True)

    p_ing = sub.add_parser("ingest", help="Run read-only incremental ingestion with sanitization")
    p_ing.set_defaults(func=cmd_ingest)

    p_comp = sub.add_parser("compile", help="Compile sources into OKF 0.2 Wiki Markdown + graph.json")
    p_comp.add_argument("--mode", choices=["local", "llm"], default="local")
    p_comp.set_defaults(func=cmd_compile)

    p_search = sub.add_parser("search", help="SQLite FTS5 full-text search across Wiki & sources")
    p_search.add_argument("query", nargs="+", help="Search keywords (Chinese or English)")
    p_search.add_argument("--type", default=None, help="Filter by page type (concept/pattern/decision/review/draft/checklist)")
    p_search.add_argument("--limit", type=int, default=15)
    p_search.set_defaults(func=cmd_search)

    p_rev = sub.add_parser("review", help="Generate Weekly Review + ~300-char reflection")
    p_rev.add_argument("--days", type=int, default=7)
    p_rev.add_argument("--mode", choices=["local", "llm"], default="local")
    p_rev.set_defaults(func=cmd_review)

    p_blog = sub.add_parser("blog-ideas", help="Generate blog gap topic pool + 3 practical-tech-writing outlines")
    p_blog.add_argument("--mode", choices=["local", "llm"], default="local")
    p_blog.add_argument("--top", type=int, default=3)
    p_blog.set_defaults(func=cmd_blog_ideas)

    p_pit = sub.add_parser("pitfalls", help="Generate domain anti-pattern / Pre-PR pitfalls checklist")
    p_pit.add_argument("--domain", default=None, help="Filter by domain (e.g. ai-agent, backend-distributed, frontend-ui, testing-qa, security-auth)")
    p_pit.set_defaults(func=cmd_pitfalls)

    p_lint = sub.add_parser("lint", help="Run Wiki health checks (orphans, broken links, disk sync, staleness, leak audit)")
    p_lint.set_defaults(func=cmd_lint)

    p_stats = sub.add_parser("stats", help="Display Wiki knowledge topology & sanitization metrics")
    p_stats.set_defaults(func=cmd_stats)

    p_sync = sub.add_parser("sync-blog", help="Incrementally sync Aster public-content.json into local Wiki")
    p_sync.add_argument("source", nargs="?", default=None, help="Path to public-content.json (defaults to config path)")
    p_sync.add_argument("--distill", action="store_true", help="Also compile Wiki, generate review/ideas/pitfalls & lint")
    p_sync.add_argument("--days", type=int, default=7, help="Days window for weekly review when --distill is set")
    p_sync.add_argument("--mode", choices=["local", "llm"], default="local")
    p_sync.add_argument("--include-drafts", action="store_true", help="Include unpublished/non-public entries")
    p_sync.add_argument("--save-local-config", action="store_true", help="Persist source path into gitignored config.local.json")
    p_sync.set_defaults(func=cmd_sync_blog)

    p_ask = sub.add_parser("ask", help="Grounded Graph-RAG Q&A via Hybrid FTS5 + HippoRAG PPR")
    p_ask.add_argument("question", nargs="+", help="Question to answer using compiled Wiki pages")
    p_ask.add_argument("--mode", choices=["local", "llm"], default="local")
    p_ask.set_defaults(func=cmd_ask)

    p_llms = sub.add_parser("llms-txt", help="Export standard llms.txt directory index for AI agents")
    p_llms.add_argument("--out", default=None, help="Optional file path to write llms.txt")
    p_llms.set_defaults(func=cmd_llms_txt)

    p_distill = sub.add_parser("distill", help="Run complete end-to-end distillation pipeline")
    p_distill.add_argument("--days", type=int, default=7)
    p_distill.add_argument("--mode", choices=["local", "llm"], default="local")
    p_distill.set_defaults(func=cmd_distill)

    p_srv = sub.add_parser("serve", help="Launch zero-dependency interactive Web Workbench")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8790)
    p_srv.set_defaults(func=cmd_serve)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
