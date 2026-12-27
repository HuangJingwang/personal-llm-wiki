"""Ingestor for local personal markdown notes dropped into `inbox/`."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ..sanitizer import SanitizeResult
from .base import BaseIngestor, IngestStats, parse_simple_frontmatter


def _slugify(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", name.strip().lower()).strip("-") or "note"


class InboxIngestor(BaseIngestor):
    name = "inbox"

    def ingest(self, inbox_dir: Path) -> IngestStats:
        stats = IngestStats(ingestor=self.name)
        if not inbox_dir.exists() or not inbox_dir.is_dir():
            stats.warnings.append("Inbox directory does not exist")
            return stats

        md_files = sorted(
            p for p in inbox_dir.rglob("*.md") if p.is_file() and not p.name.startswith(".")
        )
        prepared: List[Tuple[Dict[str, Any], SanitizeResult]] = []
        for mf in md_files:
            if not self.check_readable_safe_file(mf, stats):
                continue
            try:
                raw_text = mf.read_text(encoding="utf-8")
            except OSError as exc:
                stats.warnings.append(f"Could not read inbox note {mf.name}: {exc}")
                continue

            meta, body = parse_simple_frontmatter(raw_text)
            heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            title = str(meta.get("title") or (heading.group(1).strip() if heading else mf.stem))
            date_match = re.match(r"^(\d{4}-\d{2}-\d{2})", mf.stem)
            published_at = str(
                meta.get("date") or (date_match.group(1) if date_match else date.today().isoformat())
            )[:10]
            note_type = str(meta.get("type") or "note").strip().lower()
            raw_tags = meta.get("tags")
            tags: List[str] = list(raw_tags) if isinstance(raw_tags, list) else []
            tags.append(f"inbox-{note_type}")

            first_para = next(
                (ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")),
                "",
            )
            rel = str(mf.relative_to(inbox_dir))
            slug = _slugify(str(mf.relative_to(inbox_dir).with_suffix("")))

            prepared.append(
                self.prepare_sanitized_record(
                    source_id=f"inbox:{slug}",
                    source_kind=f"inbox_{note_type}",
                    title=title,
                    source_ref=f"inbox/{rel}",
                    published_at=published_at,
                    updated_at=published_at,
                    tags=tags,
                    summary=str(meta.get("description") or first_para[:220]),
                    body_markdown=body.strip(),
                    domain=str(meta.get("domain")) if meta.get("domain") else None,
                    metadata={"note_type": note_type, "filename": rel},
                )
            )
        self.flush_prepared_records(prepared, stats)
        return stats
