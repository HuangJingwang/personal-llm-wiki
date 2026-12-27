"""Tests for Weekly Review, Blog Ideas (ghost-free + human-safe), and hardened Pitfalls Checklist."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from wiki_engine.compiler import WikiCompiler
from wiki_engine.config import WikiConfig
from wiki_engine.generators import (
    generate_blog_ideas,
    generate_pitfalls_checklist,
    generate_weekly_review,
)
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.store import WikiStore


class TestGenerators(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = WikiConfig(
            root_dir=self.root,
            raw={
                "wiki_title": "Generator Test Wiki",
                "vault_dir": "vault",
                "data_dir": "data",
                "db_path": "data/wiki.db",
                "graph_path": "data/graph.json",
                "inbox_dir": "inbox",
                "stale_days": 90,
            },
        )
        self.store = WikiStore(self.config.db_path)
        self.san = Sanitizer()
        self._seed_realistic_sources()
        WikiCompiler(self.config, self.store, self.san).compile(
            mode="local", reference_date=date(2026, 12, 26)
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _seed_realistic_sources(self) -> None:
        items = [
            {
                "source_id": "aster:video-collector-architecture",
                "ingestor": "aster",
                "source_kind": "aster_post",
                "title": "让助手看懂共享屏幕，定时截个图不就行了？",
                "source_ref": "aster/post/video-collector",
                "published_at": "2026-12-22",
                "updated_at": "2026-12-22",
                "domain": "ai-agent",
                "tags": ["视频采集", "多模态"],
                "summary": "多模态视频采集实践",
                "body_markdown": "# 视频采集\n事件驱动抽帧。",
                "metadata": {"slug": "video-collector-architecture"},
                "content_hash": "g1",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "git-cluster:llm-structured-output-and-grounding",
                "ingestor": "git_theme",
                "source_kind": "git_theme_cluster",
                "title": "高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding",
                "source_ref": "git://clusters/llm-structured-output-and-grounding",
                "published_at": "2026-12-25",
                "updated_at": "2026-12-26",
                "domain": "ai-agent",
                "tags": ["json_schema", "grounding", "invalid_json"],
                "summary": "近 30 天 18 次提交",
                "body_markdown": "strict json_schema fallback, remove post-LLM regex judges, grounding.",
                "metadata": {
                    "theme_slug": "llm-structured-output-and-grounding",
                    "theme_label": "LLM 结构化输出容错、自愈重试与确定性 Grounding",
                    "commits_30d": 18,
                    "commits_7d": 12,
                    "sample_subjects": ["fix: downgrade ignored json_schema on 200 invalid_json"],
                },
                "content_hash": "g2",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "git-cluster:multimodal-vision-and-screen-capture",
                "ingestor": "git_theme",
                "source_kind": "git_theme_cluster",
                "title": "高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配",
                "source_ref": "git://clusters/multimodal-vision",
                "published_at": "2026-12-25",
                "updated_at": "2026-12-26",
                "domain": "ai-agent",
                "tags": ["scroll settle", "subtitle", "visualframe", "vision"],
                "summary": "字幕遮罩与滚动稳定检测",
                "body_markdown": "scroll settle, subtitle mask, visualframe配图选配.",
                "metadata": {
                    "theme_slug": "multimodal-vision-and-screen-capture",
                    "theme_label": "多模态共享屏幕视觉采集、防抖与代表性配图选配",
                    "commits_30d": 8,
                    "commits_7d": 5,
                    "sample_subjects": ["feat(vision): add scroll settle and subtitle mask"],
                },
                "content_hash": "g2b",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "git-cluster:ai-evals-and-virtual-replayer",
                "ingestor": "git_theme",
                "source_kind": "git_theme_cluster",
                "title": "高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）",
                "source_ref": "git://clusters/ai-evals",
                "published_at": "2026-12-25",
                "updated_at": "2026-12-26",
                "domain": "testing-qa",
                "tags": ["evals", "grader", "judge", "replayer"],
                "summary": "自动化评测数据集与虚拟回放",
                "body_markdown": "datasets, graders, judges, virtual replayer.",
                "metadata": {
                    "theme_slug": "ai-evals-and-virtual-replayer",
                    "theme_label": "AI 系统自动化评测体系",
                    "commits_30d": 6,
                    "commits_7d": 4,
                    "sample_subjects": ["feat(evals): add datasets, graders, judges, replayer"],
                },
                "content_hash": "g3",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "exp:qa:EXP-TX-01",
                "ingestor": "experience",
                "source_kind": "experience_entry",
                "title": "事务内先查后改同表必须统一绑定当前事务与禁用 ES 防止自死锁",
                "source_ref": "experiences/qa#EXP-TX-01",
                "published_at": "2026-12-23",
                "updated_at": "2026-12-23",
                "domain": "backend-distributed",
                "tags": ["jooq", "deadlock", "es", "事务"],
                "summary": "同一事务内禁用 ES 防止自死锁",
                "body_markdown": "jOOQ 事务内先查后改禁止走 ES 延迟查询，避免自死锁与投影漂移。",
                "metadata": {
                    "severity": "critical",
                    "category": "data-fidelity",
                    "miss_pattern": "事务内走 ES 漏查后另开连接死锁",
                    "must_check": "统一绑定事务 DSL 并禁用 ES 读后写",
                },
                "content_hash": "g4",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "exp:ops:EXP-NOISE-01",
                "ingestor": "experience",
                "source_kind": "experience_entry",
                "title": "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)",
                "source_ref": "experiences/ops#EXP-NOISE-01",
                "published_at": "2026-12-24",
                "updated_at": "2026-12-24",
                "domain": "testing-qa",
                "tags": ["jest", "ops-triage"],
                "summary": "回归验证命令: ./node_modules/.bin/jest --no-coverage",
                "body_markdown": "回归验证命令: ./node_modules/.bin/jest --no-coverage",
                "metadata": {
                    "severity": "high",
                    "category": "ops-triage",
                    "miss_pattern": "auto command",
                    "must_check": "回归验证命令: ./node_modules/.bin/jest --no-coverage",
                },
                "content_hash": "g-noise",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
            {
                "source_id": "exp:qa:EXP-UI-01",
                "ingestor": "experience",
                "source_kind": "experience_entry",
                "title": "高层弹窗内弹出二级浮层必须做 elementFromPoint 防遮挡断言",
                "source_ref": "experiences/qa#EXP-UI-01",
                "published_at": "2026-12-24",
                "updated_at": "2026-12-24",
                "domain": "frontend-ui",
                "tags": ["overlay", "z-index", "elementfrompoint", "anti-bypass"],
                "summary": "防遮挡断言",
                "body_markdown": "二级浮层 z-index 与 elementFromPoint 校验。",
                "metadata": {
                    "severity": "critical",
                    "category": "overlay-lifecycle",
                    "miss_pattern": "未校验二级弹窗是否被遮挡",
                    "must_check": "使用 elementFromPoint 验证弹层真实可点",
                },
                "content_hash": "g5",
                "sanitized_redactions": 0,
                "redactions_map": {},
            },
        ]
        for it in items:
            self.store.upsert_source(it)

    def test_weekly_review_generator(self) -> None:
        res = generate_weekly_review(
            self.config, self.store, days=7, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        out_file = Path(res["file_path"])
        self.assertTrue(out_file.exists())
        self.assertGreaterEqual(res["reflection_chars"], 220)
        self.assertLessEqual(res["reflection_chars"], 420)
        content = out_file.read_text(encoding="utf-8")
        self.assertIn("## 300 字个人感悟", content)
        self.assertIn("## 四、下周聚焦建议", content)

    def test_blog_ideas_eliminates_ghost_drafts_preserves_human_draft_and_matches_slugs(self) -> None:
        # Place a hand-written human draft in vault/drafts/
        drafts_dir = self.config.vault_dir / "drafts"
        drafts_dir.mkdir(parents=True, exist_ok=True)
        human_draft = drafts_dir / "my-handwritten-draft.md"
        human_content = (
            "---\n"
            'type: "Draft"\n'
            'id: "draft/my-handwritten-draft"\n'
            'slug: "my-handwritten-draft"\n'
            'title: "我的手写专栏草稿"\n'
            'managed_by: "human"\n'
            "locked: false\n"
            "---\n\n# 我的手写专栏草稿\n\n手写初稿绝不可被删。\n"
        )
        human_draft.write_text(human_content, encoding="utf-8")

        # Run 1 with top_outlines=3
        res1 = generate_blog_ideas(
            self.config, self.store, top_outlines=3, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        self.assertEqual(len(res1["outlines"]), 3)
        self.assertEqual(res1["outlines"][0]["slug"], "llm-structured-output-grounding")

        # Adjacent Aster matching via metadata.slug must find "让助手看懂共享屏幕" for multimodal topic!
        pool_text = Path(res1["pool_file"]).read_text(encoding="utf-8")
        self.assertIn("让助手看懂共享屏幕", pool_text)

        # Run 2 with top_outlines=1 -> old outlines #2 and #3 MUST be purged from BOTH disk & SQLite!
        res2 = generate_blog_ideas(
            self.config, self.store, top_outlines=1, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        self.assertEqual(len(res2["outlines"]), 1)
        self.assertEqual(res2["preserved_human_drafts"], 1)

        # Human draft MUST survive on disk AND remain indexed in SQLite
        self.assertTrue(human_draft.exists())
        self.assertEqual(human_draft.read_text(encoding="utf-8"), human_content)

        # Zero ghost drafts in SQLite! Only pool + 1 outline + 1 human draft = 3 drafts
        db_drafts = self.store.list_wiki_pages(page_type="draft")
        self.assertEqual(len(db_drafts), 3)
        for d in db_drafts:
            self.assertTrue((self.config.vault_dir / d["file_path"]).exists())

    def test_pitfalls_checklist_domain_allowlist_and_noise_filtering(self) -> None:
        all_res = generate_pitfalls_checklist(
            self.config, self.store, domain=None, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        all_md = Path(all_res["file_path"]).read_text(encoding="utf-8")
        self.assertIn("- [ ]", all_md)
        # Auto-command noise MUST be excluded from actionable PR checklist
        self.assertNotIn("[CONTRACT-CHECK]", all_md)

        dom_res = generate_pitfalls_checklist(
            self.config,
            self.store,
            domain="backend-distributed",
            reference_date=date(2026, 12, 26),
            sanitizer=self.san,
        )
        self.assertEqual(dom_res["domain"], "backend-distributed")
        self.assertEqual(dom_res["domains_covered"], ["backend-distributed"])

        # Path traversal & unknown domain MUST raise ValueError
        for bad_domain in ("../../etc/passwd", "../INDEX", "ai-agent/../../x", "nonexistent-domain", "AI_AGENT;rm"):
            with self.assertRaises(ValueError, msg=f"Should reject domain {bad_domain!r}"):
                generate_pitfalls_checklist(
                    self.config, self.store, domain=bad_domain, reference_date=date(2026, 12, 26), sanitizer=self.san
                )


if __name__ == "__main__":
    unittest.main()
