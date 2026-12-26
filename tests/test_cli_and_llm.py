"""Tests for unified wiki_cli.py subcommands and OptionalLLMClient fallback/sanitization."""

from __future__ import annotations

import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import wiki_cli
from wiki_engine.llm_client import OptionalLLMClient
from wiki_engine.sanitizer import Sanitizer


class TestCLIAndLLM(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "2026-12-26-cli-note.md").write_text(
            "---\ntitle: OKF 与 Voice Agent 笔记\ndate: 2026-12-26\ntags: [OKF, Voice Agent, Pipecat, json_schema]\n---\n\n"
            "# OKF 与 Voice Agent 笔记\n记录编译型 LLM Wiki、Pipecat 实时链路与 json_schema 容错边界。",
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

    def test_cli_end_to_end_subcommands(self) -> None:
        ing = self._run_cli_json("ingest")
        self.assertEqual(ing["inserted"], 1)

        comp = self._run_cli_json("compile", "--mode", "local")
        self.assertGreaterEqual(comp["concepts"], 1)

        search = self._run_cli_json("search", "Pipecat")
        self.assertGreaterEqual(len(search["wiki_hits"]), 1)

        rev = self._run_cli_json("review", "--days", "7")
        self.assertTrue(Path(rev["file_path"]).exists())

        ideas = self._run_cli_json("blog-ideas")
        self.assertTrue(Path(ideas["pool_file"]).exists())

        pit = self._run_cli_json("pitfalls")
        self.assertTrue(Path(pit["file_path"]).exists())

        lint = self._run_cli_json("lint")
        self.assertEqual(lint["summary"]["broken_links"], 0)
        self.assertEqual(lint["summary"]["sanitization_leaks"], 0)

        stats = self._run_cli_json("stats")
        self.assertEqual(stats["sources_total"], 1)

    def test_optional_llm_client_offline_fallback_and_mock_sanitization(self) -> None:
        # Offline unconfigured client gracefully returns None
        offline = OptionalLLMClient(base_url="", api_key="", model="")
        self.assertFalse(offline.available)
        self.assertIsNone(offline.complete("sys", "user"))

        # Mock local OpenAI-compatible server verifying outbound & inbound sanitization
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
                                "content": "合成总结：请勿暴露 https://internal.yundiz.com/api 和 Bearer secretToken123456789。"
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
            client = OptionalLLMClient(
                base_url=f"http://127.0.0.1:{port}/v1",
                api_key="test-key",
                model="test-model",
                sanitizer=Sanitizer(),
            )
            self.assertTrue(client.available)
            out = client.complete("sys", "输入含 10.0.0.1 和 https://pre.yundiz.com/a")
            self.assertIsNotNone(out)
            # Outbound prompt was sanitized before leaving workstation
            self.assertNotIn("yundiz.com", received_prompts[0])
            self.assertNotIn("10.0.0.1", received_prompts[0])
            # Inbound completion was also sanitized
            self.assertNotIn("yundiz.com", out)
            self.assertNotIn("secretToken123456789", out)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
