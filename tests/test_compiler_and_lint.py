"""Tests for OKF 0.2 Compiler, Graph JSON builder, and Wiki Health Linter."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from wiki_engine.compiler import WikiCompiler
from wiki_engine.config import WikiConfig
from wiki_engine.linter import lint_wiki
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.store import WikiStore


class TestCompilerAndLinter(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = WikiConfig(
            root_dir=self.root,
            raw={
                "wiki_title": "Test Wiki",
                "vault_dir": "vault",
                "data_dir": "data",
                "db_path": "data/wiki.db",
                "graph_path": "data/graph.json",
                "inbox_dir": "inbox",
                "stale_days": 90,
            },
        )
        self.store = WikiStore(self.config.db_path)
        self.san = Sanitizer()
        self._seed_sources()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _seed_sources(self) -> None:
        samples = [
            {
                "source_id": "aster:okf-part-3",
                "ingestor": "aster",
                "source_kind": "aster_post",
                "title": "从 RAG 到 OKF 0.2：LLM Wiki 实践",
                "source_ref": "aster/post/okf-part-3",
                "published_at": "2026-12-10",
                "updated_at": "2026-12-10",
                "domain": "knowledge-architecture",
                "tags": ["OKF", "LLM Wiki", "RAG"],
                "summary": "OKF 0.2 定义了 YAML frontmatter 与信任信号。",
                "body_markdown": "## LLM Wiki 像编译器\n取舍：提前整理能减少重复工作，但错误和过时结论必须持续巡检避免腐烂。",
                "metadata": {},
                "content_hash": "h1",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "aster:voice-bg",
                "ingestor": "aster",
                "source_kind": "aster_post",
                "title": "Voice Agent 实践：Pipecat 与前后台分离",
                "source_ref": "aster/post/voice-bg",
                "published_at": "2026-12-15",
                "updated_at": "2026-12-15",
                "domain": "ai-agent",
                "tags": ["Voice Agent", "Pipecat", "前后台分离"],
                "summary": "前后台分离与 Write-Once 工具重试。",
                "body_markdown": "## 前后台分离\n必须防止工具超时重试导致的重复写入。",
                "metadata": {},
                "content_hash": "h2",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "aster:openfga-old",
                "ingestor": "aster",
                "source_kind": "aster_post",
                "title": "权限系统探索：为什么用 OpenFGA ReBAC 不用 OPA",
                "source_ref": "aster/post/openfga",
                "published_at": "2025-01-10",
                "updated_at": "2025-01-10",
                "domain": "security-auth",
                "tags": ["OpenFGA", "ReBAC", "OPA"],
                "summary": "对比 OpenFGA 与 OPA 选型。",
                "body_markdown": "## ReBAC 关系图\nOPA 处理深层对象关系维护代价高。",
                "metadata": {},
                "content_hash": "h3",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
        ]
        for s in samples:
            self.store.upsert_source(s)

    def test_compile_creates_okf_pages_index_log_and_graph(self) -> None:
        compiler = WikiCompiler(self.config, self.store, self.san)
        res = compiler.compile(mode="local", reference_date=date(2026, 12, 26))

        self.assertGreaterEqual(res["concepts"], 3)
        self.assertGreaterEqual(res["decisions"], 2)
        self.assertTrue((self.config.vault_dir / "INDEX.md").exists())
        self.assertTrue((self.config.vault_dir / "LOG.md").exists())
        self.assertTrue(self.config.graph_path.exists())

        graph = json.loads(self.config.graph_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(graph["nodes"]), 4)
        self.assertGreaterEqual(len(graph["edges"]), 2)
        self.assertGreaterEqual(len(graph["communities"]), 2)

        okf_md = (self.config.vault_dir / "concepts" / "rag-and-okf-wiki.md").read_text(encoding="utf-8")
        self.assertIn('okf_version: "0.2"', okf_md)
        self.assertIn("provenance:", okf_md)

    def test_linter_detects_broken_link_orphan_stale_and_leak(self) -> None:
        compiler = WikiCompiler(self.config, self.store, self.san)
        compiler.compile(mode="local", reference_date=date(2026, 12, 26))

        # Baseline should have 0 broken links and 0 leaks, and detect OpenFGA as stale
        base_report = lint_wiki(self.config, self.store, self.san, reference_date=date(2026, 12, 26))
        self.assertEqual(base_report["summary"]["broken_links"], 0)
        self.assertEqual(base_report["summary"]["sanitization_leaks"], 0)
        self.assertGreaterEqual(base_report["summary"]["stale_pages"], 1)

        # Inject a broken wikilink + orphan page + missing provenance + residual leak file
        self.store.upsert_wiki_page(
            {
                "page_id": "concept/broken-orphan",
                "page_type": "concept",
                "slug": "broken-orphan",
                "title": "Broken Orphan Test",
                "description": "Test",
                "domain": "general-engineering",
                "tags": [],
                "file_path": "concepts/broken-orphan.md",
                "body_markdown": "# Broken\nPoints to [[concept/non-existent-target]].",
                "provenance": [],
                "links": [],
                "sources_count": 0,
                "updated_at": "2026-12-26",
                "last_verified": "2026-12-26",
            },
            outgoing_links=[],
        )
        (self.config.vault_dir / "concepts" / "broken-orphan.md").write_text(
            "Leak test: https://secret.yundiz.com/internal", encoding="utf-8"
        )

        dirty_report = lint_wiki(self.config, self.store, self.san, reference_date=date(2026, 12, 26))
        self.assertGreaterEqual(dirty_report["summary"]["broken_links"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["orphan_pages"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["missing_provenance"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["sanitization_leaks"], 1)
        self.assertLess(dirty_report["health_score"], base_report["health_score"])


if __name__ == "__main__":
    unittest.main()
