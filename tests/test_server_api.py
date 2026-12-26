"""Integration tests for zero-dependency Web Workbench HTTP server & all API routes."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from wiki_engine.config import WikiConfig
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.server import create_server
from wiki_engine.store import WikiStore


class TestWebServerAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "2026-12-26-sample.md").write_text(
            "---\ntitle: OKF 与 LLM 结构化输出笔记\ndate: 2026-12-26\ntags: [OKF, json_schema, grounding]\n---\n\n"
            "# OKF 与 LLM 结构化输出笔记\n讨论 strict json_schema 降级回退与编译型 LLM Wiki。",
            encoding="utf-8",
        )
        self.config = WikiConfig(
            root_dir=self.root,
            raw={
                "wiki_title": "HTTP Test Wiki",
                "vault_dir": "vault",
                "data_dir": "data",
                "db_path": "data/wiki.db",
                "graph_path": "data/graph.json",
                "inbox_dir": "inbox",
                "stale_days": 90,
                "sources": {
                    "aster_public_content": {"enabled": False, "path": ""},
                    "experience_dirs": [],
                    "git_repos": [],
                    "inbox": {"enabled": True, "path": "inbox"},
                },
            },
        )
        self.store = WikiStore(self.config.db_path)
        self.san = Sanitizer()
        self.httpd = create_server(self.config, self.store, self.san, host="127.0.0.1", port=0)
        self.port = self.httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def _get(self, path: str):
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=10) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")

    def _post_json(self, path: str, payload: dict):
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_full_http_api_and_static_assets(self) -> None:
        # 1. Static frontend assets
        st, ctype, html = self._get("/")
        self.assertEqual(st, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("Personal OKF / LLM Wiki", html)

        st_css, _, _ = self._get("/styles.css")
        st_js, _, _ = self._get("/app.js")
        self.assertEqual(st_css, 200)
        self.assertEqual(st_js, 200)

        # 2. Trigger full distillation via POST /api/actions/distill
        st_d, distill = self._post_json("/api/actions/distill", {"mode": "local", "days": 7})
        self.assertEqual(st_d, 200)
        self.assertTrue(distill["ok"])
        self.assertGreaterEqual(distill["ingest"]["inserted"], 1)
        self.assertGreaterEqual(distill["compile"]["concepts"], 1)

        # 3. Health, stats, graph
        _, _, h_raw = self._get("/api/health")
        self.assertEqual(json.loads(h_raw)["status"], "ok")

        _, _, stats_raw = self._get("/api/stats")
        stats = json.loads(stats_raw)
        self.assertGreaterEqual(stats["pages_total"], 2)
        self.assertEqual(stats["lint_summary"]["sanitization_leaks"], 0)

        _, _, graph_raw = self._get("/api/graph")
        graph = json.loads(graph_raw)
        self.assertGreaterEqual(len(graph["nodes"]), 1)

        # 4. Pages list + single page details
        _, _, pages_raw = self._get("/api/pages")
        pages = json.loads(pages_raw)["pages"]
        self.assertGreaterEqual(len(pages), 1)
        first_id = pages[0]["page_id"]

        _, _, page_raw = self._get(f"/api/page?id={first_id}")
        page = json.loads(page_raw)
        self.assertEqual(page["page_id"], first_id)
        self.assertIn("backlinks", page)
        self.assertIn("provenance", page)

        # 5. Bilingual FTS5 Search
        _, _, search_raw = self._get("/api/search?q=OKF")
        search = json.loads(search_raw)
        self.assertGreaterEqual(len(search["wiki_hits"]), 1)

        # 6. Studio & Audit endpoints
        _, _, studio_raw = self._get("/api/studio")
        studio = json.loads(studio_raw)
        self.assertIsNotNone(studio["latest_review"])
        self.assertIsNotNone(studio["topic_pool"])

        _, _, audit_raw = self._get("/api/audit")
        audit = json.loads(audit_raw)
        self.assertGreaterEqual(len(audit["runs"]), 1)
        self.assertEqual(audit["lint"]["summary"]["sanitization_leaks"], 0)

        # 7. On-demand generator endpoint
        st_g, gen = self._post_json("/api/actions/generate", {"target": "pitfalls"})
        self.assertEqual(st_g, 200)
        self.assertTrue(gen["ok"])

        # 8. Error handling (404 / 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx_404:
            self._get("/api/page?id=concept/does-not-exist")
        self.assertEqual(ctx_404.exception.code, 404)

        with self.assertRaises(urllib.error.HTTPError) as ctx_400:
            self._post_json("/api/actions/generate", {"target": "invalid"})
        self.assertEqual(ctx_400.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
