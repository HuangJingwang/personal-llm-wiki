"""Read-only ingestor for Aster personal blog/project public-content.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ..sanitizer import SanitizeResult
from .base import BaseIngestor, IngestStats


class AsterIngestor(BaseIngestor):
    name = "aster"

    def ingest(self, json_path: Path, *, include_drafts: bool = False) -> IngestStats:
        stats = IngestStats(ingestor=self.name)
        if not json_path.exists():
            stats.warnings.append(f"Aster content file not found: {json_path.name}")
            return stats
        if not self.check_readable_safe_file(json_path, stats):
            return stats

        with json_path.open("r", encoding="utf-8") as fh:
            entries = json.load(fh)

        if not isinstance(entries, list):
            stats.warnings.append("Aster content JSON is not a list")
            return stats

        prepared: List[Tuple[Dict[str, Any], SanitizeResult]] = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            if not include_drafts:
                status = str(item.get("status") or "").strip().lower()
                visibility = str(item.get("visibility") or "").strip().lower()
                if status and status != "published":
                    continue
                if visibility and visibility != "public":
                    continue
            slug = str(item.get("slug") or item.get("id") or "").strip()
            title = str(item.get("title") or slug).strip()
            body = str(item.get("bodyMarkdown") or "").strip()
            if not slug or not title:
                continue

            item_type = str(item.get("type") or "post").strip().lower()
            source_kind = f"aster_{item_type}"
            published_at = str(item.get("publishedAt") or "")[:10]
            updated_at = str(item.get("updatedAt") or published_at)[:10]
            summary = str(item.get("summary") or item.get("seoDescription") or "").strip()

            tags: List[str] = []
            for field_name in ("tags", "categories", "series"):
                raw_val = item.get(field_name)
                if isinstance(raw_val, list):
                    tags.extend(str(x) for x in raw_val if x)
                elif isinstance(raw_val, str) and raw_val.strip():
                    tags.append(raw_val.strip())

            metadata: Dict[str, Any] = {
                "slug": slug,
                "aster_type": item_type,
                "series": item.get("series") or [],
                "categories": item.get("categories") or [],
                "featured": bool(item.get("featured")),
                "source_type": item.get("sourceType") or "",
                "source_url": item.get("sourceUrl") or "",
            }
            if isinstance(item.get("project"), dict):
                metadata["project"] = item["project"]

            prepared.append(
                self.prepare_sanitized_record(
                    source_id=f"aster:{slug}",
                    source_kind=source_kind,
                    title=title,
                    source_ref=f"aster/{item_type}/{slug}",
                    published_at=published_at,
                    updated_at=updated_at,
                    tags=tags,
                    summary=summary,
                    body_markdown=body,
                    metadata=metadata,
                )
            )

        self.flush_prepared_records(prepared, stats)
        return stats
