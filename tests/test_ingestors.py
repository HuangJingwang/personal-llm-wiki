"""Tests for all 4 read-only incremental ingestors and hash idempotency."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from wiki_engine.ingestors.aster_ingestor import AsterIngestor
from wiki_engine.ingestors.experience_ingestor import ExperienceIngestor
from wiki_engine.ingestors.git_theme_ingestor import GitThemeIngestor
from wiki_engine.ingestors.inbox_ingestor import InboxIngestor
from wiki_engine.sanitizer import Sanitizer
from wiki_engine.store import WikiStore


class TestIngestors(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = WikiStore(self.root / "wiki.db")
        self.san = Sanitizer()

    def tearDown(self) -> None:
        self.tmp.cleanup()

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
                "bodyMarkdown": "# OKF\n编译型知识库，脱敏测试 https://pre.yundiz.com/x",
            },
            {
                "slug": "qq-fish",
                "type": "project",
                "title": "大肥鱼伴随式 Agent",
                "publishedAt": "2026-11-16",
                "summary": "长期记忆实践",
                "tags": ["Agent", "长期记忆"],
                "bodyMarkdown": "# QQ Fish\n支持长期记忆。",
            },
        ]
        aster_file.write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")

        ing = AsterIngestor(self.store, self.san)
        s1 = ing.ingest(aster_file)
        self.assertEqual(s1.inserted, 2)
        self.assertEqual(s1.skipped, 0)
        self.assertEqual(s1.total_redactions, 1)

        # Ensure external file was never modified (read-only discipline)
        self.assertIn("pre.yundiz.com", aster_file.read_text(encoding="utf-8"))
        # Stored version must be sanitized
        stored = self.store.get_source("aster:rag-to-okf-02-part-3")
        self.assertIsNotNone(stored)
        self.assertNotIn("yundiz.com", stored["body_markdown"])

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

    def test_experience_ingestor_json_and_md_with_sanitization(self) -> None:
        exp_dir = self.root / "experiences"
        (exp_dir / "shared").mkdir(parents=True)
        # Forbidden .env file must be ignored/blocked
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
                            "title": "二级 cs-modal 必须做 elementFromPoint 断言",
                            "missPattern": "cses-client 弹窗被遮挡 http://10.1.2.3:8080/app",
                            "mustCheck": "检查 /taskManage/view/list 与 elementFromPoint",
                            "tags": ["overlay", "z-index"],
                            "createdAt": "2026-12-10",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (exp_dir / "custom-lesson.md").write_text(
            "---\ntitle: 自定义 Markdown 经验\ndate: 2026-12-11\ntags: [db]\n---\n\n# 自定义 Markdown 经验\n禁止 Bearer secretToken987654321 落盘。",
            encoding="utf-8",
        )

        ing = ExperienceIngestor(self.store, self.san)
        st = ing.ingest_directories([{"name": "demo-pack", "resolved_path": str(exp_dir)}])
        self.assertEqual(st.inserted, 2)
        self.assertGreaterEqual(st.total_redactions, 4)

        e1 = self.store.get_source("exp:demo-pack:EXP-001")
        self.assertNotIn("cs-modal", e1["title"])
        self.assertIn("ui-modal", e1["title"])
        self.assertNotIn("10.1.2.3", e1["body_markdown"])
        self.assertNotIn("cses", e1["body_markdown"].lower())
        self.assertNotIn("/taskManage/", e1["body_markdown"])

        e2 = self.store.get_source("exp-md:demo-pack:custom-lesson")
        self.assertNotIn("secretToken987654321", e2["body_markdown"])

    def test_git_theme_ingestor_reads_subjects_only(self) -> None:
        repo = self.root / "sample-repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "tester@example.com"], check=True, capture_output=True)

        # Put secret inside source code file to verify git_theme_ingestor NEVER reads file contents
        (repo / "app.py").write_text("SECRET_NEVER_READ = 'TOP_SECRET_VALUE_999'\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-m", "feat(ai-core): add strict json_schema fallback for cses-server"],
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
        self.assertNotIn("cses-server", combined)

    def test_inbox_ingestor(self) -> None:
        inbox = self.root / "inbox"
        inbox.mkdir()
        (inbox / "2026-12-26-reading.md").write_text(
            "---\ntitle: 读书笔记\ndate: 2026-12-26\ntags: [OKF, 复盘]\ntype: reflection\n---\n\n# 读书笔记\n内容摘要。",
            encoding="utf-8",
        )
        # Also drop a forbidden .env file to ensure it is skipped
        (inbox / ".env").write_text("TOKEN=abc123456789", encoding="utf-8")

        ing = InboxIngestor(self.store, self.san)
        st = ing.ingest(inbox)
        self.assertEqual(st.inserted, 1)
        rec = self.store.get_source("inbox:2026-12-26-reading")
        self.assertEqual(rec["source_kind"], "inbox_reflection")
        self.assertEqual(rec["published_at"], "2026-12-26")


if __name__ == "__main__":
    unittest.main()
