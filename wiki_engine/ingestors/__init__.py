"""Unified ingestion pipeline coordinating all read-only sanitized ingestors."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from ..config import WikiConfig
from ..sanitizer import Sanitizer
from ..store import WikiStore, utc_now_iso
from .aster_ingestor import AsterIngestor
from .experience_ingestor import ExperienceIngestor
from .git_theme_ingestor import GitThemeIngestor
from .inbox_ingestor import InboxIngestor


def run_all_ingestors(
    config: WikiConfig,
    store: WikiStore,
    sanitizer: Optional[Sanitizer] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Execute all configured read-only ingestors with incremental hash tracking."""
    started_at = utc_now_iso()
    san = sanitizer or Sanitizer(
        extra_internal_domains=config.sanitizer_cfg.get("extra_internal_domains"),
        extra_codenames=config.sanitizer_cfg.get("extra_codenames"),
    )

    per_ingestor: List[Dict[str, Any]] = []
    total_inserted = 0
    total_updated = 0
    total_skipped = 0
    total_redactions = 0
    merged_redactions: Dict[str, int] = {}

    sources_cfg = config.sources

    # 1. Aster public content
    aster_cfg = sources_cfg.get("aster_public_content", {})
    if aster_cfg.get("enabled", True) and aster_cfg.get("path"):
        aster_stats = AsterIngestor(store, san).ingest(config.resolve_path(aster_cfg["path"]))
        per_ingestor.append(aster_stats.to_dict())

    # 2. Experience packs
    exp_dirs = []
    for item in sources_cfg.get("experience_dirs", []):
        if not isinstance(item, dict):
            continue
        cloned = dict(item)
        if cloned.get("path"):
            cloned["resolved_path"] = str(config.resolve_path(cloned["path"]))
        exp_dirs.append(cloned)
    if exp_dirs:
        exp_stats = ExperienceIngestor(store, san).ingest_directories(exp_dirs)
        per_ingestor.append(exp_stats.to_dict())

    # 3. Git commit themes (read-only subjects only)
    git_repos = []
    for item in sources_cfg.get("git_repos", []):
        if not isinstance(item, dict):
            continue
        cloned = dict(item)
        if cloned.get("path"):
            cloned["resolved_path"] = str(config.resolve_path(cloned["path"]))
        git_repos.append(cloned)
    if git_repos:
        git_stats = GitThemeIngestor(store, san).ingest_repos(
            git_repos, reference_date=reference_date
        )
        per_ingestor.append(git_stats.to_dict())

    # 4. Personal inbox notes
    inbox_cfg = sources_cfg.get("inbox", {})
    if inbox_cfg.get("enabled", True):
        inbox_stats = InboxIngestor(store, san).ingest(config.inbox_dir)
        per_ingestor.append(inbox_stats.to_dict())

    for st in per_ingestor:
        total_inserted += st["inserted"]
        total_updated += st["updated"]
        total_skipped += st["skipped"]
        total_redactions += st["total_redactions"]
        for k, v in st["redactions_map"].items():
            merged_redactions[k] = merged_redactions.get(k, 0) + v

    run_id = store.record_run(
        action="ingest",
        mode="local",
        ingested_count=total_inserted,
        skipped_count=total_skipped,
        updated_count=total_updated,
        total_redactions=total_redactions,
        redactions_map=merged_redactions,
        details={"ingestors": per_ingestor},
        started_at=started_at,
    )
    store.add_audit_log(
        event_type="ingest",
        summary=(
            f"Ingest run #{run_id}: +{total_inserted} new, ~{total_updated} updated, "
            f"={total_skipped} skipped, {total_redactions} sanitized redactions."
        ),
        payload={"run_id": run_id, "redactions": merged_redactions},
    )

    return {
        "run_id": run_id,
        "inserted": total_inserted,
        "updated": total_updated,
        "skipped": total_skipped,
        "total_redactions": total_redactions,
        "redactions_map": merged_redactions,
        "ingestors": per_ingestor,
    }
