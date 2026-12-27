"""Shared base utilities for read-only, hash-tracked, sanitized ingestors."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..frontmatter import parse_frontmatter
from ..sanitizer import Sanitizer, SanitizeResult, is_forbidden_path
from ..store import WikiStore
from ..taxonomy import DOMAIN_LABELS, keyword_present


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_simple_frontmatter(markdown_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse YAML frontmatter using Python stdlib only."""
    return parse_frontmatter(markdown_text)


EXPLICIT_DOMAIN_ALIASES: Dict[str, str] = {
    "ai-agent": "ai-agent",
    "ai": "ai-agent",
    "agent": "ai-agent",
    "llm": "ai-agent",
    "multimodal": "ai-agent",
    "voice": "ai-agent",
    "knowledge-architecture": "knowledge-architecture",
    "knowledge": "knowledge-architecture",
    "okf": "knowledge-architecture",
    "rag": "knowledge-architecture",
    "backend-distributed": "backend-distributed",
    "backend": "backend-distributed",
    "distributed": "backend-distributed",
    "database": "backend-distributed",
    "testing-qa": "testing-qa",
    "testing": "testing-qa",
    "qa": "testing-qa",
    "evals": "testing-qa",
    "frontend-ui": "frontend-ui",
    "frontend": "frontend-ui",
    "ui": "frontend-ui",
    "security-auth": "security-auth",
    "security": "security-auth",
    "auth": "security-auth",
    "general-engineering": "general-engineering",
}

DOMAIN_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "knowledge-architecture": (
        "okf",
        "llm wiki",
        "graphrag",
        "lightrag",
        "pageindex",
        "graphiti",
        "rag",
        "知识图谱",
        "知识库",
        "知识架构",
        "双向链接",
        "wikilink",
        "provenance",
    ),
    "ai-agent": (
        "voice agent",
        "voice ai",
        "pipecat",
        "livekit",
        "mina",
        "litellm",
        "json_schema",
        "invalid_json",
        "grounding",
        "大模型",
        "视频采集",
        "共享屏幕",
        "scroll settle",
        "多模态",
        "前后台分离",
        "会议助手",
        "agent",
        "llm",
        "transformer",
        "deepseek",
        "prompt",
        "vlm",
        "tts",
        "asr",
        "语音模型",
        "记忆管理",
        "长期记忆",
    ),
    "testing-qa": (
        "webdriver",
        "playwright",
        "k6",
        "e2e",
        "jest",
        "anti-bypass",
        "keep-test-data",
        "round-trip",
        "evals",
        "grader",
        "judge",
        "replayer",
        "自动化测试",
        "契约单测",
        "契约测试",
        "压测",
        "qa",
        "测试用户",
        "apifox",
        "自愈沉淀",
        "runner",
    ),
    "frontend-ui": (
        "angular",
        "next.js",
        "react",
        "nz-submenu",
        "nz-dropdown",
        "nzcontextmenuservice",
        "cdk-overlay",
        "overlay",
        "overlay-lifecycle",
        "selector-scope",
        "ui-layout",
        "z-index",
        "elementfrompoint",
        "dropdown",
        "modal",
        "css",
        "sidebar",
        "前端",
        "弹窗",
        "浮层",
        "右键菜单",
        "下拉",
        "遮挡",
        "裁切",
        "组件",
        "ui",
    ),
    "security-auth": (
        "openfga",
        "rebac",
        "opa",
        "rbac",
        "权限系统",
        "权限模型",
        "鉴权",
        "明文",
        "token",
        "cookie",
        "secret",
        "webhook",
        "轮换",
        "安全防线",
        "隐私边界",
        "脱敏治理",
        "敏感信息脱敏",
        "sanitizer",
        "csrf",
        "xss",
    ),
    "backend-distributed": (
        "websocket",
        "pulsar",
        "bookkeeper",
        "disruptor",
        "redisson",
        "temporal",
        "haproxy",
        "elasticsearch",
        "倒排索引",
        "usees",
        "es",
        "jooq",
        "mongodb",
        "mysql",
        "zgc",
        "jvm",
        "java",
        "jdk",
        "虚拟线程",
        "事务",
        "死锁",
        "deadlock",
        "projection",
        "跨视图",
        "投影",
        "数据一致",
        "data-fidelity",
        "重复默认视图",
        "includedproperties",
        "状态迁移",
        "快照",
        "并发",
        "消息队列",
        "eventbus",
        "lexorank",
        "prometheus",
        "replicas",
        "多副本",
        "副本",
        "micronaut",
        "实时网关",
    ),
}


