"""Zero-dependency HTTP API & static Web Workbench server using stdlib ThreadingHTTPServer.

Security & concurrency guarantees:
- Strict `Host` validation (anti-DNS-Rebinding) on all `/api/*` and state-changing requests
- Mandatory Same-Origin (`Origin`, `Sec-Fetch-Site`), `Content-Type: application/json`, and
  custom anti-CSRF header (`X-Wiki-Client: workbench`) on all `POST`/`PUT` endpoints
- Strict `Content-Length`, `days`, `limit`, and `domain` allowlist validation & clamping
- Process-level non-blocking write mutex (`409 Conflict` on concurrent distill/write)
- mtime-aware `lint_wiki()` caching invalidated automatically on writes or disk changes
"""

from __future__ import annotations

import json
import mimetypes
import re
import threading
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from .compiler import WikiCompiler
from .config import WikiConfig
from .frontmatter import (
    AUTO_BLOCK_RE,
    AUTO_END,
    AUTO_START,
    HUMAN_END,
    HUMAN_PLACEHOLDER,
    HUMAN_START,
    atomic_write_text,
    extract_human_notes,
    format_frontmatter,
    update_human_notes_document,
)
from .generators import (
    generate_blog_ideas,
    generate_pitfalls_checklist,
    generate_weekly_review,
)
from .generators.pitfalls_checklist import validate_checklist_domain
from .ingestors import run_all_ingestors
from .ingestors.inbox_ingestor import InboxIngestor
from .linter import lint_wiki
from .llm_client import OptionalLLMClient
from .rag_export import ask_wiki, build_context_pack, build_llms_txt
from .sanitizer import Sanitizer
from .store import WikiStore, utc_now_iso
from .taxonomy import DOMAIN_LABELS


STATIC_DIR = Path(__file__).resolve().parent.parent / "web"
FRONTMATTER_STRIP_RE = re.compile(r"^---\s*\n[\s\S]*?\n---\s*\n?")
MAX_JSON_BODY_BYTES = 1_048_576  # 1 MiB
CSRF_HEADER_NAME = "X-Wiki-Client"
CSRF_HEADER_VALUE = "workbench"
CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)


def _extract_hostname(host_header: str) -> str:
    raw = (host_header or "").strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        return raw[1:end] if end != -1 else ""
    return raw.split(":", 1)[0]


def _strip_frontmatter_and_markers(md: str) -> str:
    body = FRONTMATTER_STRIP_RE.sub("", md or "")
    for marker in (AUTO_START, AUTO_END, HUMAN_START, HUMAN_END, HUMAN_PLACEHOLDER):
        body = body.replace(marker, "")
    return body.strip()


def _extract_auto_body(md: str) -> str:
    body = FRONTMATTER_STRIP_RE.sub("", md or "")
    m = AUTO_BLOCK_RE.search(body)
    if m:
        return m.group(1).strip()
    return _strip_frontmatter_and_markers(md)


