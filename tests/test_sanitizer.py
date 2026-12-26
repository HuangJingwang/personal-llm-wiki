"""Tests for multi-layer Sanitizer & leak-prevention redlines."""

from __future__ import annotations

import unittest
from pathlib import Path

from wiki_engine.sanitizer import Sanitizer, is_forbidden_path


class TestSanitizer(unittest.TestCase):
    def setUp(self) -> None:
        self.san = Sanitizer(
            extra_internal_domains=["corp-demo.example"],
            extra_codenames=["secretproj"],
        )

    def test_redacts_intranet_domains_and_private_ips(self) -> None:
        raw = (
            "Connect to https://api.pre.yundiz.com/v1/health or http://svc.corp-demo.example:8080/x, "
            "metrics at 10.24.5.12:9090, 172.18.0.4, 192.168.1.99, and internal.corp."
        )
        res = self.san.sanitize_text(raw)
        self.assertNotIn("yundiz.com", res.text)
        self.assertNotIn("corp-demo.example", res.text)
        self.assertNotIn("10.24.5.12", res.text)
        self.assertNotIn("172.18.0.4", res.text)
        self.assertNotIn("192.168.1.99", res.text)
        self.assertNotIn("internal.corp", res.text)
        self.assertGreaterEqual(res.counts.get("intranet_domain", 0), 3)
        self.assertGreaterEqual(res.counts.get("private_ip", 0), 3)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_redacts_tokens_cookies_jwts_and_passwords(self) -> None:
        raw = (
            "Authorization: Bearer abcdef1234567890TOKEN\n"
            "Cookie: SESSIONID=xyz987; theme=dark\n"
            "jwt=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV\n"
            "OPENAI_KEY=sk-proj1234567890abcdef123456\n"
            "gh=ghp_1234567890abcdefghij1234567890\n"
            "password=SuperSecretValue99"
        )
        res = self.san.sanitize_text(raw)
        for secret in (
            "abcdef1234567890TOKEN",
            "SESSIONID=xyz987",
            "eyJhbGciOiJIUzI1NiJ9",
            "sk-proj1234567890abcdef123456",
            "ghp_1234567890abcdefghij1234567890",
            "SuperSecretValue99",
        ):
            self.assertNotIn(secret, res.text)
        self.assertGreaterEqual(res.counts.get("auth_secret", 0), 5)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_redacts_local_paths_internal_routes_and_codenames(self) -> None:
        raw = (
            "Local path /Users/zqyl-kaifa/projects/cses-client and "
            "route /taskManage/task/readTaskList with cs-modal and CSES-ops-panel, "
            "check CHK-ANGULAR-JEST-CONTRACTS in secretproj."
        )
        res = self.san.sanitize_text(raw)
        self.assertNotIn("zqyl-kaifa", res.text)
        self.assertNotIn("/Users/", res.text)
        self.assertNotIn("/taskManage/", res.text)
        self.assertNotIn("cs-modal", res.text)
        self.assertNotIn("CSES", res.text.upper())
        self.assertNotIn("CHK-ANGULAR-JEST-CONTRACTS", res.text)
        self.assertNotIn("secretproj", res.text)
        self.assertIn("ui-modal", res.text)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_redacts_personal_pii_while_preserving_example_emails(self) -> None:
        raw = "Contact alice.dev@realcompany.io or 13812345678; demo user@example.com."
        res = self.san.sanitize_text(raw)
        self.assertNotIn("alice.dev@realcompany.io", res.text)
        self.assertNotIn("13812345678", res.text)
        self.assertIn("user@example.com", res.text)
        self.assertEqual(res.counts.get("pii_contact"), 2)

    def test_audit_detects_residual_leaks(self) -> None:
        dirty = "Do not leak api.yundiz.com or 192.168.10.5 or /Users/alice/docs or cses-server."
        leaks = self.san.audit_text_for_leaks(dirty)
        cats = {lk["category"] for lk in leaks}
        self.assertIn("intranet_domain", cats)
        self.assertIn("private_ip", cats)
        self.assertIn("local_path", cats)
        self.assertIn("internal_codename", cats)

    def test_forbidden_paths_are_blocked(self) -> None:
        for p in (
            ".env",
            ".env.production",
            "id_rsa",
            "certs/server.pem",
            "secrets/api_key.json",
            "src/Main.java",
            "app/service.py",
            "web/component.ts",
        ):
            self.assertTrue(is_forbidden_path(Path(p)), f"Should block {p}")

        for ok in ("public-content.json", "inbox/note.md", "experiences/shared/general.json"):
            self.assertFalse(is_forbidden_path(Path(ok)), f"Should allow {ok}")


if __name__ == "__main__":
    unittest.main()
