"""Tests for Weekly Review, Blog Ideas & Outlines, and Pitfalls Checklist generators."""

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
                "metadata": {},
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

    def test_blog_ideas_and_three_outlines(self) -> None:
        res = generate_blog_ideas(
            self.config, self.store, top_outlines=3, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        self.assertTrue(Path(res["pool_file"]).exists())
        self.assertEqual(len(res["outlines"]), 3)
        self.assertEqual(res["outlines"][0]["slug"], "llm-structured-output-grounding")
        for o in res["outlines"]:
            md = Path(o["file_path"]).read_text(encoding="utf-8")
            self.assertIn("## 标题备选", md)
            self.assertIn("## 读者阅读路径", md)
            self.assertIn("## 分章节论证骨架", md)
            self.assertIn("## 可复用配图与架构图规划", md)
            self.assertIn("practical-tech-writing", md)

    def test_pitfalls_checklist_all_and_filtered_domain(self) -> None:
        all_res = generate_pitfalls_checklist(
            self.config, self.store, domain=None, reference_date=date(2026, 12, 26), sanitizer=self.san
        )
        self.assertGreaterEqual(all_res["total_items"], 4)
        all_md = Path(all_res["file_path"]).read_text(encoding="utf-8")
        self.assertIn("- [ ]", all_md)

        dom_res = generate_pitfalls_checklist(
            self.config,
            self.store,
            domain="backend-distributed",
            reference_date=date(2026, 12, 26),
            sanitizer=self.san,
        )
        self.assertEqual(dom_res["domain"], "backend-distributed")
        self.assertGreaterEqual(dom_res["total_items"], 1)
        self.assertEqual(dom_res["domains_covered"], ["backend-distributed"])


if __name__ == "__main__":
    unittest.main()