def resolve_explicit_domain(raw_domain: Optional[str]) -> Optional[str]:
    """Resolve an explicitly declared domain/category to a canonical DOMAIN_LABELS key."""
    if not raw_domain:
        return None
    norm = raw_domain.strip().lower()
    if norm in DOMAIN_LABELS:
        return norm
    return EXPLICIT_DOMAIN_ALIASES.get(norm)


def infer_domain(
    text: str,
    tags: Optional[List[str]] = None,
    *,
    title: str = "",
    explicit_domain: Optional[str] = None,
    category: Optional[str] = None,
) -> str:
    """Classify a document into a portable engineering domain via weighted scoring.

    Priority:
    1. Explicit valid `domain` declared by the source (if it maps to DOMAIN_LABELS)
    2. Weighted scoring: Title x5, Tags & Category x4, Body (first 3000 chars) x1,
       with strict ASCII word-boundary matching (prevents 'rag' matching '--no-coverage').
    """
    resolved = resolve_explicit_domain(explicit_domain)
    if resolved and resolved != "general-engineering":
        return resolved

    title_low = (title or "").lower()
    tags_parts = list(tags or [])
    if category:
        tags_parts.append(category)
    tags_low = " ".join(str(t) for t in tags_parts if t).lower()
    body_low = (text or "")[:3000].lower()

    best_domain = "general-engineering"
    best_score = 0

    for domain, keywords in DOMAIN_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if title_low and keyword_present(title_low, kw):
                score += 5
            if tags_low and keyword_present(tags_low, kw):
                score += 4
            if body_low and keyword_present(body_low, kw):
                score += 1
        if score > best_score:
            best_score = score
            best_domain = domain

    return best_domain if best_score > 0 else "general-engineering"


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

    def prepare_sanitized_record(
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
        domain: Optional[str] = None,
        category: Optional[str] = None,
        domain_text: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], SanitizeResult]:
        """Sanitize every field, infer weighted domain, and build a DB-ready record."""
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

        eval_body = (
            self.sanitizer.sanitize_text(domain_text).text
            if domain_text is not None
            else f"{r_summary.text}\n{r_body.text[:2500]}"
        )
        inferred_domain = infer_domain(
            eval_body,
            clean_tags,
            title=r_title.text,
            explicit_domain=domain,
            category=category,
        )

        hash_payload = (
            f"{source_id}\n{source_kind}\n{r_title.text}\n{published_at}\n{updated_at}\n"
            f"{inferred_domain}\n{','.join(sorted(set(clean_tags)))}\n{r_summary.text}\n{r_body.text}"
        )
        content_hash = sha256_text(hash_payload)

        record = {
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
        return record, agg

    def flush_prepared_records(
        self,
        prepared: List[Tuple[Dict[str, Any], SanitizeResult]],
        stats: IngestStats,
    ) -> None:
        """Persist prepared sanitized records in a single SQLite transaction."""
        if not prepared:
            return
        records = [rec for rec, _ in prepared]
        statuses = self.store.upsert_sources_batch(records)
        for status, (_, agg) in zip(statuses, prepared):
            stats.record_status(status)
            if status in ("inserted", "updated"):
                stats.add_redactions(agg)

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
        category: Optional[str] = None,
        domain_text: Optional[str] = None,
    ) -> str:
        """Run Sanitizer over every text field, compute hash, and upsert incrementally."""
        record, agg = self.prepare_sanitized_record(
            source_id=source_id,
            source_kind=source_kind,
            title=title,
            source_ref=source_ref,
            published_at=published_at,
            updated_at=updated_at,
            tags=tags,
            summary=summary,
            body_markdown=body_markdown,
            metadata=metadata,
            domain=domain,
            category=category,
            domain_text=domain_text,
        )
        status = self.store.upsert_source(record)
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
