"""Read-only ingestor for local engineering experience packs (JSON & Markdown).

Sanitizes all internal URLs, tokens, paths, and product codenames to extract
pure, portable engineering patterns and pitfall lessons. Computes domain
classification strictly BEFORE appending any template section headings so
scaffold headers never pollute domain inference.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ..sanitizer import SanitizeResult
from .base import (
    BaseIngestor,
    IngestStats,
    infer_domain,
    parse_simple_frontmatter,
    resolve_explicit_domain,
)


def _slugify(value: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", value.strip().lower()).strip("-")
    return s or "item"


class ExperienceIngestor(BaseIngestor):
    name = "experience"

    def ingest_directories(self, dir_configs: List[Dict[str, Any]]) -> IngestStats:
        stats = IngestStats(ingestor=self.name)
        prepared: List[Tuple[Dict[str, Any], SanitizeResult]] = []
        for cfg in dir_configs:
            if not cfg.get("enabled", True):
                continue
            pack_name = str(cfg.get("name") or "experiences").strip()
            raw_path = cfg.get("resolved_path") or cfg.get("path")
            if not raw_path:
                continue
            base_dir = Path(raw_path)
            if not base_dir.exists() or not base_dir.is_dir():
                stats.warnings.append(f"Experience dir missing: {pack_name}")
                continue
            self._ingest_single_dir(pack_name, base_dir, stats, prepared)
        self.flush_prepared_records(prepared, stats)
        return stats

    def _ingest_single_dir(
        self,
        pack_name: str,
        base_dir: Path,
        stats: IngestStats,
        prepared: List[Tuple[Dict[str, Any], SanitizeResult]],
    ) -> None:
        json_files = sorted(base_dir.rglob("*.json"))
        md_files = sorted(base_dir.rglob("*.md"))

        has_structured_json = False
        for jf in json_files:
            if not self.check_readable_safe_file(jf, stats):
                continue
            try:
                with jf.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except (json.JSONDecodeError, OSError) as exc:
                stats.warnings.append(f"Skipped invalid JSON {jf.name}: {exc}")
                continue

            entries = data.get("entries") if isinstance(data, dict) else data
            if not isinstance(entries, list):
                continue

            has_structured_json = True
            pack_domain = str(data.get("domain") or jf.stem) if isinstance(data, dict) else jf.stem
            pack_updated = str(data.get("updatedAt") or "")[:10] if isinstance(data, dict) else ""

            for idx, entry in enumerate(entries):
                if not isinstance(entry, dict):
                    continue
                entry_id = str(entry.get("id") or f"{jf.stem}-{idx}").strip()
                title = str(entry.get("title") or entry_id).strip()
                category = str(entry.get("category") or "engineering-lesson").strip()
                severity = str(entry.get("severity") or "medium").strip().lower()
                miss_pattern = str(entry.get("missPattern") or "").strip()
                must_check = str(entry.get("mustCheck") or "").strip()
                evidence = str(entry.get("evidence") or "").strip()
                created_at = str(entry.get("createdAt") or pack_updated or "")[:10]
                raw_tags = entry.get("tags") if isinstance(entry.get("tags"), list) else []
                tags = [str(t) for t in raw_tags if t] + [category, severity, pack_domain]

                # CRITICAL: Compute domain strictly BEFORE concatenating any template headings!
                raw_entry_domain = str(entry.get("domain") or "").strip()
                explicit_dom = resolve_explicit_domain(raw_entry_domain) or resolve_explicit_domain(pack_domain)
                sanitized_title = self.sanitizer.sanitize_text(title).text
                sanitized_raw_text = self.sanitizer.sanitize_text(
                    f"{miss_pattern}\n{must_check}\n{evidence}"
                ).text
                sanitized_tags, _ = self.sanitizer.sanitize_list(tags)
                computed_domain = infer_domain(
                    sanitized_raw_text,
                    sanitized_tags,
                    title=sanitized_title,
                    explicit_domain=explicit_dom,
                    category=category,
                )

                body_lines = [f"# {title}", ""]
                if miss_pattern:
                    body_lines.extend(["## 常见问题与漏检模式 (Miss Pattern)", "", miss_pattern, ""])
                if must_check:
                    body_lines.extend(["## 必查防线与解法要点 (Must Check)", "", must_check, ""])
                if evidence:
                    body_lines.extend(["## 实践背景 (Evidence)", "", evidence, ""])

                summary = must_check[:220] if must_check else miss_pattern[:220]
                prepared.append(
                    self.prepare_sanitized_record(
                        source_id=f"exp:{pack_name}:{entry_id}",
                        source_kind="experience_entry",
                        title=title,
                        source_ref=f"experiences/{pack_name}/{jf.stem}#{entry_id}",
                        published_at=created_at,
                        updated_at=pack_updated or created_at,
                        tags=tags,
                        summary=summary,
                        body_markdown="\n".join(body_lines).strip(),
                        domain=computed_domain,
                        category=category,
                        metadata={
                            "pack": pack_name,
                            "pack_domain": pack_domain,
                            "category": category,
                            "severity": severity,
                            "miss_pattern": miss_pattern,
                            "must_check": must_check,
                            "evidence": evidence,
                        },
                    )
                )

        # Ingest standalone markdown files (skip auto-generated INDEX/README when JSON exists)
        for mf in md_files:
            if not self.check_readable_safe_file(mf, stats):
                continue
            if has_structured_json and mf.name.upper() in {"INDEX.MD", "README.MD"}:
                continue
            try:
                raw_text = mf.read_text(encoding="utf-8")
            except OSError as exc:
                stats.warnings.append(f"Failed reading {mf.name}: {exc}")
                continue
            meta, body = parse_simple_frontmatter(raw_text)
            heading_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            title = str(meta.get("title") or (heading_match.group(1).strip() if heading_match else mf.stem))
            rel_id = _slugify(str(mf.relative_to(base_dir).with_suffix("")))
            tags = list(meta.get("tags") or []) if isinstance(meta.get("tags"), list) else []
            tags.append(pack_name)
            date_str = str(meta.get("date") or meta.get("updated_at") or "")[:10]
            first_para = next(
                (ln.strip() for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")),
                "",
            )
            explicit_dom = resolve_explicit_domain(str(meta.get("domain") or ""))
            category = str(meta.get("category") or "experience-note")
            prepared.append(
                self.prepare_sanitized_record(
                    source_id=f"exp-md:{pack_name}:{rel_id}",
                    source_kind="experience_doc",
                    title=title,
                    source_ref=f"experiences/{pack_name}/{mf.relative_to(base_dir)}",
                    published_at=date_str,
                    updated_at=date_str,
                    tags=tags,
                    summary=first_para[:220],
                    body_markdown=body.strip(),
                    domain=explicit_dom,
                    category=category,
                    metadata={
                        "pack": pack_name,
                        "category": category,
                        "severity": str(meta.get("severity") or "medium"),
                    },
                )
            )
