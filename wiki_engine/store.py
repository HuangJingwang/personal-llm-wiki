"""SQLite + FTS5 Knowledge Store for Personal OKF / LLM Wiki.

Features:
- Managed connection context (`_session()`) with explicit close, `timeout=30.0`,
  `PRAGMA busy_timeout = 30000`, and `PRAGMA foreign_keys = ON`
- Content-hash incremental tracking (`sources` table) + single-transaction batch upsert
- Bilingual CJK + English FTS5 indexing with technical symbol splitting
  (`json_schema`, `z-index`, `anti-bypass`, `write-once`) and strict-AND -> OR fallback
- O(log N) rowid-indexed FTS5 deletion via `wiki_fts_map` / `sources_fts_map`
- Persistent `llm_cache` table to avoid redundant LLM calls
- First-class tracking of compiled Wiki pages (`managed_by`, `locked`), links, and audits
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple


CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
ASCII_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./+-]*")
TECH_SEP_RE = re.compile(r"[-_/.+]+")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_search_tokens(text: str) -> str:
    """Produce FTS5-friendly tokens supporting CJK substrings and technical symbol terms."""
    if not text:
        return ""
    tokens: List[str] = []
    for match in ASCII_WORD_RE.finditer(text):
        word = match.group(0).lower()
        tokens.append(word)
        if TECH_SEP_RE.search(word):
            parts = [re.sub(r"[^a-z0-9]", "", p) for p in TECH_SEP_RE.split(word)]
            parts = [p for p in parts if p]
            for part in parts:
                tokens.append(part)
            joined = "".join(parts)
            if len(joined) >= 2 and joined != word:
                tokens.append(joined)

    # Generate CJK unigrams + bigrams so any Chinese phrase matches in FTS5
    for match in CJK_RUN_RE.finditer(text):
        run = match.group(0)
        n = len(run)
        if n == 1:
            tokens.append(run)
            continue
        for i in range(n):
            tokens.append(run[i])
            if i + 1 < n:
                tokens.append(run[i : i + 2])
    return " ".join(tokens)


def build_fts_query(raw_query: str, operator: str = "AND") -> str:
    """Convert a user search string into a safe FTS5 MATCH query.

    Splits technical hyphen/underscore/slash/dot tokens (`json_schema`, `z-index`,
    `anti-bypass`, `write-once`) into sub-terms so FTS5 `unicode61` matches them cleanly.
    """
    raw_query = (raw_query or "").strip()
    if not raw_query:
        return ""
    op = "OR" if operator.upper() == "OR" else "AND"
    terms: List[str] = []

    for match in ASCII_WORD_RE.finditer(raw_query):
        token = match.group(0).lower()
        parts = [re.sub(r"[^a-z0-9]", "", p) for p in TECH_SEP_RE.split(token)]
        parts = [p for p in parts if p]
        if len(parts) > 1:
            for p in parts:
                if len(p) == 1:
                    terms.append(f'"{p}"')
                else:
                    terms.append(f'"{p}"*')
        elif len(parts) == 1:
            p = parts[0]
            if len(p) == 1:
                terms.append(f'"{p}"')
            else:
                terms.append(f'"{p}"*')

    for match in CJK_RUN_RE.finditer(raw_query):
        run = match.group(0)
        if len(run) == 1:
            terms.append(f'"{run}"')
        else:
            bigrams = [f'"{run[i : i + 2]}"' for i in range(len(run) - 1)]
            terms.extend(bigrams)

    if not terms:
        return ""

    seen = set()
    uniq: List[str] = []
    for t in terms:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return f" {op} ".join(uniq[:16])


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY,
    ingestor TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    title TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    published_at TEXT DEFAULT '',
    updated_at TEXT DEFAULT '',
    domain TEXT DEFAULT 'general',
    tags_json TEXT DEFAULT '[]',
    summary TEXT DEFAULT '',
    body_markdown TEXT NOT NULL,
    metadata_json TEXT DEFAULT '{}',
    content_hash TEXT NOT NULL,
    sanitized_redactions INTEGER DEFAULT 0,
    redactions_json TEXT DEFAULT '{}',
    last_ingested_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sources_ingestor ON sources(ingestor);
CREATE INDEX IF NOT EXISTS idx_sources_kind ON sources(source_kind);
CREATE INDEX IF NOT EXISTS idx_sources_published ON sources(published_at);

CREATE TABLE IF NOT EXISTS wiki_pages (
    page_id TEXT PRIMARY KEY,
    page_type TEXT NOT NULL,
    slug TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    domain TEXT DEFAULT 'general',
    tags_json TEXT DEFAULT '[]',
    status TEXT DEFAULT 'active',
    confidence TEXT DEFAULT 'high',
    managed_by TEXT DEFAULT 'auto',
    locked INTEGER DEFAULT 0,
    file_path TEXT NOT NULL,
    body_markdown TEXT NOT NULL,
    provenance_json TEXT DEFAULT '[]',
    links_json TEXT DEFAULT '[]',
    sources_count INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    last_verified TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pages_type ON wiki_pages(page_type);
CREATE INDEX IF NOT EXISTS idx_pages_domain ON wiki_pages(domain);

CREATE TABLE IF NOT EXISTS wiki_links (
    source_page_id TEXT NOT NULL,
    target_page_id TEXT NOT NULL,
    relation TEXT DEFAULT 'relates_to',
    weight REAL DEFAULT 1.0,
    PRIMARY KEY (source_page_id, target_page_id, relation)
);

CREATE INDEX IF NOT EXISTS idx_links_target ON wiki_links(target_page_id);

CREATE VIRTUAL TABLE IF NOT EXISTS wiki_fts USING fts5(
    page_id UNINDEXED,
    page_type UNINDEXED,
    title,
    description,
    tags_text,
    search_tokens,
    tokenize='unicode61'
);

CREATE TABLE IF NOT EXISTS wiki_fts_map (
    page_id TEXT PRIMARY KEY,
    fts_rowid INTEGER NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS sources_fts USING fts5(
    source_id UNINDEXED,
    source_kind UNINDEXED,
    title,
    summary,
    search_tokens,
    tokenize='unicode61'
);

CREATE TABLE IF NOT EXISTS sources_fts_map (
    source_id TEXT PRIMARY KEY,
    fts_rowid INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_cache (
    cache_key TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    response_text TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingest_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    action TEXT NOT NULL,
    mode TEXT DEFAULT 'local',
    ingested_count INTEGER DEFAULT 0,
    skipped_count INTEGER DEFAULT 0,
    updated_count INTEGER DEFAULT 0,
    total_redactions INTEGER DEFAULT 0,
    redactions_json TEXT DEFAULT '{}',
    details_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT DEFAULT '{}'
);
"""


