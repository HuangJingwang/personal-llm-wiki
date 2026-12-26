"""Zero-dependency HTTP API & static Web Workbench server using stdlib ThreadingHTTPServer."""

from __future__ import annotations

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from .compiler import WikiCompiler
from .config import WikiConfig
from .generators import (
    generate_blog_ideas,
    generate_pitfalls_checklist,
    generate_weekly_review,
)
from .ingestors import run_all_ingestors
from .linter import lint_wiki
from .sanitizer import Sanitizer
from .store import WikiStore, utc_now_iso


STATIC_DIR = Path(__file__).resolve().parent.parent / "web"
FRONTMATTER_STRIP_RE = re.compile(r"^---\s*\n[\s\S]*?\n---\s*\n?")


def create_server(
    config: WikiConfig,
    store: WikiStore,
    sanitizer: Optional[Sanitizer] = None,
    host: str = "127.0.0.1",
    port: int = 8790,
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance (easy to run or embed in tests)."""
    san = sanitizer or Sanitizer(
        extra_internal_domains=config.sanitizer_cfg.get("extra_internal_domains"),
        extra_codenames=config.sanitizer_cfg.get("extra_codenames"),
    )

    class WikiRequestHandler(BaseHTTPRequestHandler):
        server_version = "PersonalOKFWiki/0.2"

        def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover - quiet logs
            pass

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, file_path: Path) -> None:
            try:
                resolved = file_path.resolve()
                if not resolved.is_relative_to(STATIC_DIR.resolve()):
                    self._send_json({"error": "Forbidden"}, HTTPStatus.FORBIDDEN)
                    return
                if not resolved.exists() or not resolved.is_file():
                    self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                    return
                content = resolved.read_bytes()
            except OSError:
                self._send_json({"error": "Read error"}, HTTPStatus.INTERNAL_SERVER_ERROR)
                return

            ctype, _ = mimetypes.guess_type(str(resolved))
            if resolved.suffix == ".js":
                ctype = "application/javascript; charset=utf-8"
            elif resolved.suffix == ".css":
                ctype = "text/css; charset=utf-8"
            elif resolved.suffix == ".html":
                ctype = "text/html; charset=utf-8"
            elif not ctype:
                ctype = "application/octet-stream"

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0 or length > 2_000_000:
                return {}
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except (json.JSONDecodeError, UnicodeDecodeError):
                return {}

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/api/health":
                stats = store.get_stats()
                self._send_json(
                    {
                        "status": "ok",
                        "wiki_title": config.wiki_title,
                        "timestamp": utc_now_iso(),
                        "pages_total": stats["pages_total"],
                        "sources_total": stats["sources_total"],
                    }
                )
                return

            if path == "/api/stats":
                stats = store.get_stats()
                lint_rep = lint_wiki(config, store, san)
                stats["health_score"] = lint_rep["health_score"]
                stats["lint_summary"] = lint_rep["summary"]
                stats["wiki_title"] = config.wiki_title
                self._send_json(stats)
                return

            if path == "/api/graph":
                if config.graph_path.exists():
                    try:
                        graph = json.loads(config.graph_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        graph = WikiCompiler(config, store, san).build_graph_json()
                else:
                    graph = WikiCompiler(config, store, san).build_graph_json()
                self._send_json(graph)
                return

            if path == "/api/pages":
                ptype = qs.get("type", [None])[0]
                domain = qs.get("domain", [None])[0]
                tag = qs.get("tag", [None])[0]
                pages = store.list_wiki_pages(page_type=ptype, domain=domain, tag=tag)
                slim = [
                    {
                        "page_id": p["page_id"],
                        "page_type": p["page_type"],
                        "slug": p["slug"],
                        "title": p["title"],
                        "description": p["description"],
                        "domain": p["domain"],
                        "tags": p["tags"],
                        "status": p["status"],
                        "confidence": p["confidence"],
                        "sources_count": p["sources_count"],
                        "updated_at": p["updated_at"],
                        "last_verified": p["last_verified"],
                    }
                    for p in pages
                ]
                self._send_json({"count": len(slim), "pages": slim})
                return

            if path == "/api/page":
                pid = (qs.get("id", [""])[0] or "").strip()
                if not pid:
                    self._send_json({"error": "Missing id parameter"}, HTTPStatus.BAD_REQUEST)
                    return
                page = store.get_wiki_page(pid)
                if not page:
                    self._send_json({"error": f"Page not found: {pid}"}, HTTPStatus.NOT_FOUND)
                    return
                page["body_no_frontmatter"] = FRONTMATTER_STRIP_RE.sub("", page["body_markdown"]).strip()
                self._send_json(page)
                return

            if path == "/api/search":
                q = (qs.get("q", [""])[0] or "").strip()
                ptype = qs.get("type", [None])[0]
                limit = min(max(int(qs.get("limit", ["20"])[0] or 20), 1), 50)
                res = store.search(query=q, page_type=ptype, limit=limit)
                self._send_json(res)
                return

            if path == "/api/studio":
                reviews = store.list_wiki_pages(page_type="review")
                drafts = store.list_wiki_pages(page_type="draft")
                checklists = store.list_wiki_pages(page_type="checklist")
                for col in (reviews, drafts, checklists):
                    for item in col:
                        item["body_no_frontmatter"] = FRONTMATTER_STRIP_RE.sub(
                            "", item["body_markdown"]
                        ).strip()
                topic_pool = next((d for d in drafts if d["slug"] == "blog-topic-pool"), None)
                outlines = [d for d in drafts if d["slug"].startswith("outline-")]
                outlines.sort(key=lambda x: x["slug"])
                self._send_json(
                    {
                        "latest_review": reviews[0] if reviews else None,
                        "reviews": reviews,
                        "topic_pool": topic_pool,
                        "outlines": outlines,
                        "checklists": checklists,
                    }
                )
                return

            if path == "/api/audit":
                stats = store.get_stats()
                lint_rep = lint_wiki(config, store, san)
                runs = store.list_runs(limit=30)
                logs = store.list_audit_logs(limit=40)
                self._send_json(
                    {
                        "stats": stats,
                        "lint": lint_rep,
                        "runs": runs,
                        "logs": logs,
                    }
                )
                return

            # Static files
            if path in ("/", "/index.html"):
                self._send_file(STATIC_DIR / "index.html")
                return
            rel = path.lstrip("/")
            if rel in ("styles.css", "app.js", "favicon.ico"):
                self._send_file(STATIC_DIR / rel)
                return

            self._send_json({"error": f"Unknown route: {path}"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            body = self._read_json_body()

            if path == "/api/actions/distill":
                mode = str(body.get("mode") or "local")
                days = int(body.get("days") or 7)
                ing = run_all_ingestors(config, store, san)
                compiler = WikiCompiler(config, store, san)
                comp = compiler.compile(mode=mode)
                rev = generate_weekly_review(config, store, days=days, mode=mode, sanitizer=san)
                ideas = generate_blog_ideas(config, store, mode=mode, sanitizer=san)
                pit = generate_pitfalls_checklist(config, store, sanitizer=san)
                lint_rep = lint_wiki(config, store, san)
                compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
                self._send_json(
                    {
                        "ok": True,
                        "ingest": ing,
                        "compile": comp,
                        "review": {"page_id": rev["page_id"], "period": rev["period"]},
                        "blog_ideas": {"candidates_count": ideas["candidates_count"], "outlines": len(ideas["outlines"])},
                        "pitfalls": {"total_items": pit["total_items"]},
                        "health_score": lint_rep["health_score"],
                    }
                )
                return

            if path == "/api/actions/generate":
                target = str(body.get("target") or "").strip().lower()
                mode = str(body.get("mode") or "local")
                compiler = WikiCompiler(config, store, san)
                if target == "review":
                    days = int(body.get("days") or 7)
                    res = generate_weekly_review(config, store, days=days, mode=mode, sanitizer=san)
                elif target == "blog-ideas":
                    res = generate_blog_ideas(config, store, mode=mode, sanitizer=san)
                elif target == "pitfalls":
                    domain = body.get("domain") or None
                    res = generate_pitfalls_checklist(config, store, domain=domain, sanitizer=san)
                else:
                    self._send_json(
                        {"error": "Unsupported target. Use 'review', 'blog-ideas', or 'pitfalls'."},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return
                lint_rep = lint_wiki(config, store, san)
                compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
                self._send_json({"ok": True, "target": target, "result": res})
                return

            self._send_json({"error": f"Unknown POST route: {path}"}, HTTPStatus.NOT_FOUND)

    return ThreadingHTTPServer((host, port), WikiRequestHandler)


def run_server(
    config: WikiConfig,
    store: WikiStore,
    sanitizer: Optional[Sanitizer] = None,
    host: str = "127.0.0.1",
    port: int = 8790,
) -> None:  # pragma: no cover - blocking CLI entrypoint
    httpd = create_server(config, store, sanitizer=sanitizer, host=host, port=port)
    print(f"Personal OKF / LLM Wiki Workbench running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down workbench...")
    finally:
        httpd.server_close()
