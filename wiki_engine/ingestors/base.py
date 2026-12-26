"""Shared base utilities for read-only, hash-tracked, sanitized ingestors."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..sanitizer import Sanitizer, SanitizeResult, is_forbidden_path
from ..store import WikiStore


FRONTMATTER_RE = re.compile(r"^---\s*\n([\s\S]*?)\n---\s*\n?", re.MULTILINE)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_simple_frontmatter(markdown_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse simple YAML-like frontmatter using Python stdlib only."""
    m = FRONTMATTER_RE.match(markdown_text)
    if not m:
        return {}, markdown_text

    raw_yaml = m.group(1)
    body = markdown_text[m.end() :]
    meta: Dict[str, Any] = {}

    for line in raw_yaml.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [x.strip().strip("'\"") for x in inner.split(",") if x.strip()] if inner else []
            meta[key] = items
        else:
            meta[key] = val.strip("'\"")
    return meta, body


def infer_domain(text: str, tags: Optional[List[str]] = None) -> str:
    """Classify a document into a portable engineering domain."""
    combined = f"{text[:3000]} {' '.join(tags or [])}".lower()
    checks = [
        (
            "knowledge-architecture",
            ["okf", "llm wiki", "graphrag", "lightrag", "pageindex", "rag", "知识图谱", "知识库", "graphiti"],
        ),
        (
            "ai-agent",
            [
                "voice agent",
                "voice ai",
                "pipecat",
                "livekit",
                "mina",
                "litellm",
                "json_schema",
                "grounding",
                "evals",
                "grader",
                "replayer",
                "大模型",
                "视频采集",
                "多模态",
                "前后台分离",
                "会议助手",
                "agent",
                "llm",
                "transformer",
                "deepseek",
            ],
        ),
        (
            "testing-qa",
            [
                "webdriver",
                "playwright",
                "k6",
                "e2e",
                "jest",
                "anti-bypass",
                "keep-test-data",
                "overlay",
                "z-index",
                "elementfrompoint",
                "自动化测试",
                "契约",
                "浮层",
                "压测",
                "qa",
            ],
        ),
        (
            "frontend-ui",
            ["angular", "next.js", "nz-submenu", "dropdown", "modal", "css", "sidebar", "ui", "前端", "弹窗", "组件"],
        ),
        (
            "security-auth",
            ["openfga", "rebac", "opa", "权限", "webhook", "token", "cookie", "安全", "脱敏", "鉴权"],
        ),
        (
            "backend-distributed",
            [
                "websocket",
                "pulsar",
                "bookkeeper",
                "disruptor",
                "redisson",
                "temporal",
                "haproxy",
                "elasticsearch",
                "jooq",
                "mongodb",
                "zgc",
                "jvm",
                "java",
                "jdk",
                "虚拟线程",
                "事务",
                "死锁",
                "并发",
                "消息队列",
                "eventbus",
                "lexorank",
                "prometheus",
                "micronaut",
            ],
        ),
    ]
    for domain, keywords in checks:
        if any(kw in combined for kw in keywords):
            return domain
    return "general-engineering"


@dataclass
class IngestStats:
    ingestor: str
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    blocked_files: int = 0
    total_redactions: int = 0
    redactions_map: Dict[str, int] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)

    def add_redactions(self, res: SanitizeResult) -> None:
        self.total_redactions += res.total_redactions
        for k, v in res.counts.items():
            self.redactions_map[k] = self.redactions_map.get(k, 0) + v

    def record_status(self, status: str) -> None:
        if status == "inserted":
            self.inserted += 1
        elif status == "updated":
            self.updated += 1
        else:
            self.skipped += 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ingestor": self.ingestor,
            "inserted": self.inserted,
            "updated": self.updated,
            "skipped": self.skipped,
            "blocked_files": self.blocked_files,
            "total_redactions": self.total_redactions,
            "redactions_map": self.redactions_map,
            "warnings": self.warnings,
        }


class BaseIngestor:
    name: str = "base"

    def __init__(self, store: WikiStore, sanitizer: Sanitizer) -> None:
        self.store = store
        self.sanitizer = sanitizer

    def check_readable_safe_file(self, path: Path, stats: IngestStats) -> bool:
        if is_forbidden_path(path, allow_code_files=False):
            stats.blocked_files += 1
            stats.warnings.append(f"Blocked forbidden file: {path.name}")
            return False
        return path.exists() and path.is_file()

    def save_sanitized_record(
        self,
        *,
        source_id: str,
        source_kind: str,
        title: str,
        source_ref: str,
        published_at: str,
        updated_at: str,
        tags: List[str],
        summary: str,
        body_markdown: str,
        metadata: Optional[Dict[str, Any]],
        stats: IngestStats,
        domain: Optional[str] = None,
    ) -> str:
        """Run Sanitizer over every text field, compute hash, and upsert incrementally."""
        agg = SanitizeResult(text="")

        r_title = self.sanitizer.sanitize_text(title)
        agg.merge_stats(r_title)

        r_summary = self.sanitizer.sanitize_text(summary)
        agg.merge_stats(r_summary)

        r_body = self.sanitizer.sanitize_text(body_markdown)
        agg.merge_stats(r_body)

        r_ref = self.sanitizer.sanitize_text(source_ref)
        agg.merge_stats(r_ref)

        clean_tags, r_tags = self.sanitizer.sanitize_list(tags)
        agg.merge_stats(r_tags)
        clean_tags = [t.strip() for t in clean_tags if t and t.strip()]

        clean_meta = self._sanitize_meta(metadata or {}, agg)

        inferred_domain = domain or infer_domain(
            f"{r_title.text}\n{r_summary.text}\n{r_body.text[:2500]}", clean_tags
        )

        # Deterministic content hash over sanitized payload so unchanged sources skip cleanly
        hash_payload = (
            f"{source_id}\n{source_kind}\n{r_title.text}\n{published_at}\n{updated_at}\n"
            f"{inferred_domain}\n{','.join(sorted(set(clean_tags)))}\n{r_summary.text}\n{r_body.text}"
        )
        content_hash = sha256_text(hash_payload)

        status = self.store.upsert_source(
            {
                "source_id": source_id,
                "ingestor": self.name,
                "source_kind": source_kind,
                "title": r_title.text,
                "source_ref": r_ref.text,
                "published_at": published_at,
                "updated_at": updated_at,
                "domain": inferred_domain,
                "tags": sorted(set(clean_tags)),
                "summary": r_summary.text,
                "body_markdown": r_body.text,
                "metadata": clean_meta,
                "content_hash": content_hash,
                "sanitized_redactions": agg.total_redactions,
                "redactions_map": agg.counts,
            }
        )
        stats.record_status(status)
        if status in ("inserted", "updated"):
            stats.add_redactions(agg)
        return status

    def _sanitize_meta(self, obj: Any, agg: SanitizeResult) -> Any:
        if isinstance(obj, str):
            res = self.sanitizer.sanitize_text(obj)
            agg.merge_stats(res)
            return res.text
        if isinstance(obj, list):
            return [self._sanitize_meta(x, agg) for x in obj]
        if isinstance(obj, dict):
            return {str(k): self._sanitize_meta(v, agg) for k, v in obj.items()}
        return obj
