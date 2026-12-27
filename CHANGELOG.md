# Changelog

All notable changes to `personal-llm-wiki` are documented in this file.

## [0.1.0] - 2026-12-27

### Added
- **OKF 0.2 / LLM Wiki Compiler**: Zero-dependency Python compiler turning blogs, engineering notes, Git themes, and inbox Markdown into dual-linked (`[[wikilink]]`) concept, pattern, and ADR decision cards with provenance and human-notes preservation.
- **Hybrid FTS5 + HippoRAG PPR + RRF Retrieval**: Bilingual CJK/English SQLite FTS5 BM25 fused with Personalized PageRank multi-hop graph traversal via Reciprocal Rank Fusion (`k=60`), with zero external vector database dependencies.
- **Grounded Graph-RAG Q&A & AI Export**: Offline/optional-LLM `POST /api/ask` + `wiki_cli.py ask`, standard `GET /api/llms.txt` + `wiki_cli.py llms-txt`, and token-budgeted `GET /api/export/context-pack`.
- **One-Command Blog Sync (`wiki_cli.py sync-blog`)**: Public-only incremental ingestion from Aster `public-content.json` with 7-layer sanitization, content-hash idempotency, optional `--save-local-config`, and `--distill`.
- **Generators & Health Gate**: Weekly review + reflection, blog gap topic pool + 3 outlines, domain Pre-PR pitfalls checklist, and `lint` health scoring (`0` leaks / `0` broken links / `0` missing files).
- **Warm Editorial Web Workbench**: Single-row desktop header, `⌘K / Ctrl+K` command palette, collision-free draggable cluster graph, online Lint action, light/dark themes, and 0px-overflow mobile reader.
- **Cross-Platform CI**: GitHub Actions verifying unit/API tests and zero-leak vault integrity across Python 3.10–3.12 on Ubuntu and macOS.