class WikiStore:
    """SQLite + FTS5 persistence layer for sources, wiki pages, links, LLM cache, and audits."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        """Legacy helper for callers expecting a connection; prefer `_session()`."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._session() as conn:
            conn.executescript(SCHEMA_SQL)
            # Idempotent schema migrations for pre-existing databases
            cols = {r[1] for r in conn.execute("PRAGMA table_info(wiki_pages)").fetchall()}
            if "managed_by" not in cols:
                conn.execute("ALTER TABLE wiki_pages ADD COLUMN managed_by TEXT DEFAULT 'auto'")
            if "locked" not in cols:
                conn.execute("ALTER TABLE wiki_pages ADD COLUMN locked INTEGER DEFAULT 0")

    # --- Internal O(log N) FTS5 deletion helpers ---

    @staticmethod
    def _delete_source_fts_conn(conn: sqlite3.Connection, source_id: str) -> None:
        row = conn.execute(
            "SELECT fts_rowid FROM sources_fts_map WHERE source_id = ?", (source_id,)
        ).fetchone()
        if row is not None:
            conn.execute("DELETE FROM sources_fts WHERE rowid = ?", (int(row["fts_rowid"]),))
            conn.execute("DELETE FROM sources_fts_map WHERE source_id = ?", (source_id,))
        else:
            conn.execute("DELETE FROM sources_fts WHERE source_id = ?", (source_id,))

    @staticmethod
    def _delete_wiki_fts_conn(conn: sqlite3.Connection, page_id: str) -> None:
        row = conn.execute(
            "SELECT fts_rowid FROM wiki_fts_map WHERE page_id = ?", (page_id,)
        ).fetchone()
        if row is not None:
            conn.execute("DELETE FROM wiki_fts WHERE rowid = ?", (int(row["fts_rowid"]),))
            conn.execute("DELETE FROM wiki_fts_map WHERE page_id = ?", (page_id,))
        else:
            conn.execute("DELETE FROM wiki_fts WHERE page_id = ?", (page_id,))

    # --- Sources (Incremental Content-Hash Tracking) ---

    def get_source_hash(self, source_id: str) -> Optional[str]:
        with self._session() as conn:
            row = conn.execute(
                "SELECT content_hash FROM sources WHERE source_id = ?", (source_id,)
            ).fetchone()
            return str(row["content_hash"]) if row else None

    def _upsert_source_conn(self, conn: sqlite3.Connection, record: Dict[str, Any]) -> str:
        source_id = record["source_id"]
        new_hash = record["content_hash"]
        row = conn.execute(
            "SELECT content_hash FROM sources WHERE source_id = ?", (source_id,)
        ).fetchone()
        existing_hash = str(row["content_hash"]) if row else None
        if existing_hash == new_hash:
            return "skipped"

        now = utc_now_iso()
        tags = record.get("tags") or []
        metadata = record.get("metadata") or {}
        redactions_map = record.get("redactions_map") or {}
        title = record.get("title", "")
        summary = record.get("summary", "")
        body = record.get("body_markdown", "")
        search_tokens = build_search_tokens(
            f"{title}\n{summary}\n{' '.join(tags)}\n{body[:12000]}"
        )

        conn.execute(
            """
            INSERT INTO sources (
                source_id, ingestor, source_kind, title, source_ref,
                published_at, updated_at, domain, tags_json, summary,
                body_markdown, metadata_json, content_hash,
                sanitized_redactions, redactions_json, last_ingested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
                ingestor=excluded.ingestor,
                source_kind=excluded.source_kind,
                title=excluded.title,
                source_ref=excluded.source_ref,
                published_at=excluded.published_at,
                updated_at=excluded.updated_at,
                domain=excluded.domain,
                tags_json=excluded.tags_json,
                summary=excluded.summary,
                body_markdown=excluded.body_markdown,
                metadata_json=excluded.metadata_json,
                content_hash=excluded.content_hash,
                sanitized_redactions=excluded.sanitized_redactions,
                redactions_json=excluded.redactions_json,
                last_ingested_at=excluded.last_ingested_at
            """,
            (
                source_id,
                record.get("ingestor", "unknown"),
                record.get("source_kind", "document"),
                title,
                record.get("source_ref", ""),
                record.get("published_at", ""),
                record.get("updated_at", record.get("published_at", "")),
                record.get("domain", "general"),
                json.dumps(tags, ensure_ascii=False),
                summary,
                body,
                json.dumps(metadata, ensure_ascii=False),
                new_hash,
                int(record.get("sanitized_redactions", 0)),
                json.dumps(redactions_map, ensure_ascii=False),
                now,
            ),
        )
        self._delete_source_fts_conn(conn, source_id)
        cur = conn.execute(
            """
            INSERT INTO sources_fts (source_id, source_kind, title, summary, search_tokens)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source_id, record.get("source_kind", "document"), title, summary, search_tokens),
        )
        conn.execute(
            "INSERT OR REPLACE INTO sources_fts_map (source_id, fts_rowid) VALUES (?, ?)",
            (source_id, int(cur.lastrowid)),
        )
        return "updated" if existing_hash is not None else "inserted"

    def upsert_source(self, record: Dict[str, Any]) -> str:
        """Insert or update a sanitized source record ('inserted', 'updated', 'skipped')."""
        with self._session() as conn:
            return self._upsert_source_conn(conn, record)

    def upsert_sources_batch(self, records: Iterable[Dict[str, Any]]) -> List[str]:
        """Batch-upsert sanitized source records inside a single SQLite transaction."""
        statuses: List[str] = []
        with self._session() as conn:
            for rec in records:
                statuses.append(self._upsert_source_conn(conn, rec))
        return statuses

    def list_sources(
        self,
        ingestor: Optional[str] = None,
        source_kind: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM sources WHERE 1=1"
        params: List[Any] = []
        if ingestor:
            sql += " AND ingestor = ?"
            params.append(ingestor)
        if source_kind:
            sql += " AND source_kind = ?"
            params.append(source_kind)
        sql += " ORDER BY COALESCE(NULLIF(published_at, ''), updated_at, last_ingested_at) DESC, source_id ASC"
        with self._session() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._decode_source_row(r) for r in rows]

    def get_source(self, source_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as conn:
            row = conn.execute(
                "SELECT * FROM sources WHERE source_id = ?", (source_id,)
            ).fetchone()
        return self._decode_source_row(row) if row else None

    @staticmethod
    def _decode_source_row(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "source_id": row["source_id"],
            "ingestor": row["ingestor"],
            "source_kind": row["source_kind"],
            "title": row["title"],
            "source_ref": row["source_ref"],
            "published_at": row["published_at"],
            "updated_at": row["updated_at"],
            "domain": row["domain"],
            "tags": json.loads(row["tags_json"] or "[]"),
            "summary": row["summary"],
            "body_markdown": row["body_markdown"],
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "content_hash": row["content_hash"],
            "sanitized_redactions": row["sanitized_redactions"],
            "redactions_map": json.loads(row["redactions_json"] or "{}"),
            "last_ingested_at": row["last_ingested_at"],
        }

    # --- Compiled Wiki Pages & Bidirectional Links ---

    def replace_wiki_pages_by_types(
        self, page_types: Iterable[str], pages: List[Dict[str, Any]], links: List[Dict[str, Any]]
    ) -> None:
        """Atomically replace compiled pages of specified types and refresh FTS5 & links."""
        types_list = list(page_types)
        with self._session() as conn:
            if types_list:
                placeholders = ",".join("?" for _ in types_list)
                old_ids = [
                    r["page_id"]
                    for r in conn.execute(
                        f"SELECT page_id FROM wiki_pages WHERE page_type IN ({placeholders})",
                        types_list,
                    ).fetchall()
                ]
                if old_ids:
                    id_placeholders = ",".join("?" for _ in old_ids)
                    mapped_rows = conn.execute(
                        f"SELECT page_id, fts_rowid FROM wiki_fts_map WHERE page_id IN ({id_placeholders})",
                        old_ids,
                    ).fetchall()
                    mapped_ids = {r["page_id"] for r in mapped_rows}
                    for r in mapped_rows:
                        conn.execute("DELETE FROM wiki_fts WHERE rowid = ?", (int(r["fts_rowid"]),))
                    conn.execute(
                        f"DELETE FROM wiki_fts_map WHERE page_id IN ({id_placeholders})",
                        old_ids,
                    )
                    # Fallback for legacy unmapped FTS rows only
                    for pid in old_ids:
                        if pid not in mapped_ids:
                            conn.execute("DELETE FROM wiki_fts WHERE page_id = ?", (pid,))
                    conn.execute(
                        f"DELETE FROM wiki_links WHERE source_page_id IN ({id_placeholders})",
                        old_ids,
                    )
                conn.execute(
                    f"DELETE FROM wiki_pages WHERE page_type IN ({placeholders})",
                    types_list,
                )

            for p in pages:
                self._delete_wiki_fts_conn(conn, p["page_id"])
                self._insert_wiki_page_conn(conn, p)

            for lk in links:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO wiki_links (source_page_id, target_page_id, relation, weight)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        lk["source_page_id"],
                        lk["target_page_id"],
                        lk.get("relation", "relates_to"),
                        float(lk.get("weight", 1.0)),
                    ),
                )

    def upsert_wiki_page(
        self, page: Dict[str, Any], outgoing_links: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Upsert a single compiled wiki page (e.g. review, draft, checklist, edited notes)."""
        with self._session() as conn:
            self._delete_wiki_fts_conn(conn, page["page_id"])
            self._insert_wiki_page_conn(conn, page)
            if outgoing_links is not None:
                conn.execute(
                    "DELETE FROM wiki_links WHERE source_page_id = ?", (page["page_id"],)
                )
                for lk in outgoing_links:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO wiki_links (source_page_id, target_page_id, relation, weight)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            page["page_id"],
                            lk["target_page_id"],
                            lk.get("relation", "references"),
                            float(lk.get("weight", 1.0)),
                        ),
                    )

    @staticmethod
    def _insert_wiki_page_conn(conn: sqlite3.Connection, p: Dict[str, Any]) -> None:
        tags = p.get("tags") or []
        provenance = p.get("provenance") or []
        links = p.get("links") or []
        title = p.get("title", "")
        desc = p.get("description", "")
        body = p.get("body_markdown", "")
        tags_text = " ".join(tags)
        tokens = build_search_tokens(f"{title}\n{desc}\n{tags_text}\n{body}")

        conn.execute(
            """
            INSERT OR REPLACE INTO wiki_pages (
                page_id, page_type, slug, title, description, domain,
                tags_json, status, confidence, managed_by, locked, file_path, body_markdown,
                provenance_json, links_json, sources_count, updated_at, last_verified
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p["page_id"],
                p["page_type"],
                p["slug"],
                title,
                desc,
                p.get("domain", "general"),
                json.dumps(tags, ensure_ascii=False),
                p.get("status", "active"),
                p.get("confidence", "high"),
                p.get("managed_by", "auto"),
                1 if p.get("locked") else 0,
                p["file_path"],
                body,
                json.dumps(provenance, ensure_ascii=False),
                json.dumps(links, ensure_ascii=False),
                int(p.get("sources_count", len(provenance))),
                p.get("updated_at", utc_now_iso()[:10]),
                p.get("last_verified", utc_now_iso()[:10]),
            ),
        )
        cur = conn.execute(
            """
            INSERT INTO wiki_fts (page_id, page_type, title, description, tags_text, search_tokens)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (p["page_id"], p["page_type"], title, desc, tags_text, tokens),
        )
        conn.execute(
            "INSERT OR REPLACE INTO wiki_fts_map (page_id, fts_rowid) VALUES (?, ?)",
            (p["page_id"], int(cur.lastrowid)),
        )

    def list_wiki_pages(
        self,
        page_type: Optional[str] = None,
        domain: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM wiki_pages WHERE 1=1"
        params: List[Any] = []
        if page_type:
            sql += " AND page_type = ?"
            params.append(page_type)
        if domain:
            sql += " AND domain = ?"
            params.append(domain)
        sql += " ORDER BY page_type ASC, sources_count DESC, updated_at DESC, page_id ASC"
        with self._session() as conn:
            rows = conn.execute(sql, params).fetchall()
        pages = [self._decode_page_row(r) for r in rows]
        if tag:
            tl = tag.lower()
            pages = [p for p in pages if any(tl in t.lower() for t in p["tags"])]
        return pages

    def list_wiki_links(self) -> List[Dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT source_page_id, target_page_id, relation, weight FROM wiki_links"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_wiki_page(self, page_id: str) -> Optional[Dict[str, Any]]:
        with self._session() as conn:
            row = conn.execute(
                "SELECT * FROM wiki_pages WHERE page_id = ?", (page_id,)
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT * FROM wiki_pages WHERE slug = ? LIMIT 1", (page_id,)
                ).fetchone()
            if not row:
                return None
            page = self._decode_page_row(row)
            backlink_rows = conn.execute(
                """
                SELECT l.source_page_id, l.relation, l.weight, p.title, p.page_type, p.domain
                FROM wiki_links l
                JOIN wiki_pages p ON p.page_id = l.source_page_id
                WHERE l.target_page_id = ?
                ORDER BY l.weight DESC, p.title ASC
                """,
                (page["page_id"],),
            ).fetchall()
            outgoing_rows = conn.execute(
                """
                SELECT l.target_page_id, l.relation, l.weight, p.title, p.page_type, p.domain
                FROM wiki_links l
                LEFT JOIN wiki_pages p ON p.page_id = l.target_page_id
                WHERE l.source_page_id = ?
                ORDER BY l.weight DESC, l.target_page_id ASC
                """,
                (page["page_id"],),
            ).fetchall()
        page["backlinks"] = [dict(r) for r in backlink_rows]
        page["outgoing"] = [dict(r) for r in outgoing_rows]
        return page

    @staticmethod
    def _decode_page_row(row: sqlite3.Row) -> Dict[str, Any]:
        keys = row.keys()
        return {
            "page_id": row["page_id"],
            "page_type": row["page_type"],
            "slug": row["slug"],
            "title": row["title"],
            "description": row["description"],
            "domain": row["domain"],
            "tags": json.loads(row["tags_json"] or "[]"),
            "status": row["status"],
            "confidence": row["confidence"],
            "managed_by": row["managed_by"] if "managed_by" in keys else "auto",
            "locked": bool(row["locked"]) if "locked" in keys else False,
            "file_path": row["file_path"],
            "body_markdown": row["body_markdown"],
            "provenance": json.loads(row["provenance_json"] or "[]"),
            "links": json.loads(row["links_json"] or "[]"),
            "sources_count": row["sources_count"],
            "updated_at": row["updated_at"],
            "last_verified": row["last_verified"],
        }

    # --- Hybrid Search: SQLite FTS5 BM25 + HippoRAG Personalized PageRank (PPR) + RRF (k=60) ---

    @staticmethod
    def _extract_match_terms(raw_query: str) -> List[str]:
        terms: List[str] = []
        seen = set()
        for m in ASCII_WORD_RE.finditer(raw_query or ""):
            w = m.group(0).lower()
            for cand in [w] + [re.sub(r"[^a-z0-9]", "", p) for p in TECH_SEP_RE.split(w)]:
                if len(cand) >= 2 and cand not in seen:
                    seen.add(cand)
                    terms.append(cand)
        for m in CJK_RUN_RE.finditer(raw_query or ""):
            run = m.group(0)
            if run not in seen:
                seen.add(run)
                terms.append(run)
            if len(run) >= 2:
                for i in range(len(run) - 1):
                    bg = run[i : i + 2]
                    if bg not in seen:
                        seen.add(bg)
                        terms.append(bg)
        return terms[:12]

    @staticmethod
    def _run_personalized_pagerank(
        conn: sqlite3.Connection,
        seed_weights: Dict[str, float],
        alpha: float = 0.5,
        iterations: int = 12,
    ) -> Tuple[Dict[str, float], Dict[str, List[str]]]:
        """HippoRAG-inspired Personalized PageRank (PPR) over bidirectional wiki_links."""
        if not seed_weights:
            return {}, {}
        rows = conn.execute(
            "SELECT source_page_id, target_page_id, weight FROM wiki_links"
        ).fetchall()
        if not rows:
            return {}, {}

        adj: Dict[str, List[Tuple[str, float]]] = {}
        nodes: set = set(seed_weights.keys())
        for r in rows:
            s = r["source_page_id"]
            t = r["target_page_id"]
            w = max(0.1, float(r["weight"] or 1.0))
            if s == t:
                continue
            nodes.add(s)
            nodes.add(t)
            adj.setdefault(s, []).append((t, w))
            adj.setdefault(t, []).append((s, w))

        total_seed = sum(max(0.01, v) for v in seed_weights.values())
        teleport = {pid: max(0.01, v) / total_seed for pid, v in seed_weights.items()}
        scores = {n: teleport.get(n, 0.0) for n in nodes}

        out_sum = {n: sum(w for _, w in adj.get(n, [])) for n in nodes}

        for _ in range(iterations):
            next_scores = {n: alpha * teleport.get(n, 0.0) for n in nodes}
            for u, nbrs in adj.items():
                su = scores.get(u, 0.0)
                if su <= 0.0:
                    continue
                denom = out_sum.get(u, 0.0)
                if denom <= 0.0:
                    continue
                share = (1.0 - alpha) * su / denom
                for v, w in nbrs:
                    next_scores[v] = next_scores.get(v, 0.0) + share * w
            scores = next_scores

        # Track which seed nodes connect to each non-seed neighbor (1-hop explanation)
        seed_set = set(seed_weights.keys())
        via_seeds: Dict[str, List[str]] = {}
        for s in seed_set:
            for nbr, _ in adj.get(s, []):
                if nbr not in seed_set:
                    via_seeds.setdefault(nbr, [])
                    if s not in via_seeds[nbr]:
                        via_seeds[nbr].append(s)

        return scores, via_seeds

    def search(
        self,
        query: str,
        page_type: Optional[str] = None,
        limit: int = 20,
        include_sources: bool = True,
    ) -> Dict[str, Any]:
        """Hybrid SQLite FTS5 BM25 + HippoRAG Personalized PageRank (PPR) + RRF search."""
        q = (query or "").strip()
        if not q:
            return {
                "query": q,
                "match_mode": "empty",
                "match_terms": [],
                "wiki_hits": [],
                "graph_related": [],
                "source_hits": [],
            }

        fts_and = build_fts_query(q, operator="AND")
        fts_or = build_fts_query(q, operator="OR")
        match_terms = self._extract_match_terms(q)
        wiki_hits: List[Dict[str, Any]] = []
        graph_related: List[Dict[str, Any]] = []
        source_hits: List[Dict[str, Any]] = []
        match_mode = "fts_and"

        def _query_wiki_fts(conn: sqlite3.Connection, expr: str) -> List[sqlite3.Row]:
            if not expr:
                return []
            sql = """
                SELECT p.page_id, p.page_type, p.slug, p.title, p.description,
                       p.domain, p.tags_json, p.status, p.confidence, p.sources_count,
                       p.updated_at, p.body_markdown, bm25(wiki_fts) AS rank
                FROM wiki_fts
                JOIN wiki_pages p ON p.page_id = wiki_fts.page_id
                WHERE wiki_fts MATCH ?
            """
            params: List[Any] = [expr]
            if page_type:
                sql += " AND p.page_type = ?"
                params.append(page_type)
            sql += " ORDER BY rank ASC LIMIT ?"
            params.append(limit)
            try:
                return conn.execute(sql, params).fetchall()
            except sqlite3.OperationalError:
                return []

        def _query_sources_fts(conn: sqlite3.Connection, expr: str) -> List[sqlite3.Row]:
            if not expr:
                return []
            try:
                return conn.execute(
                    """
                    SELECT s.source_id, s.source_kind, s.ingestor, s.title, s.summary,
                           s.published_at, s.domain, s.tags_json, s.body_markdown,
                           bm25(sources_fts) AS rank
                    FROM sources_fts
                    JOIN sources s ON s.source_id = sources_fts.source_id
                    WHERE sources_fts MATCH ?
                    ORDER BY rank ASC
                    LIMIT ?
                    """,
                    (expr, min(limit, 12)),
                ).fetchall()
            except sqlite3.OperationalError:
                return []

        with self._session() as conn:
            rows = _query_wiki_fts(conn, fts_and)
            if not rows and fts_or and fts_or != fts_and:
                rows = _query_wiki_fts(conn, fts_or)
                if rows:
                    match_mode = "fts_or_fallback"

            for r in rows:
                wiki_hits.append(
                    {
                        "page_id": r["page_id"],
                        "page_type": r["page_type"],
                        "slug": r["slug"],
                        "title": r["title"],
                        "description": r["description"],
                        "domain": r["domain"],
                        "tags": json.loads(r["tags_json"] or "[]"),
                        "status": r["status"],
                        "confidence": r["confidence"],
                        "sources_count": r["sources_count"],
                        "updated_at": r["updated_at"],
                        "score": round(-float(r["rank"]), 4),
                        "snippet": _make_snippet(r["body_markdown"], q, r["description"]),
                    }
                )

            # Fallback LIKE search if FTS returned empty (e.g., pure punctuation/wikilink syntax)
            if not wiki_hits:
                match_mode = "like_fallback"
                like_param = f"%{q}%"
                sql = """
                    SELECT page_id, page_type, slug, title, description, domain,
                           tags_json, status, confidence, sources_count, updated_at, body_markdown
                    FROM wiki_pages
                    WHERE (title LIKE ? OR description LIKE ? OR body_markdown LIKE ? OR tags_json LIKE ?)
                """
                params = [like_param, like_param, like_param, like_param]
                if page_type:
                    sql += " AND page_type = ?"
                    params.append(page_type)
                sql += " LIMIT ?"
                params.append(limit)
                for r in conn.execute(sql, params).fetchall():
                    wiki_hits.append(
                        {
                            "page_id": r["page_id"],
                            "page_type": r["page_type"],
                            "slug": r["slug"],
                            "title": r["title"],
                            "description": r["description"],
                            "domain": r["domain"],
                            "tags": json.loads(r["tags_json"] or "[]"),
                            "status": r["status"],
                            "confidence": r["confidence"],
                            "sources_count": r["sources_count"],
                            "updated_at": r["updated_at"],
                            "score": 1.0,
                            "snippet": _make_snippet(r["body_markdown"], q, r["description"]),
                        }
                    )

            # Graph-Augmented Retrieval: Personalized PageRank (PPR) + Reciprocal Rank Fusion (RRF, k=60)
            if wiki_hits:
                seed_weights = {
                    h["page_id"]: max(0.1, float(h["score"]) + 1.0)
                    for h in wiki_hits[:6]
                }
                ppr_scores, via_seeds = self._run_personalized_pagerank(conn, seed_weights)
                if ppr_scores:
                    ppr_order = sorted(ppr_scores.items(), key=lambda kv: -kv[1])
                    ppr_rank_map = {pid: idx + 1 for idx, (pid, _) in enumerate(ppr_order)}
                    rrf_k = 60.0
                    for idx, h in enumerate(wiki_hits):
                        bm25_rrf = 1.0 / (rrf_k + idx + 1)
                        ppr_rank = ppr_rank_map.get(h["page_id"])
                        ppr_rrf = (0.45 / (rrf_k + ppr_rank)) if ppr_rank else 0.0
                        h["ppr_score"] = round(ppr_scores.get(h["page_id"], 0.0), 4)
                        h["hybrid_score"] = round((bm25_rrf + ppr_rrf) * 1000.0, 3)

                    wiki_hits.sort(key=lambda h: (-h.get("hybrid_score", 0.0), -h.get("score", 0.0)))

                    hit_ids = {h["page_id"] for h in wiki_hits}
                    title_by_id = {h["page_id"]: h["title"] for h in wiki_hits}
                    candidate_ids = [
                        pid
                        for pid, sc in ppr_order
                        if pid not in hit_ids and sc >= 0.015
                    ][:8]
                    if candidate_ids:
                        placeholders = ",".join("?" for _ in candidate_ids)
                        sql_rel = (
                            f"SELECT page_id, page_type, slug, title, description, domain, tags_json, "
                            f"sources_count, updated_at FROM wiki_pages WHERE page_id IN ({placeholders})"
                        )
                        rel_params: List[Any] = list(candidate_ids)
                        if page_type:
                            sql_rel += " AND page_type = ?"
                            rel_params.append(page_type)
                        rel_rows = {
                            r["page_id"]: r
                            for r in conn.execute(sql_rel, rel_params).fetchall()
                        }
                        for pid in candidate_ids:
                            r = rel_rows.get(pid)
                            if not r:
                                continue
                            v_titles = [
                                title_by_id[s] for s in via_seeds.get(pid, []) if s in title_by_id
                            ][:2]
                            graph_related.append(
                                {
                                    "page_id": r["page_id"],
                                    "page_type": r["page_type"],
                                    "slug": r["slug"],
                                    "title": r["title"],
                                    "description": r["description"],
                                    "domain": r["domain"],
                                    "tags": json.loads(r["tags_json"] or "[]"),
                                    "sources_count": r["sources_count"],
                                    "updated_at": r["updated_at"],
                                    "ppr_score": round(ppr_scores.get(pid, 0.0), 4),
                                    "via_titles": v_titles,
                                }
                            )
                            if len(graph_related) >= 5:
                                break

            if include_sources:
                s_rows = _query_sources_fts(conn, fts_and)
                if not s_rows and fts_or and fts_or != fts_and:
                    s_rows = _query_sources_fts(conn, fts_or)
                for r in s_rows:
                    source_hits.append(
                        {
                            "source_id": r["source_id"],
                            "source_kind": r["source_kind"],
                            "ingestor": r["ingestor"],
                            "title": r["title"],
                            "published_at": r["published_at"],
                            "domain": r["domain"],
                            "tags": json.loads(r["tags_json"] or "[]"),
                            "score": round(-float(r["rank"]), 4),
                            "snippet": _make_snippet(r["body_markdown"], q, r["summary"]),
                        }
                    )

        return {
            "query": q,
            "match_mode": match_mode,
            "match_terms": match_terms,
            "wiki_hits": wiki_hits,
            "graph_related": graph_related,
            "source_hits": source_hits,
        }

    # --- LLM Response Cache ---

    def get_llm_cache(self, cache_key: str) -> Optional[str]:
        with self._session() as conn:
            row = conn.execute(
                "SELECT response_text FROM llm_cache WHERE cache_key = ?", (cache_key,)
            ).fetchone()
            return str(row["response_text"]) if row else None

    def set_llm_cache(
        self, cache_key: str, model: str, prompt_hash: str, response_text: str
    ) -> None:
        with self._session() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO llm_cache (cache_key, model, prompt_hash, response_text, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cache_key, model, prompt_hash, response_text, utc_now_iso()),
            )

    # --- Run Logs & Audit Trail ---

    def record_run(
        self,
        action: str,
        mode: str = "local",
        ingested_count: int = 0,
        skipped_count: int = 0,
        updated_count: int = 0,
        total_redactions: int = 0,
        redactions_map: Optional[Dict[str, int]] = None,
        details: Optional[Dict[str, Any]] = None,
        started_at: Optional[str] = None,
    ) -> int:
        now = utc_now_iso()
        with self._session() as conn:
            cur = conn.execute(
                """
                INSERT INTO ingest_runs (
                    started_at, finished_at, action, mode, ingested_count,
                    skipped_count, updated_count, total_redactions,
                    redactions_json, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    started_at or now,
                    now,
                    action,
                    mode,
                    ingested_count,
                    skipped_count,
                    updated_count,
                    total_redactions,
                    json.dumps(redactions_map or {}, ensure_ascii=False),
                    json.dumps(details or {}, ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid)

    def add_audit_log(
        self, event_type: str, summary: str, payload: Optional[Dict[str, Any]] = None
    ) -> None:
        with self._session() as conn:
            conn.execute(
                "INSERT INTO audit_logs (created_at, event_type, summary, payload_json) VALUES (?, ?, ?, ?)",
                (utc_now_iso(), event_type, summary, json.dumps(payload or {}, ensure_ascii=False)),
            )

    def list_runs(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT * FROM ingest_runs ORDER BY run_id DESC LIMIT ?", (limit,)
            ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "run_id": r["run_id"],
                    "started_at": r["started_at"],
                    "finished_at": r["finished_at"],
                    "action": r["action"],
                    "mode": r["mode"],
                    "ingested_count": r["ingested_count"],
                    "skipped_count": r["skipped_count"],
                    "updated_count": r["updated_count"],
                    "total_redactions": r["total_redactions"],
                    "redactions_map": json.loads(r["redactions_json"] or "{}"),
                    "details": json.loads(r["details_json"] or "{}"),
                }
            )
        return out

    def list_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "event_type": r["event_type"],
                "summary": r["summary"],
                "payload": json.loads(r["payload_json"] or "{}"),
            }
            for r in rows
        ]

    def get_stats(self) -> Dict[str, Any]:
        with self._session() as conn:
            src_total = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
            src_by_ingestor = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT ingestor, COUNT(*) FROM sources GROUP BY ingestor"
                ).fetchall()
            }
            src_by_kind = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT source_kind, COUNT(*) FROM sources GROUP BY source_kind"
                ).fetchall()
            }
            total_src_redactions = conn.execute(
                "SELECT COALESCE(SUM(sanitized_redactions), 0) FROM sources"
            ).fetchone()[0]

            redaction_breakdown: Dict[str, int] = {}
            for r in conn.execute("SELECT redactions_json FROM sources").fetchall():
                rmap = json.loads(r[0] or "{}")
                for k, v in rmap.items():
                    redaction_breakdown[k] = redaction_breakdown.get(k, 0) + int(v)

            page_by_type = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT page_type, COUNT(*) FROM wiki_pages GROUP BY page_type"
                ).fetchall()
            }
            page_by_domain = {
                r[0]: r[1]
                for r in conn.execute(
                    "SELECT domain, COUNT(*) FROM wiki_pages GROUP BY domain"
                ).fetchall()
            }
            links_total = conn.execute("SELECT COUNT(*) FROM wiki_links").fetchone()[0]
            runs_total = conn.execute("SELECT COUNT(*) FROM ingest_runs").fetchone()[0]

        return {
            "sources_total": src_total,
            "sources_by_ingestor": src_by_ingestor,
            "sources_by_kind": src_by_kind,
            "total_sanitized_redactions": int(total_src_redactions),
            "redactions_by_category": redaction_breakdown,
            "pages_total": sum(page_by_type.values()),
            "pages_by_type": page_by_type,
            "pages_by_domain": page_by_domain,
            "links_total": links_total,
            "runs_total": runs_total,
        }


def _make_snippet(body: str, query: str, fallback: str = "", radius: int = 100) -> str:
    """Extract a clean snippet centered around the first match of query terms."""
    clean = re.sub(r"^---[\s\S]*?---\s*", "", body or "")
    clean = re.sub(r"<!--[\s\S]*?-->", " ", clean)
    clean = re.sub(r"[#>*`]+", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        return fallback[:180]
    low = clean.lower()
    parts = [p for p in re.split(r"[\s\-_/.]+", (query or "").lower()) if p]
    pos = -1
    for p in parts:
        pos = low.find(p)
        if pos != -1:
            break
    if pos == -1:
        return (fallback or clean)[:180]
    start = max(0, pos - radius // 2)
    end = min(len(clean), pos + radius + len(query))
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(clean) else ""
    return f"{prefix}{clean[start:end].strip()}{suffix}"
