"""Tests for unified wiki_cli.py subcommands, OptionalLLMClient caching, and fallback logging."""

from __future__ import annotations

import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import wiki_cli
from wiki_engine.compiler import WikiCompiler
from wiki_engine.config import load_config
from wiki_engine.ingestors import run_all_ingestors
from wiki_engine.llm_client import OptionalLLMClient
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.store import WikiStore


class TestCLIAndLLM(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "2026-12-26-cli-note.md").write_text(
            "---\ntitle: OKF 与 Voice Agent 笔记\ndate: 2026-12-26\n"
            "tags: [OKF, Voice Agent, Pipecat, json_schema, 前后台分离, write-once]\n---\n\n"
            "# OKF 与 Voice Agent 笔记\n"
            "记录编译型 LLM Wiki、Pipecat 实时链路、前后台分离与 json_schema 容错边界。",
            encoding="utf-8",
        )
        self.cfg_path = self.root / "config.json"
        self.cfg_path.write_text(
            json.dumps(
                {
                    "wiki_title": "CLI Test Wiki",
                    "vault_dir": str(self.root / "vault"),
                    "data_dir": str(self.root / "data"),
                    "db_path": str(self.root / "data" / "wiki.db"),
                    "graph_path": str(self.root / "data" / "graph.json"),
                    "inbox_dir": str(inbox),
                    "stale_days": 90,
                    "sources": {
                        "aster_public_content": {"enabled": False, "path": ""},
                        "experience_dirs": [],
                        "git_repos": [],
                        "inbox": {"enabled": True, "path": str(inbox)},
                    },
                    "sanitizer": {
                        "extra_internal_domains": ["corp-demo.example"],
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli_json(self, *args: str) -> dict:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = wiki_cli.main(["--config", str(self.cfg_path), "--json", *args])
        self.assertEqual(code, 0, f"CLI exited {code}: {buf.getvalue()}")
        return json.loads(buf.getvalue())

    def test_cli_end_to_end_subcommands_and_domain_rejection(self) -> None:
        ing = self._run_cli_json("ingest")
        self.assertEqual(ing["inserted"], 1)

        comp = self._run_cli_json("compile", "--mode", "local")
        self.assertGreaterEqual(comp["concepts"], 1)
        self.assertEqual(comp["requested_mode"], "local")
        self.assertEqual(comp["effective_mode"], "local")

        # Search technical symbol json_schema via CLI
        search = self._run_cli_json("search", "json_schema")
        self.assertGreaterEqual(len(search["wiki_hits"]), 1)

        rev = self._run_cli_json("review", "--days", "7")
        self.assertTrue(Path(rev["file_path"]).exists())

        ideas = self._run_cli_json("blog-ideas")
        self.assertTrue(Path(ideas["pool_file"]).exists())

        pit = self._run_cli_json("pitfalls")
        self.assertTrue(Path(pit["file_path"]).exists())

        # Invalid domain path traversal rejected by CLI with exit code 2
        bad_code = wiki_cli.main(["--config", str(self.cfg_path), "pitfalls", "--domain", "../../bad"])
        self.assertEqual(bad_code, 2)

        lint = self._run_cli_json("lint")
        self.assertEqual(lint["summary"]["broken_links"], 0)
        self.assertEqual(lint["summary"]["missing_files_on_disk"], 0)
        self.assertEqual(lint["summary"]["sanitization_leaks"], 0)

        stats = self._run_cli_json("stats")
        self.assertEqual(stats["sources_total"], 1)

    def test_llm_mode_caches_in_sqlite_enriches_concept_pattern_decision_and_logs_fallback(self) -> None:
        # 1. Offline unconfigured client gracefully logs fallback_reason
        cfg = load_config(str(self.cfg_path))
        store = WikiStore(cfg.db_path)
        san = Sanitizer.from_config(cfg.sanitizer_cfg)
        run_all_ingestors(cfg, store, san)

        offline = OptionalLLMClient(base_url="", api_key="", model="", sanitizer=san, store=store)
        self.assertFalse(offline.available)
        res_fb = WikiCompiler(cfg, store, san, llm_client=offline).compile(
            mode="llm", reference_date=date(2026, 12, 26)
        )
        self.assertEqual(res_fb["requested_mode"], "llm")
        self.assertEqual(res_fb["effective_mode"], "local")
        self.assertIn("llm_unconfigured", res_fb["fallback_reason"] or "")

        # 2. Mock local OpenAI-compatible server verifying outbound/inbound sanitization + SQLite caching
        received_prompts = []

        class MockLLMHandler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                received_prompts.append(payload["messages"][-1]["content"])
                resp = {
                    "choices": [
                        {
                            "message": {
                                "content": "合成总结：边界提醒，请勿暴露 https://internal.corp-demo.example/api 和 Bearer secretToken123456789。"
                            }
                        }
                    ]
                }
                raw = json.dumps(resp, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        srv = HTTPServer(("127.0.0.1", 0), MockLLMHandler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            # Run 1: populates SQLite llm_cache across Concept, Pattern, AND Decision!
            client1 = OptionalLLMClient(
                base_url=f"http://127.0.0.1:{port}/v1",
                api_key="test-key",
                model="test-model",
                sanitizer=san,
                store=store,
            )
            res1 = WikiCompiler(cfg, store, san, llm_client=client1).compile(
                mode="llm", reference_date=date(2026, 12, 26)
            )
            self.assertEqual(res1["effective_mode"], "llm")
            self.assertGreaterEqual(client1.api_calls, 3)  # Concept + Pattern + Decision all enriched!
            first_run_calls = len(received_prompts)

            # Verify LLM enrichment actually landed in Concept, Pattern, AND Decision markdown & sanitized!
            for ptype in ("concept", "pattern", "decision"):
                pages = store.list_wiki_pages(page_type=ptype)
                self.assertTrue(any("LLM 增强" in p["body_markdown"] for p in pages), f"Missing LLM section in {ptype}")
                for p in pages:
                    self.assertNotIn("corp-demo.example", p["body_markdown"])
                    self.assertNotIn("secretToken123456789", p["body_markdown"])

            # Run 2: identical inputs MUST hit SQLite llm_cache with ZERO new HTTP API calls!
            client2 = OptionalLLMClient(
                base_url=f"http://127.0.0.1:{port}/v1",
                api_key="test-key",
                model="test-model",
                sanitizer=san,
                store=store,
            )
            res2 = WikiCompiler(cfg, store, san, llm_client=client2).compile(
                mode="llm", reference_date=date(2026, 12, 26)
            )
            self.assertEqual(client2.api_calls, 0)
            self.assertEqual(client2.cache_hits, first_run_calls)
            self.assertEqual(len(received_prompts), first_run_calls)
            self.assertEqual(res2["llm_cache_hits"], first_run_calls)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
