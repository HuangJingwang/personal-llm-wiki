"""Tests for Human-Safe OKF 0.2 Compiler, Dynamic Concept Discovery, Graph JSON, and Linter."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from wiki_engine.compiler import WikiCompiler
from wiki_engine.config import WikiConfig
from wiki_engine.frontmatter import (
    AUTO_END,
    AUTO_START,
    HUMAN_END,
    HUMAN_START,
    extract_human_notes,
    update_human_notes_document,
)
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
        self.san = Sanitizer(extra_internal_domains=["corp-demo.example"])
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
                "metadata": {"slug": "okf-part-3"},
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
                "metadata": {"slug": "voice-bg"},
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
                "metadata": {"slug": "openfga"},
                "content_hash": "h3",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            # git_theme_7d and git_theme_30d MUST NOT inflate concept sources_count!
            {
                "source_id": "git:repo:30d",
                "ingestor": "git_theme",
                "source_kind": "git_theme_30d",
                "title": "demo-repo 近 30d 工程演进主题",
                "source_ref": "git://repo/log/30d",
                "published_at": "2026-12-26",
                "updated_at": "2026-12-26",
                "domain": "ai-agent",
                "tags": ["Voice Agent", "Pipecat"],
                "summary": "30d rollup",
                "body_markdown": "2026-12-25 fix(voice): 必须避免重复计数",
                "metadata": {},
                "content_hash": "h4",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "git:repo:7d",
                "ingestor": "git_theme",
                "source_kind": "git_theme_7d",
                "title": "demo-repo 近 7d 工程演进主题",
                "source_ref": "git://repo/log/7d",
                "published_at": "2026-12-26",
                "updated_at": "2026-12-26",
                "domain": "ai-agent",
                "tags": ["Voice Agent", "Pipecat"],
                "summary": "7d rollup",
                "body_markdown": "2026-12-25 fix(voice): 必须避免重复计数",
                "metadata": {},
                "content_hash": "h5",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
        ]
        for s in samples:
            self.store.upsert_source(s)

    def test_compile_creates_partitioned_okf_pages_and_excludes_7d_30d_git_inflation(self) -> None:
        compiler = WikiCompiler(self.config, self.store, self.san)
        res = compiler.compile(mode="local", reference_date=date(2026, 12, 26))

        self.assertGreaterEqual(res["concepts"], 3)
        self.assertGreaterEqual(res["decisions"], 2)
        self.assertTrue((self.config.vault_dir / "INDEX.md").exists())
        self.assertTrue((self.config.vault_dir / "LOG.md").exists())
        self.assertTrue(self.config.graph_path.exists())

        # Voice agent must NOT count git_theme_7d / git_theme_30d
        voice_page = self.store.get_wiki_page("concept/voice-agent")
        self.assertIsNotNone(voice_page)
        self.assertEqual(voice_page["sources_count"], 1)
        self.assertNotIn("git:repo:30d", voice_page["body_markdown"])

        okf_md = (self.config.vault_dir / "concepts" / "rag-and-okf-wiki.md").read_text(encoding="utf-8")
        self.assertIn('okf_version: "0.2"', okf_md)
        self.assertIn('managed_by: "auto"', okf_md)
        self.assertIn("locked: false", okf_md)
        self.assertIn(AUTO_START, okf_md)
        self.assertIn(AUTO_END, okf_md)
        self.assertIn(HUMAN_START, okf_md)
        self.assertIn(HUMAN_END, okf_md)

    def test_human_partition_locked_and_handwritten_cards_survive_recompilation(self) -> None:
        compiler = WikiCompiler(self.config, self.store, self.san)
        compiler.compile(mode="local", reference_date=date(2026, 12, 26))

        # 1. User writes personal notes inside HUMAN block of an auto-compiled card
        okf_path = self.config.vault_dir / "concepts" / "rag-and-okf-wiki.md"
        updated_okf, mb = update_human_notes_document(
            okf_path.read_text(encoding="utf-8"),
            "## 我的实战批注\n\n这条手写笔记绝不能被重新编译销毁！",
        )
        self.assertEqual(mb, "hybrid")
        okf_path.write_text(updated_okf, encoding="utf-8")

        # 2. User marks another compiled card as `locked: true` with custom body
        voice_path = self.config.vault_dir / "concepts" / "voice-agent.md"
        locked_content = (
            "---\n"
            'okf_version: "0.2"\n'
            'type: "Concept"\n'
            'id: "concept/voice-agent"\n'
            'slug: "voice-agent"\n'
            'title: "我的锁定版 Voice Agent 笔记"\n'
            'domain: "ai-agent"\n'
            'managed_by: "human"\n'
            "locked: true\n"
            "---\n\n"
            "# 我的锁定版 Voice Agent 笔记\n\n完全手工维护，关联 [[concept/rag-and-okf-wiki]]。\n"
        )
        voice_path.write_text(locked_content, encoding="utf-8")

        # 3. User creates a brand-new standalone human card in vault/concepts/
        custom_path = self.config.vault_dir / "concepts" / "my-custom-note.md"
        custom_content = (
            "---\n"
            'type: "Concept"\n'
            'id: "concept/my-custom-note"\n'
            'slug: "my-custom-note"\n'
            'title: "手工新建架构备忘"\n'
            'domain: "general-engineering"\n'
            'managed_by: "human"\n'
            "locked: false\n"
            "---\n\n"
            "# 手工新建架构备忘\n\n引用 [[concept/rag-and-okf-wiki]]。\n"
        )
        custom_path.write_text(custom_content, encoding="utf-8")

        # Re-compile!
        compiler.compile(mode="local", reference_date=date(2026, 12, 27))

        # Verify 1: HUMAN notes preserved & managed_by stays hybrid
        okf_after = okf_path.read_text(encoding="utf-8")
        self.assertIn("这条手写笔记绝不能被重新编译销毁！", extract_human_notes(okf_after))
        self.assertIn('managed_by: "hybrid"', okf_after)

        # Verify 2: Locked/human file untouched byte-for-byte & indexed into SQLite + Graph
        self.assertEqual(voice_path.read_text(encoding="utf-8"), locked_content)
        voice_db = self.store.get_wiki_page("concept/voice-agent")
        self.assertEqual(voice_db["title"], "我的锁定版 Voice Agent 笔记")

        # Verify 3: Custom hand-created card survives and is indexed with backlinks
        self.assertTrue(custom_path.exists())
        self.assertEqual(custom_path.read_text(encoding="utf-8"), custom_content)
        custom_db = self.store.get_wiki_page("concept/my-custom-note")
        self.assertIsNotNone(custom_db)
        graph = json.loads(self.config.graph_path.read_text(encoding="utf-8"))
        self.assertIn("concept/my-custom-note", {n["id"] for n in graph["nodes"]})

    def test_dynamic_candidate_concept_discovery(self) -> None:
        # Seed 2 uncovered sources sharing a recurring niche tag ("WebAssembly")
        for idx in (1, 2):
            self.store.upsert_source(
                {
                    "source_id": f"inbox:wasm-{idx}",
                    "ingestor": "inbox",
                    "source_kind": "inbox_note",
                    "title": f"WebAssembly 沙箱实践笔记 #{idx}",
                    "source_ref": f"inbox/wasm-{idx}.md",
                    "published_at": "2026-12-26",
                    "updated_at": "2026-12-26",
                    "domain": "backend-distributed",
                    "tags": ["WebAssembly", "Sandbox"],
                    "summary": "探索 WASM 沙箱隔离执行。",
                    "body_markdown": "# WASM\n探讨插件隔离沙箱机制。",
                    "metadata": {},
                    "content_hash": f"wasm-h{idx}",
                    "sanitized_redactions": 0,
                    "redactions_map": {},
                }
            )
        compiler = WikiCompiler(self.config, self.store, self.san)
        res = compiler.compile(mode="local", reference_date=date(2026, 12, 26))
        self.assertGreaterEqual(res["dynamic_concepts"], 1)
        dyn_page = self.store.get_wiki_page("concept/webassembly")
        self.assertIsNotNone(dyn_page)
        self.assertEqual(dyn_page["status"], "draft")
        self.assertEqual(dyn_page["sources_count"], 2)

    def test_linter_detects_missing_disk_file_unindexed_file_index_broken_link_and_leak(self) -> None:
        compiler = WikiCompiler(self.config, self.store, self.san)
        compiler.compile(mode="local", reference_date=date(2026, 12, 26))

        base_report = lint_wiki(self.config, self.store, self.san, reference_date=date(2026, 12, 26))
        self.assertEqual(base_report["summary"]["broken_links"], 0)
        self.assertEqual(base_report["summary"]["missing_files_on_disk"], 0)
        self.assertEqual(base_report["summary"]["unindexed_vault_files"], 0)
        self.assertEqual(base_report["summary"]["sanitization_leaks"], 0)
        self.assertGreaterEqual(base_report["summary"]["stale_pages"], 1)

        # 1. Inject DB ghost page whose file does NOT exist on disk
        self.store.upsert_wiki_page(
            {
                "page_id": "concept/ghost-missing",
                "page_type": "concept",
                "slug": "ghost-missing",
                "title": "Ghost Missing On Disk",
                "description": "Test",
                "domain": "general-engineering",
                "tags": [],
                "file_path": "concepts/ghost-missing.md",
                "body_markdown": "# Ghost\nPoints to [[concept/non-existent-target]].",
                "provenance": [],
                "links": [],
                "sources_count": 0,
                "updated_at": "2026-12-26",
                "last_verified": "2026-12-26",
            },
            outgoing_links=[],
        )

        # 2. Drop an unindexed file on disk containing a leak
        (self.config.vault_dir / "concepts" / "unindexed-leak.md").write_text(
            "Leak test: https://secret.corp-demo.example/internal", encoding="utf-8"
        )

        # 3. Inject a broken wikilink into vault/INDEX.md
        index_md = self.config.vault_dir / "INDEX.md"
        index_md.write_text(
            index_md.read_text(encoding="utf-8") + "\n- [[draft/ghost-index-target]]\n",
            encoding="utf-8",
        )

        dirty_report = lint_wiki(self.config, self.store, self.san, reference_date=date(2026, 12, 26))
        self.assertGreaterEqual(dirty_report["summary"]["broken_links"], 2)  # page + INDEX.md
        self.assertEqual(dirty_report["summary"]["missing_files_on_disk"], 1)
        self.assertEqual(dirty_report["summary"]["unindexed_vault_files"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["orphan_pages"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["missing_provenance"], 1)
        self.assertGreaterEqual(dirty_report["summary"]["sanitization_leaks"], 1)
        self.assertLess(dirty_report["health_score"], base_report["health_score"])


if __name__ == "__main__":
    unittest.main()
