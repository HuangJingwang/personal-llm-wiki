"""Tests for all 4 read-only incremental ingestors, weighted infer_domain, and commit theme scoring."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from wiki_engine.ingestors.aster_ingestor import AsterIngestor
from wiki_engine.ingestors.base import infer_domain
from wiki_engine.ingestors.experience_ingestor import ExperienceIngestor
from wiki_engine.ingestors.git_theme_ingestor import GitThemeIngestor, classify_commit_theme
from wiki_engine.ingestors.inbox_ingestor import InboxIngestor
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.store import WikiStore


class TestIngestors(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = WikiStore(self.root / "wiki.db")
        self.san = Sanitizer(
            extra_internal_domains=["corp-demo.example"],
            codename_replacements={"acme-client": "desktop-client", "acme-server": "backend-server"},
            extra_internal_routes=["internalRpc"],
            extra_regex_rules=[
                {"category": "internal_codename", "pattern": r"\bac-(modal|select)\b", "replacement": r"ui-\1"}
            ],
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_weighted_infer_domain_respects_boundaries_and_explicit_domain(self) -> None:
        # Word boundary: "--no-coverage" must NOT match "rag" -> knowledge-architecture
        dom_jest = infer_domain(
            "回归验证命令: ./node_modules/.bin/jest --runInBand --no-coverage",
            tags=["ops-triage"],
            title="Angular 定向 Jest 契约单测 (12 套件)",
        )
        self.assertEqual(dom_jest, "testing-qa")

        # Backend transaction + ES deadlock must classify as backend-distributed (NOT security-auth)
        dom_tx = infer_domain(
            "同一数据库事务内执行读写必须绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁。脱敏实践背景仅作参考。",
            tags=["data-fidelity", "jooq", "deadlock"],
            title="事务内先查后改同表必须统一绑定事务与禁用 ES 防止自死锁",
            category="data-fidelity",
        )
        self.assertEqual(dom_tx, "backend-distributed")

        # Explicit valid domain always wins
        dom_explicit = infer_domain(
            "关于 OpenFGA 和权限模型的一段说明",
            tags=["OpenFGA"],
            title="权限说明",
            explicit_domain="backend-distributed",
        )
        self.assertEqual(dom_explicit, "backend-distributed")

    def test_aster_ingestor_and_incremental_idempotency(self) -> None:
        aster_file = self.root / "public-content.json"
        posts = [
            {
                "slug": "rag-to-okf-02-part-3",
                "type": "post",
                "title": "从 RAG 到 OKF 0.2（下）",
                "publishedAt": "2026-09-17",
                "summary": "LLM Wiki 与 OKF 0.2 格式约定",
                "tags": ["OKF", "LLM Wiki"],
                "bodyMarkdown": (
                    "# OKF\n编译型知识库，参考 https://docs.langchain.com/oss/python/langgraph "
                    "脱敏测试 https://pre.corp-demo.example/x"
                ),
            },
            {
                "slug": "qq-fish",
                "type": "project",
                "title": "伴随式 Agent 长期记忆实践",
                "publishedAt": "2026-11-16",
                "summary": "长期记忆实践",
                "tags": ["Agent", "长期记忆"],
                "bodyMarkdown": "# Companion\n支持长期记忆。",
            },
        ]
        aster_file.write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")

        ing = AsterIngestor(self.store, self.san)
        s1 = ing.ingest(aster_file)
        self.assertEqual(s1.inserted, 2)
        self.assertEqual(s1.skipped, 0)
        self.assertEqual(s1.total_redactions, 1)

        # External file was never modified (read-only discipline)
        self.assertIn("pre.corp-demo.example", aster_file.read_text(encoding="utf-8"))
        # Stored version must be sanitized AND keep docs.langchain.com intact!
        stored = self.store.get_source("aster:rag-to-okf-02-part-3")
        self.assertIsNotNone(stored)
        self.assertNotIn("corp-demo.example", stored["body_markdown"])
        self.assertIn("https://docs.langchain.com/oss/python/langgraph", stored["body_markdown"])

        # Re-run unchanged -> 100% skipped
        s2 = ing.ingest(aster_file)
        self.assertEqual(s2.inserted, 0)
        self.assertEqual(s2.updated, 0)
        self.assertEqual(s2.skipped, 2)

        # Modify one post -> 1 updated, 1 skipped
        posts[0]["summary"] = "LLM Wiki 与 OKF 0.2 信任信号更新"
        aster_file.write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")
        s3 = ing.ingest(aster_file)
        self.assertEqual(s3.updated, 1)
        self.assertEqual(s3.skipped, 1)

    def test_experience_ingestor_prevents_template_self_pollution(self) -> None:
        exp_dir = self.root / "experiences"
        (exp_dir / "shared").mkdir(parents=True)
        (exp_dir / ".env").write_text("API_KEY=secret123456", encoding="utf-8")
        (exp_dir / "shared" / "general.json").write_text(
            json.dumps(
                {
                    "domain": "general",
                    "updatedAt": "2026-12-10",
                    "entries": [
                        {
                            "id": "EXP-001",
                            "domain": "general",
                            "category": "overlay-lifecycle",
                            "severity": "critical",
                            "title": "二级 ac-modal 必须做 elementFromPoint 断言",
                            "missPattern": "acme-client 弹窗被遮挡 http://10.1.2.3:8080/app",
                            "mustCheck": "检查 /internalRpc/view/list 与 elementFromPoint",
                            "evidence": "桌面端复现记录",
                            "tags": ["overlay", "z-index"],
                            "createdAt": "2026-12-10",
                        },
                        {
                            "id": "EXP-TX-01",
                            "domain": "template-center",
                            "category": "data-fidelity",
                            "severity": "high",
                            "title": "事务内先查后改同表必须统一绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁",
                            "missPattern": "事务内走 ES 查询导致重复插入和自死锁",
                            "mustCheck": "统一绑定事务 DSL 并设置 .useEs(false)",
                            "evidence": "模板套用并发压测复现",
                            "tags": ["jooq", "deadlock", "es"],
                            "createdAt": "2026-12-10",
                        },
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (exp_dir / "custom-lesson.md").write_text(
            "---\ntitle: 自定义 Markdown 经验\ndate: 2026-12-11\ntags: [db]\n---\n\n"
            "# 自定义 Markdown 经验\n禁止 Bearer secretToken987654321 落盘。",
            encoding="utf-8",
        )

        ing = ExperienceIngestor(self.store, self.san)
        st = ing.ingest_directories([{"name": "demo-pack", "resolved_path": str(exp_dir)}])
        self.assertEqual(st.inserted, 3)
        self.assertGreaterEqual(st.total_redactions, 4)

        e1 = self.store.get_source("exp:demo-pack:EXP-001")
        self.assertIn("ui-modal", e1["title"])
        self.assertEqual(e1["domain"], "frontend-ui")
        self.assertNotIn("10.1.2.3", e1["body_markdown"])
        self.assertNotIn("acme-client", e1["body_markdown"].lower())
        self.assertNotIn("/internalRpc/", e1["body_markdown"])

        # Backend TX experience MUST stay in backend-distributed (NEVER hijacked to security-auth!)
        e_tx = self.store.get_source("exp:demo-pack:EXP-TX-01")
        self.assertEqual(e_tx["domain"], "backend-distributed")

        e2 = self.store.get_source("exp-md:demo-pack:custom-lesson")
        self.assertNotIn("secretToken987654321", e2["body_markdown"])

    def test_git_theme_ingestor_conventional_scope_and_subjects_only(self) -> None:
        # Conventional commit scope priority
        self.assertEqual(classify_commit_theme("feat(evals): add judge calibration runner")[0], "ai-evals-and-virtual-replayer")
        self.assertEqual(classify_commit_theme("feat(site): update hero section layout")[0], "knowledge-publishing-and-web")
        self.assertEqual(classify_commit_theme("feat(vision): add scroll settle detector")[0], "multimodal-vision-and-screen-capture")

        repo = self.root / "sample-repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "tester@example.com"], check=True, capture_output=True)

        (repo / "app.py").write_text("SECRET_NEVER_READ = 'TOP_SECRET_VALUE_999'\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-m", "feat(ai-core): add strict json_schema fallback for acme-server"],
            check=True,
            capture_output=True,
        )
        (repo / "app.py").write_text("x = 2\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-m", "data: sync leetcode progress"],
            check=True,
            capture_output=True,
        )

        ing = GitThemeIngestor(self.store, self.san)
        st = ing.ingest_repos(
            [{"alias": "demo-ai", "resolved_path": str(repo)}],
            reference_date=date.today(),
        )
        self.assertGreaterEqual(st.inserted, 2)
        all_sources = self.store.list_sources(ingestor="git_theme")
        combined = "\n".join(s["body_markdown"] for s in all_sources)
        self.assertIn("json_schema fallback", combined)
        self.assertNotIn("TOP_SECRET_VALUE_999", combined)
        self.assertNotIn("sync leetcode", combined)
        self.assertNotIn("acme-server", combined)

    def test_inbox_ingestor(self) -> None:
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "2026-12-26-reading.md").write_text(
            "---\ntitle: 读书笔记\ndate: 2026-12-26\ntags: [OKF, 复盘]\ntype: reflection\n---\n\n# 读书笔记\n内容摘要。",
            encoding="utf-8",
        )
        (inbox / ".env").write_text("TOKEN=abc123456789", encoding="utf-8")

        ing = InboxIngestor(self.store, self.san)
        st = ing.ingest(inbox)
        self.assertEqual(st.inserted, 1)
        rec = self.store.get_source("inbox:2026-12-26-reading")
        self.assertEqual(rec["source_kind"], "inbox_reflection")
        self.assertEqual(rec["published_at"], "2026-12-26")


if __name__ == "__main__":
    unittest.main()
