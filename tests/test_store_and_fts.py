"""Tests for SQLite + FTS5 bilingual search, provenance, and backlinks."""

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

    def test_bilingual_tokenization(self) -> None:
        tokens = build_search_tokens("前后台分离与 Pipecat 实时语音")
        self.assertIn("前后台"[:2], tokens)
        self.assertIn("后台", tokens)
        self.assertIn("pipecat", tokens)
        q = build_fts_query("前后台分离 Pipecat")
        self.assertIn('"pipecat"*', q)
        self.assertIn('"前后"', q)

    def test_fts5_search_chinese_english_and_backlinks(self) -> None:
        pages = [
            {
                "page_id": "concept/voice-agent",
                "page_type": "concept",
                "slug": "voice-agent",
                "title": "Voice Agent 与实时语音架构",
                "description": "涵盖 Pipecat 与前后台分离架构",
                "domain": "ai-agent",
                "tags": ["Voice Agent", "Pipecat"],
                "file_path": "concepts/voice-agent.md",
                "body_markdown": "# Voice Agent\n使用 Pipecat 构建低延迟实时语音链路。",
                "provenance": [{"source_id": "aster:v1", "title": "Voice 1", "date": "2026-11-14", "kind": "aster_post"}],
                "links": ["[[pattern/fg-bg]]"],
                "sources_count": 1,
                "updated_at": "2026-11-14",
                "last_verified": "2026-12-26",
            },
            {
                "page_id": "pattern/fg-bg",
                "page_type": "pattern",
                "slug": "fg-bg",
                "title": "前后台分离与异步记忆编排模式",
                "description": "解耦前台低延迟响应与后台记忆汇总",
                "domain": "ai-agent",
                "tags": ["前后台分离", "记忆管理"],
                "file_path": "patterns/fg-bg.md",
                "body_markdown": "# 前后台分离\n避免后台写入阻塞主语音对话通道。",
                "provenance": [{"source_id": "aster:v3", "title": "Voice 3", "date": "2026-11-15", "kind": "aster_post"}],
                "links": ["[[concept/voice-agent]]"],
                "sources_count": 1,
                "updated_at": "2026-11-15",
                "last_verified": "2026-12-26",
            },
        ]
        links = [
            {"source_page_id": "concept/voice-agent", "target_page_id": "pattern/fg-bg", "relation": "has_pattern", "weight": 2.5},
            {"source_page_id": "pattern/fg-bg", "target_page_id": "concept/voice-agent", "relation": "applies_to", "weight": 2.5},
        ]
        self.store.replace_wiki_pages_by_types(("concept", "pattern"), pages, links)

        # Chinese FTS5 search
        res_cn = self.store.search("前后台分离")
        ids_cn = [h["page_id"] for h in res_cn["wiki_hits"]]
        self.assertIn("pattern/fg-bg", ids_cn)

        # English FTS5 search
        res_en = self.store.search("Pipecat")
        ids_en = [h["page_id"] for h in res_en["wiki_hits"]]
        self.assertIn("concept/voice-agent", ids_en)

        # Backlinks check
        fetched = self.store.get_wiki_page("concept/voice-agent")
        self.assertEqual(len(fetched["backlinks"]), 1)
        self.assertEqual(fetched["backlinks"][0]["source_page_id"], "pattern/fg-bg")


if __name__ == "__main__":
    unittest.main()
