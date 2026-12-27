"""Tests for SQLite + FTS5 bilingual/symbol search, rowid deletion, OR fallback, and LLM cache."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from wiki_engine.store import WikiStore, build_fts_query, build_search_tokens


class TestStoreAndFTS(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = WikiStore(Path(self.tmp.name) / "test.db")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_bilingual_and_technical_symbol_tokenization(self) -> None:
        tokens = build_search_tokens("前后台分离与 Pipecat json_schema z-index anti-bypass write-once")
        self.assertIn("前后", tokens)
        self.assertIn("pipecat", tokens)
        self.assertIn("json", tokens)
        self.assertIn("schema", tokens)
        self.assertIn("z", tokens)
        self.assertIn("index", tokens)

        q_sym = build_fts_query("json_schema")
        self.assertIn('"json"*', q_sym)
        self.assertIn('"schema"*', q_sym)
        q_z = build_fts_query("z-index")
        self.assertIn('"z"', q_z)
        self.assertIn('"index"*', q_z)

    def test_fts5_search_chinese_english_tech_symbols_or_fallback_and_backlinks(self) -> None:
        pages = [
            {
                "page_id": "concept/llm-structured-output-grounding",
                "page_type": "concept",
                "slug": "llm-structured-output-grounding",
                "title": "LLM 结构化输出容错与确定性 Grounding",
                "description": "strict json_schema 降级回退与自愈重试",
                "domain": "ai-agent",
                "tags": ["json_schema", "Grounding"],
                "file_path": "concepts/llm-structured-output-grounding.md",
                "body_markdown": "# LLM\n处理 strict json_schema 返回 200 invalid_json 降级。",
                "provenance": [{"source_id": "s1", "title": "S1", "date": "2026-12-20", "kind": "inbox_note"}],
                "links": ["[[pattern/fg-bg]]"],
                "sources_count": 1,
                "updated_at": "2026-12-20",
                "last_verified": "2026-12-27",
            },
            {
                "page_id": "pattern/fg-bg",
                "page_type": "pattern",
                "slug": "fg-bg",
                "title": "前后台分离与 Write-Once 工具重试",
                "description": "解耦前台低延迟响应与后台记忆汇总，保障 write-once 幂等与 anti-bypass 测试",
                "domain": "ai-agent",
                "tags": ["前后台分离", "write-once", "anti-bypass"],
                "file_path": "patterns/fg-bg.md",
                "body_markdown": "# 前后台分离\n覆盖 write-once 幂等、anti-bypass 与浮层 z-index 校验。",
                "provenance": [{"source_id": "s2", "title": "S2", "date": "2026-12-21", "kind": "aster_post"}],
                "links": ["[[concept/llm-structured-output-grounding]]"],
                "sources_count": 1,
                "updated_at": "2026-12-21",
                "last_verified": "2026-12-27",
            },
        ]
        links = [
            {"source_page_id": "concept/llm-structured-output-grounding", "target_page_id": "pattern/fg-bg", "relation": "has_pattern", "weight": 2.5},
            {"source_page_id": "pattern/fg-bg", "target_page_id": "concept/llm-structured-output-grounding", "relation": "applies_to", "weight": 2.5},
        ]
        self.store.replace_wiki_pages_by_types(("concept", "pattern"), pages, links)

        # Technical symbol queries MUST hit via FTS5 (not LIKE fallback)
        for term, expected_id in (
            ("json_schema", "concept/llm-structured-output-grounding"),
            ("z-index", "pattern/fg-bg"),
            ("anti-bypass", "pattern/fg-bg"),
            ("write-once", "pattern/fg-bg"),
            ("前后台分离", "pattern/fg-bg"),
        ):
            res = self.store.search(term)
            self.assertEqual(res["match_mode"], "fts_and", f"Expected FTS AND hit for {term}")
            ids = [h["page_id"] for h in res["wiki_hits"]]
            self.assertIn(expected_id, ids, f"Missing expected hit {expected_id} for {term}")

        # Multi-term strict AND 0-hit gracefully degrades to FTS5 OR ranking
        res_or = self.store.search("json_schema NonExistentTokenXYZ")
        self.assertEqual(res_or["match_mode"], "fts_or_fallback")
        self.assertIn("concept/llm-structured-output-grounding", [h["page_id"] for h in res_or["wiki_hits"]])

        # Backlinks check
        fetched = self.store.get_wiki_page("concept/llm-structured-output-grounding")
        self.assertEqual(len(fetched["backlinks"]), 1)
        self.assertEqual(fetched["backlinks"][0]["source_page_id"], "pattern/fg-bg")

    def test_hybrid_ppr_multihop_surfaces_linked_neighbor(self) -> None:
        pages = [
            {
                "page_id": "concept/anchor",
                "page_type": "concept",
                "slug": "anchor",
                "title": "AlphaAnchor Core",
                "description": "Contains unique keyword QuasarToken",
                "domain": "ai-agent",
                "tags": ["quasar"],
                "file_path": "concepts/anchor.md",
                "body_markdown": "# AlphaAnchor\nQuasarToken primary architecture.",
                "provenance": [{"source_id": "s1", "title": "S1", "date": "2026-12-20", "kind": "inbox_note"}],
                "links": ["[[pattern/connected-guardrail]]"],
                "sources_count": 2,
                "updated_at": "2026-12-20",
                "last_verified": "2026-12-27",
            },
            {
                "page_id": "pattern/connected-guardrail",
                "page_type": "pattern",
                "slug": "connected-guardrail",
                "title": "Connected Guardrail Defense",
                "description": "Linked neighbor without the lexical keyword",
                "domain": "ai-agent",
                "tags": ["guardrail"],
                "file_path": "patterns/connected-guardrail.md",
                "body_markdown": "# Connected Guardrail\nPurely structural neighbor for multi-hop recall.",
                "provenance": [{"source_id": "s2", "title": "S2", "date": "2026-12-21", "kind": "inbox_note"}],
                "links": ["[[concept/anchor]]"],
                "sources_count": 2,
                "updated_at": "2026-12-21",
                "last_verified": "2026-12-27",
            },
        ]
        links = [
            {"source_page_id": "concept/anchor", "target_page_id": "pattern/connected-guardrail", "relation": "has_pattern", "weight": 2.5},
        ]
        self.store.replace_wiki_pages_by_types(("concept", "pattern"), pages, links)

        res = self.store.search("QuasarToken")
        self.assertEqual([h["page_id"] for h in res["wiki_hits"]], ["concept/anchor"])
        self.assertIn("hybrid_score", res["wiki_hits"][0])
        self.assertIn("quasartoken", res["match_terms"])
        ppr_ids = [g["page_id"] for g in res["graph_related"]]
        self.assertIn("pattern/connected-guardrail", ppr_ids)
        self.assertIn("AlphaAnchor Core", res["graph_related"][0]["via_titles"])

    def test_batch_source_upsert_rowid_fts_cleanup_and_llm_cache(self) -> None:
        batch = [
            {
                "source_id": f"src:{i}",
                "ingestor": "inbox",
                "source_kind": "inbox_note",
                "title": f"Note {i} json_schema",
                "source_ref": f"inbox/{i}.md",
                "published_at": "2026-12-27",
                "updated_at": "2026-12-27",
                "domain": "ai-agent",
                "tags": ["json_schema"],
                "summary": "summary",
                "body_markdown": f"Body {i} about json_schema",
                "metadata": {},
                "content_hash": f"hash-{i}",
                "sanitized_redactions": 0,
                "redactions_map": {},
            }
            for i in range(5)
        ]
        st1 = self.store.upsert_sources_batch(batch)
        self.assertEqual(st1, ["inserted"] * 5)
        st2 = self.store.upsert_sources_batch(batch)
        self.assertEqual(st2, ["skipped"] * 5)

        # Updating a source replaces FTS cleanly via rowid map without duplicates
        batch[0]["content_hash"] = "hash-0-v2"
        batch[0]["title"] = "Updated Note 0 z-index"
        self.assertEqual(self.store.upsert_source(batch[0]), "updated")
        with self.store._session() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM sources_fts").fetchone()[0]
        self.assertEqual(cnt, 5)

        # LLM cache persistence
        self.assertIsNone(self.store.get_llm_cache("k1"))
        self.store.set_llm_cache("k1", "gpt-test", "phash", "cached synthesis")
        self.assertEqual(self.store.get_llm_cache("k1"), "cached synthesis")


if __name__ == "__main__":
    unittest.main()
