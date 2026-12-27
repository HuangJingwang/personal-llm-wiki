"""Integration tests for hardened HTTP server: CSRF/Host/Origin/Traversal, Concurrency Lock, Inbox & Notes."""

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
from wiki_engine.server import CSRF_HEADER_NAME, CSRF_HEADER_VALUE, create_server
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

    def _get(self, path: str, headers: dict | None = None):
        req = urllib.request.Request(f"{self.base_url}{path}", headers=headers or {}, method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")

    def _get_with_headers(self, path: str, headers: dict | None = None):
        req = urllib.request.Request(f"{self.base_url}{path}", headers=headers or {}, method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers.items()), resp.read().decode("utf-8")

    def _mutate_json(self, method: str, path: str, payload: dict, extra_headers: dict | None = None, include_csrf: bool = True):
        hdrs = {"Content-Type": "application/json"}
        if include_csrf:
            hdrs[CSRF_HEADER_NAME] = CSRF_HEADER_VALUE
        if extra_headers:
            hdrs.update(extra_headers)
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers=hdrs,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_full_http_api_esm_assets_inbox_and_human_notes(self) -> None:
        # 1. Static frontend assets (HTML, CSS, native ES Modules)
        st, ctype, html = self._get("/")
        self.assertEqual(st, 200)
        self.assertIn("text/html", ctype)
        self.assertIn('type="module" src="/js/main.js"', html)

        for asset in (
            "/styles.css",
            "/js/main.js",
            "/js/api.js",
            "/js/state.js",
            "/js/markdown.js",
            "/js/graph.js",
            "/js/command_palette.js",
            "/js/views/wiki.js",
            "/js/views/studio.js",
            "/js/views/audit.js",
        ):
            st_a, _, _ = self._get(asset)
            self.assertEqual(st_a, 200, f"Asset missing: {asset}")

        # 2. Trigger full distillation via POST /api/actions/distill
        st_d, distill = self._mutate_json("POST", "/api/actions/distill", {"mode": "local", "days": 7})
        self.assertEqual(st_d, 200)
        self.assertTrue(distill["ok"])
        self.assertGreaterEqual(distill["compile"]["concepts"], 1)

        # 3. Health, stats, graph, pages, single page, raw source preview
        _, _, h_raw = self._get("/api/health")
        self.assertEqual(json.loads(h_raw)["status"], "ok")

        _, _, stats_raw = self._get("/api/stats")
        stats = json.loads(stats_raw)
        self.assertEqual(stats["lint_summary"]["sanitization_leaks"], 0)

        _, _, pages_raw = self._get("/api/pages")
        pages = json.loads(pages_raw)["pages"]
        first_id = pages[0]["page_id"]

        _, _, page_raw = self._get(f"/api/page?id={first_id}")
        page = json.loads(page_raw)
        self.assertIn("human_notes", page)
        self.assertIn("auto_markdown", page)

        # 4. Technical symbol FTS5 search + raw source endpoint
        _, _, search_raw = self._get("/api/search?q=json_schema")
        search = json.loads(search_raw)
        self.assertEqual(search["match_mode"], "fts_and")
        self.assertGreaterEqual(len(search["wiki_hits"]), 1)
        self.assertGreaterEqual(len(search["source_hits"]), 1)

        src_id = search["source_hits"][0]["source_id"]
        st_src, _, src_raw = self._get(f"/api/source?id={src_id}")
        self.assertEqual(st_src, 200)
        self.assertEqual(json.loads(src_raw)["source_id"], src_id)

        # 5. PUT /api/page/notes updates HUMAN block and survives re-distill!
        st_n, note_res = self._mutate_json(
            "PUT",
            "/api/page/notes",
            {"page_id": first_id, "notes": "前端写入的手工批注：保留测试 Bearer secret1234567890"},
        )
        self.assertEqual(st_n, 200)
        self.assertEqual(note_res["page"]["managed_by"], "hybrid")
        self.assertIn("前端写入的手工批注", note_res["page"]["human_notes"])
        self.assertNotIn("secret1234567890", note_res["page"]["human_notes"])

        # Re-distill and confirm HUMAN notes survive!
        self._mutate_json("POST", "/api/actions/distill", {"mode": "local", "days": 7})
        _, _, after_raw = self._get(f"/api/page?id={first_id}")
        self.assertIn("前端写入的手工批注", json.loads(after_raw)["human_notes"])

        # 6. POST /api/inbox creates a sanitized note atomically and ingests it
        st_i, inbox_res = self._mutate_json(
            "POST",
            "/api/inbox",
            {
                "title": "Web 端新建随笔测试",
                "domain": "ai-agent",
                "tags": ["OKF", "Web测试"],
                "body": "记录通过 Web 端快速新建随笔，含脱敏验证 10.0.0.5。",
            },
        )
        self.assertEqual(st_i, 201)
        self.assertTrue(inbox_res["ok"])
        created_src = self.store.get_source(inbox_res["source_id"])
        self.assertIsNotNone(created_src)
        self.assertNotIn("10.0.0.5", created_src["body_markdown"])

        # 7. Security headers, llms.txt, Agent Context Pack, Graph-RAG /api/ask, and /api/actions/lint
        st_sec, sec_hdrs, _ = self._get_with_headers("/")
        self.assertEqual(st_sec, 200)
        self.assertEqual(sec_hdrs.get("X-Frame-Options"), "DENY")
        self.assertEqual(sec_hdrs.get("Referrer-Policy"), "no-referrer")
        self.assertIn("default-src 'self'", sec_hdrs.get("Content-Security-Policy", ""))

        st_llms, llms_ct, llms_txt = self._get("/api/llms.txt")
        self.assertEqual(st_llms, 200)
        self.assertIn("text/plain", llms_ct)
        self.assertIn("# HTTP Test Wiki", llms_txt)
        self.assertIn("vault/", llms_txt)

        st_pack, _, pack_raw = self._get(f"/api/export/context-pack?page={first_id}")
        self.assertEqual(st_pack, 200)
        pack = json.loads(pack_raw)
        self.assertGreaterEqual(pack["included_count"], 1)
        self.assertGreater(pack["approx_tokens"], 0)
        self.assertIn("Agent Context Pack", pack["markdown"])

        st_ask, ask_res = self._mutate_json(
            "POST",
            "/api/ask",
            {"question": "json_schema 降级回退怎么处理？", "mode": "local"},
        )
        self.assertEqual(st_ask, 200)
        self.assertEqual(ask_res["mode"], "local")
        self.assertIn("[[", ask_res["answer_markdown"])
        self.assertGreaterEqual(len(ask_res["citations_wiki"]), 1)

        st_lint, lint_res = self._mutate_json("POST", "/api/actions/lint", {})
        self.assertEqual(st_lint, 200)
        self.assertTrue(lint_res["ok"])
        self.assertIn("health_score", lint_res["lint"])

    def test_security_csrf_host_origin_traversal_and_concurrency_lock(self) -> None:
        # Missing X-Wiki-Client header -> 403
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json("POST", "/api/actions/generate", {"target": "pitfalls"}, include_csrf=False)
        self.assertEqual(ctx.exception.code, 403)

        # Cross-origin Origin header -> 403
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json(
                "POST",
                "/api/actions/generate",
                {"target": "pitfalls"},
                extra_headers={"Origin": "https://evil.example"},
            )
        self.assertEqual(ctx.exception.code, 403)

        # Cross-site Sec-Fetch-Site header -> 403
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json(
                "POST",
                "/api/actions/generate",
                {"target": "pitfalls"},
                extra_headers={"Sec-Fetch-Site": "cross-site"},
            )
        self.assertEqual(ctx.exception.code, 403)

        # DNS Rebinding spoofed Host header -> 403
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/health", headers={"Host": "evil.attacker.com"})
        self.assertEqual(ctx.exception.code, 403)

        # Non-JSON Content-Type -> 415
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json(
                "POST",
                "/api/actions/generate",
                {"target": "pitfalls"},
                extra_headers={"Content-Type": "text/plain"},
            )
        self.assertEqual(ctx.exception.code, 415)

        # Domain path traversal -> 400
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json(
                "POST",
                "/api/actions/generate",
                {"target": "pitfalls", "domain": "../../etc/evil"},
            )
        self.assertEqual(ctx.exception.code, 400)
        self.assertFalse((self.root / "etc" / "evil.md").exists())

        # Invalid days / limit -> 400
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._mutate_json("POST", "/api/actions/distill", {"days": "not-an-int"})
        self.assertEqual(ctx.exception.code, 400)

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/search?q=OKF&limit=abc")
        self.assertEqual(ctx.exception.code, 400)

        # Concurrency write lock -> 409 Conflict when another write holds the mutex
        lock = self.httpd._write_lock  # type: ignore[attr-defined]
        self.assertTrue(lock.acquire(blocking=False))
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx_409:
                self._mutate_json("POST", "/api/actions/distill", {"mode": "local", "days": 7})
            self.assertEqual(ctx_409.exception.code, 409)
        finally:
            lock.release()


if __name__ == "__main__":
    unittest.main()