def _slugify_inbox_title(title: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", (title or "").strip().lower()).strip("-")
    return (s[:48] or "note").strip("-")


def _parse_int_strict(raw: Any, field: str, default: int, lo: int, hi: int) -> int:
    if raw is None or raw == "":
        return default
    if isinstance(raw, bool):
        raise ValueError(f"Invalid integer for '{field}'")
    try:
        val = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid integer for '{field}'") from exc
    return max(lo, min(hi, val))


def create_server(
    config: WikiConfig,
    store: WikiStore,
    sanitizer: Optional[Sanitizer] = None,
    host: str = "127.0.0.1",
    port: int = 8790,
) -> ThreadingHTTPServer:
    """Create a configured hardened ThreadingHTTPServer instance."""
    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
    allowed_hosts = {"127.0.0.1", "localhost", "::1"}
    if host and host not in ("0.0.0.0", "::"):
        allowed_hosts.add(host.lower())

    write_lock = threading.Lock()
    lint_cache_lock = threading.Lock()
    lint_cache_state: Dict[str, Any] = {"sig": None, "report": None, "gen": 0}

    def _compute_lint_signature() -> Tuple[int, int, int, int, int]:
        vault_count = 0
        max_vault_mtime = 0
        if config.vault_dir.exists():
            for p in config.vault_dir.rglob("*.md"):
                try:
                    st = p.stat()
                except OSError:
                    continue
                vault_count += 1
                if st.st_mtime_ns > max_vault_mtime:
                    max_vault_mtime = st.st_mtime_ns
        db_mtime = config.db_path.stat().st_mtime_ns if config.db_path.exists() else 0
        graph_mtime = config.graph_path.stat().st_mtime_ns if config.graph_path.exists() else 0
        return (vault_count, max_vault_mtime, db_mtime, graph_mtime, int(lint_cache_state["gen"]))

    def _get_cached_lint() -> Dict[str, Any]:
        sig = _compute_lint_signature()
        with lint_cache_lock:
            if lint_cache_state["sig"] == sig and lint_cache_state["report"] is not None:
                return lint_cache_state["report"]
        report = lint_wiki(config, store, san)
        with lint_cache_lock:
            lint_cache_state["sig"] = _compute_lint_signature()
            lint_cache_state["report"] = report
        return report

    def _invalidate_lint_cache() -> None:
        with lint_cache_lock:
            lint_cache_state["gen"] += 1
            lint_cache_state["sig"] = None
            lint_cache_state["report"] = None

    class WikiRequestHandler(BaseHTTPRequestHandler):
        server_version = "PersonalOKFWiki/0.3"

        def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover - quiet logs
            pass

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", CSP_POLICY)

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(raw)

        def _send_text(
            self, text: str, content_type: str = "text/plain; charset=utf-8", status: int = HTTPStatus.OK
        ) -> None:
            raw = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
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
            if resolved.suffix in (".js", ".mjs"):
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
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(content)

        def _check_host(self) -> bool:
            host_hdr = self.headers.get("Host", "")
            hostname = _extract_hostname(host_hdr)
            if hostname not in allowed_hosts:
                self._send_json(
                    {"error": f"Forbidden Host header: {host_hdr!r}"},
                    HTTPStatus.FORBIDDEN,
                )
                return False
            return True

        def _verify_mutation_security(self) -> bool:
            """Enforce Host, Origin, Sec-Fetch-Site, Content-Type, and X-Wiki-Client."""
            if not self._check_host():
                return False

            origin = (self.headers.get("Origin") or "").strip()
            if origin:
                parsed_origin = urlparse(origin)
                o_host = (parsed_origin.hostname or "").lower()
                if parsed_origin.scheme not in ("http", "https") or o_host not in allowed_hosts:
                    self._send_json(
                        {"error": f"Cross-origin request rejected: {origin}"},
                        HTTPStatus.FORBIDDEN,
                    )
                    return False

            sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if sec_fetch_site and sec_fetch_site not in ("same-origin", "same-site", "none"):
                self._send_json(
                    {"error": f"Cross-site fetch rejected: {sec_fetch_site}"},
                    HTTPStatus.FORBIDDEN,
                )
                return False

            client_hdr = (self.headers.get(CSRF_HEADER_NAME) or "").strip()
            if client_hdr != CSRF_HEADER_VALUE:
                self._send_json(
                    {"error": f"Missing or invalid {CSRF_HEADER_NAME} header"},
                    HTTPStatus.FORBIDDEN,
                )
                return False

            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype != "application/json":
                self._send_json(
                    {"error": "Content-Type must be application/json"},
                    HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                )
                return False

            return True

        def _read_json_body(self) -> Tuple[Optional[Dict[str, Any]], bool]:
            raw_len = self.headers.get("Content-Length")
            if raw_len is None or raw_len.strip() == "":
                return {}, True
            try:
                length = int(raw_len.strip())
            except ValueError:
                self._send_json({"error": "Invalid Content-Length header"}, HTTPStatus.BAD_REQUEST)
                return None, False
            if length < 0:
                self._send_json({"error": "Negative Content-Length header"}, HTTPStatus.BAD_REQUEST)
                return None, False
            if length > MAX_JSON_BODY_BYTES:
                self._send_json(
                    {"error": f"Payload too large (max {MAX_JSON_BODY_BYTES} bytes)"},
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                )
                return None, False
            if length == 0:
                return {}, True
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json({"error": "Malformed JSON payload"}, HTTPStatus.BAD_REQUEST)
                return None, False
            if not isinstance(data, dict):
                self._send_json({"error": "JSON body must be an object"}, HTTPStatus.BAD_REQUEST)
                return None, False
            return data, True

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path.startswith("/api/") and not self._check_host():
                return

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
                lint_rep = _get_cached_lint()
                llm_probe = OptionalLLMClient(sanitizer=san, store=store)
                stats["health_score"] = lint_rep["health_score"]
                stats["lint_summary"] = lint_rep["summary"]
                stats["wiki_title"] = config.wiki_title
                stats["llm_configured"] = llm_probe.available
                stats["llm_model"] = llm_probe.model if llm_probe.available else ""
                self._send_json(stats)
                return

            if path in ("/api/llms.txt", "/llms.txt"):
                text = build_llms_txt(config, store)
                fmt = (qs.get("format", [""])[0] or "").strip().lower()
                if fmt == "json":
                    self._send_json({"content": text, "char_count": len(text)})
                else:
                    self._send_text(text, "text/plain; charset=utf-8")
                return

            if path == "/api/export/context-pack":
                pid = (qs.get("page", [""])[0] or "").strip() or None
                dom = (qs.get("domain", [""])[0] or "").strip() or None
                raw_max = qs.get("max_chars", ["16000"])[0]
                try:
                    max_chars = _parse_int_strict(raw_max, "max_chars", default=16000, lo=2000, hi=60000)
                    if dom and dom != "all":
                        dom = validate_checklist_domain(dom)
                    pack = build_context_pack(
                        config, store, page_id=pid, domain=dom, max_chars=max_chars
                    )
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                self._send_json(pack)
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
                        "managed_by": p.get("managed_by", "auto"),
                        "locked": bool(p.get("locked", False)),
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
                page["body_no_frontmatter"] = _strip_frontmatter_and_markers(page["body_markdown"])
                page["auto_markdown"] = _extract_auto_body(page["body_markdown"])
                page["human_notes"] = extract_human_notes(page["body_markdown"])
                self._send_json(page)
                return

            if path == "/api/source":
                sid = (qs.get("id", [""])[0] or "").strip()
                if not sid:
                    self._send_json({"error": "Missing id parameter"}, HTTPStatus.BAD_REQUEST)
                    return
                src = store.get_source(sid)
                if not src:
                    self._send_json({"error": f"Source not found: {sid}"}, HTTPStatus.NOT_FOUND)
                    return
                self._send_json(src)
                return

            if path == "/api/search":
                q = (qs.get("q", [""])[0] or "").strip()
                ptype = qs.get("type", [None])[0]
                raw_limit = qs.get("limit", ["20"])[0]
                try:
                    limit = _parse_int_strict(raw_limit, "limit", default=20, lo=1, hi=50)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                res = store.search(query=q, page_type=ptype, limit=limit)
                self._send_json(res)
                return

            if path == "/api/studio":
                reviews = store.list_wiki_pages(page_type="review")
                drafts = store.list_wiki_pages(page_type="draft")
                checklists = store.list_wiki_pages(page_type="checklist")
                for col in (reviews, drafts, checklists):
                    for item in col:
                        item["body_no_frontmatter"] = _strip_frontmatter_and_markers(
                            item["body_markdown"]
                        )
                        item["human_notes"] = extract_human_notes(item["body_markdown"])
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
                        "domains": DOMAIN_LABELS,
                    }
                )
                return

            if path == "/api/audit":
                stats = store.get_stats()
                lint_rep = _get_cached_lint()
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

            # Static files (HTML, CSS, native ES Modules under /js/*)
            if path in ("/", "/index.html"):
                self._send_file(STATIC_DIR / "index.html")
                return
            rel = path.lstrip("/")
            if rel in ("styles.css", "favicon.ico") or (
                rel.startswith("js/") and rel.endswith(".js") and ".." not in rel
            ):
                self._send_file(STATIC_DIR / rel)
                return

            self._send_json({"error": f"Unknown route: {path}"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if not self._verify_mutation_security():
                return
            parsed = urlparse(self.path)
            path = parsed.path
            body, ok = self._read_json_body()
            if not ok or body is None:
                return

            if path == "/api/actions/distill":
                mode = str(body.get("mode") or "local").strip().lower()
                if mode not in ("local", "llm"):
                    self._send_json({"error": "Invalid mode. Use 'local' or 'llm'."}, HTTPStatus.BAD_REQUEST)
                    return
                try:
                    days = _parse_int_strict(body.get("days"), "days", default=7, lo=1, hi=365)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return

                if not write_lock.acquire(blocking=False):
                    self._send_json(
                        {"error": "Another distillation or write task is already in progress."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    ing = run_all_ingestors(config, store, san)
                    compiler = WikiCompiler(config, store, san)
                    comp = compiler.compile(mode=mode)
                    rev = generate_weekly_review(config, store, days=days, mode=mode, sanitizer=san)
                    ideas = generate_blog_ideas(config, store, mode=mode, sanitizer=san)
                    pit = generate_pitfalls_checklist(config, store, sanitizer=san)
                    lint_rep = lint_wiki(config, store, san)
                    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
                    store.add_audit_log(
                        event_type="distill",
                        summary=(
                            f"Full distillation completed (mode={mode}, days={days}): "
                            f"{comp['concepts']} concepts, {comp['patterns']} patterns, "
                            f"{comp['decisions']} decisions, final health={lint_rep['health_score']}/100."
                        ),
                        payload={"health_score": lint_rep["health_score"], "mode": mode, "days": days},
                    )
                    _invalidate_lint_cache()
                    self._send_json(
                        {
                            "ok": True,
                            "ingest": ing,
                            "compile": comp,
                            "review": {"page_id": rev["page_id"], "period": rev["period"]},
                            "blog_ideas": {
                                "candidates_count": ideas["candidates_count"],
                                "outlines": len(ideas["outlines"]),
                            },
                            "pitfalls": {"total_items": pit["total_items"]},
                            "health_score": lint_rep["health_score"],
                        }
                    )
                finally:
                    write_lock.release()
                return

            if path == "/api/actions/lint":
                if not write_lock.acquire(blocking=False):
                    self._send_json(
                        {"error": "Another write task is already in progress."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    _invalidate_lint_cache()
                    compiler = WikiCompiler(config, store, san)
                    lint_rep = lint_wiki(config, store, san)
                    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
                    lint_rep = lint_wiki(config, store, san)
                    store.add_audit_log(
                        event_type="lint",
                        summary=(
                            f"Manual Wiki Lint completed: health={lint_rep['health_score']}/100 "
                            f"(broken={lint_rep['summary']['broken_links']}, "
                            f"leaks={lint_rep['summary']['sanitization_leaks']}, "
                            f"issues={lint_rep['summary']['total_issues']})."
                        ),
                        payload={"health_score": lint_rep["health_score"], "summary": lint_rep["summary"]},
                    )
                    _invalidate_lint_cache()
                    self._send_json({"ok": True, "lint": lint_rep})
                finally:
                    write_lock.release()
                return

            if path == "/api/ask":
                question = str(body.get("question") or "").strip()
                mode = str(body.get("mode") or "local").strip().lower()
                if mode not in ("local", "llm"):
                    self._send_json({"error": "Invalid mode. Use 'local' or 'llm'."}, HTTPStatus.BAD_REQUEST)
                    return
                if not question:
                    self._send_json({"error": "Missing 'question'."}, HTTPStatus.BAD_REQUEST)
                    return
                if len(question) > 600:
                    self._send_json({"error": "Question too long (max 600 chars)."}, HTTPStatus.BAD_REQUEST)
                    return
                try:
                    res = ask_wiki(config, store, question, sanitizer=san, mode=mode)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                self._send_json(res)
                return

            if path == "/api/actions/generate":
                target = str(body.get("target") or "").strip().lower()
                mode = str(body.get("mode") or "local").strip().lower()
                if mode not in ("local", "llm"):
                    self._send_json({"error": "Invalid mode. Use 'local' or 'llm'."}, HTTPStatus.BAD_REQUEST)
                    return
                if target not in ("review", "blog-ideas", "pitfalls"):
                    self._send_json(
                        {"error": "Unsupported target. Use 'review', 'blog-ideas', or 'pitfalls'."},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return

                # Validate parameters BEFORE acquiring write lock
                days = 7
                domain: Optional[str] = None
                if target == "review":
                    try:
                        days = _parse_int_strict(body.get("days"), "days", default=7, lo=1, hi=365)
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                        return
                elif target == "pitfalls":
                    try:
                        domain = validate_checklist_domain(body.get("domain"))
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                        return

                if not write_lock.acquire(blocking=False):
                    self._send_json(
                        {"error": "Another distillation or write task is already in progress."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    compiler = WikiCompiler(config, store, san)
                    if target == "review":
                        res = generate_weekly_review(config, store, days=days, mode=mode, sanitizer=san)
                    elif target == "blog-ideas":
                        res = generate_blog_ideas(config, store, mode=mode, sanitizer=san)
                    else:
                        res = generate_pitfalls_checklist(config, store, domain=domain, sanitizer=san)
                    lint_rep = lint_wiki(config, store, san)
                    compiler.write_index_md(lint_rep, lint_rep["checked_at"][:10])
                    _invalidate_lint_cache()
                    self._send_json({"ok": True, "target": target, "result": res})
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                finally:
                    write_lock.release()
                return

            if path == "/api/inbox":
                title = str(body.get("title") or "").strip()
                note_body = str(body.get("body") or "").strip()
                note_type = str(body.get("type") or "note").strip().lower()
                raw_domain = body.get("domain")
                raw_tags = body.get("tags") or []
                if not title or not note_body:
                    self._send_json(
                        {"error": "Both 'title' and 'body' are required."},
                        HTTPStatus.BAD_REQUEST,
                    )
                    return
                if note_type not in ("note", "reflection", "reading", "idea"):
                    note_type = "note"
                clean_domain: Optional[str] = None
                if raw_domain:
                    try:
                        clean_domain = validate_checklist_domain(str(raw_domain))
                    except ValueError as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                        return
                if isinstance(raw_tags, str):
                    tags_list = [t.strip() for t in re.split(r"[,，]+", raw_tags) if t.strip()]
                elif isinstance(raw_tags, list):
                    tags_list = [str(t).strip() for t in raw_tags if str(t).strip()]
                else:
                    tags_list = []

                if not write_lock.acquire(blocking=False):
                    self._send_json(
                        {"error": "Another write task is already in progress."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    today_iso = date.today().isoformat()
                    clean_title = san.sanitize_text(title).text
                    clean_body = san.sanitize_text(note_body).text
                    clean_tags, _ = san.sanitize_list(tags_list)
                    slug = _slugify_inbox_title(clean_title)
                    inbox_root = config.inbox_dir.resolve()
                    inbox_root.mkdir(parents=True, exist_ok=True)
                    filename = f"{today_iso}-{slug}.md"
                    out_file = (inbox_root / filename).resolve()
                    suffix = 2
                    while out_file.exists():
                        filename = f"{today_iso}-{slug}-{suffix}.md"
                        out_file = (inbox_root / filename).resolve()
                        suffix += 1
                    if not out_file.is_relative_to(inbox_root):
                        self._send_json({"error": "Invalid inbox filename"}, HTTPStatus.BAD_REQUEST)
                        return

                    fm_meta: Dict[str, Any] = {
                        "title": clean_title,
                        "date": today_iso,
                        "type": note_type,
                        "tags": clean_tags,
                    }
                    if clean_domain:
                        fm_meta["domain"] = clean_domain
                    content = f"{format_frontmatter(fm_meta)}\n\n# {clean_title}\n\n{clean_body}\n"
                    atomic_write_text(out_file, content)

                    ing_stats = InboxIngestor(store, san).ingest(config.inbox_dir)
                    source_id = f"inbox:{Path(filename).stem}"
                    store.add_audit_log(
                        event_type="inbox_create",
                        summary=f"Created inbox note '{clean_title}' -> inbox/{filename}",
                        payload={"filename": filename, "source_id": source_id},
                    )
                    _invalidate_lint_cache()
                    self._send_json(
                        {
                            "ok": True,
                            "filename": filename,
                            "source_id": source_id,
                            "ingest": ing_stats.to_dict(),
                        },
                        HTTPStatus.CREATED,
                    )
                finally:
                    write_lock.release()
                return

            self._send_json({"error": f"Unknown POST route: {path}"}, HTTPStatus.NOT_FOUND)

        def do_PUT(self) -> None:
            if not self._verify_mutation_security():
                return
            parsed = urlparse(self.path)
            path = parsed.path
            body, ok = self._read_json_body()
            if not ok or body is None:
                return

            if path == "/api/page/notes":
                page_id = str(body.get("page_id") or "").strip()
                notes = str(body.get("notes") if body.get("notes") is not None else "")
                if not page_id:
                    self._send_json({"error": "Missing 'page_id'."}, HTTPStatus.BAD_REQUEST)
                    return

                if not write_lock.acquire(blocking=False):
                    self._send_json(
                        {"error": "Another write task is already in progress."},
                        HTTPStatus.CONFLICT,
                    )
                    return
                try:
                    page = store.get_wiki_page(page_id)
                    if not page:
                        self._send_json({"error": f"Page not found: {page_id}"}, HTTPStatus.NOT_FOUND)
                        return
                    vault_root = config.vault_dir.resolve()
                    target_file = (vault_root / page["file_path"]).resolve()
                    if not target_file.is_relative_to(vault_root):
                        self._send_json({"error": "Invalid page path"}, HTTPStatus.FORBIDDEN)
                        return

                    existing_md = (
                        target_file.read_text(encoding="utf-8")
                        if target_file.exists()
                        else page["body_markdown"]
                    )
                    sanitized_notes = san.sanitize_text(notes).text
                    updated_md, managed_by = update_human_notes_document(existing_md, sanitized_notes)
                    atomic_write_text(target_file, updated_md)

                    updated_record = dict(page)
                    updated_record["body_markdown"] = updated_md
                    updated_record["managed_by"] = managed_by
                    store.upsert_wiki_page(updated_record, outgoing_links=None)
                    store.add_audit_log(
                        event_type="human_notes_update",
                        summary=f"Updated HUMAN notes for {page['page_id']} (managed_by={managed_by}).",
                        payload={"page_id": page["page_id"], "managed_by": managed_by},
                    )
                    _invalidate_lint_cache()

                    refreshed = store.get_wiki_page(page["page_id"]) or updated_record
                    refreshed["body_no_frontmatter"] = _strip_frontmatter_and_markers(
                        refreshed["body_markdown"]
                    )
                    refreshed["auto_markdown"] = _extract_auto_body(refreshed["body_markdown"])
                    refreshed["human_notes"] = extract_human_notes(refreshed["body_markdown"])
                    self._send_json({"ok": True, "page": refreshed})
                finally:
                    write_lock.release()
                return

            self._send_json({"error": f"Unknown PUT route: {path}"}, HTTPStatus.NOT_FOUND)

    httpd = ThreadingHTTPServer((host, port), WikiRequestHandler)
    httpd._write_lock = write_lock  # type: ignore[attr-defined]  # exposed for deterministic concurrency tests
    return httpd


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
