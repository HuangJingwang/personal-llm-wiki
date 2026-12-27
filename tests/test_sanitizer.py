"""Tests for multi-layer Sanitizer: precision guards, high-risk rules, and leak-audit parity."""

from __future__ import annotations

import unittest
from pathlib import Path

from wiki_engine.sanitizer import Sanitizer, is_forbidden_path


class TestSanitizer(unittest.TestCase):
    def setUp(self) -> None:
        self.san = Sanitizer(
            extra_internal_domains=["corp-demo.example"],
            extra_codenames=["secretproj"],
            codename_replacements={
                "acme-ops-panel": "ops-workbench",
                "acme-client": "desktop-client",
                "acme-server": "backend-server",
            },
            extra_internal_routes=["internalRpc", "privateApi/workItem"],
            extra_usernames=["devuser"],
            extra_regex_rules=[
                {
                    "category": "internal_codename",
                    "pattern": r"\bac-(modal|select|dropdown)([-\w]*)\b",
                    "replacement": r"ui-\1\2",
                },
                {
                    "category": "internal_codename",
                    "pattern": r"\bCHK-[A-Z0-9-]+\b",
                    "replacement": "CONTRACT-CHECK",
                },
            ],
        )

    def test_redacts_intranet_domains_and_private_ipv4_and_ipv6_ula(self) -> None:
        raw = (
            "Connect to https://api.pre.corp-demo.example/v1/health or http://svc.corp-demo.example:8080/x, "
            "metrics at 10.24.5.12:9090, 172.18.0.4, 192.168.1.99, fd00::1, http://[fd12:3456:789a::1]:8080/v1, "
            "and internal.corp."
        )
        res = self.san.sanitize_text(raw)
        for leak in (
            "corp-demo.example",
            "10.24.5.12",
            "172.18.0.4",
            "192.168.1.99",
            "fd00::1",
            "fd12:3456:789a::1",
            "internal.corp",
        ):
            self.assertNotIn(leak, res.text)
        self.assertGreaterEqual(res.counts.get("intranet_domain", 0), 3)
        self.assertGreaterEqual(res.counts.get("private_ip", 0), 5)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_zero_false_positives_for_public_docs_jdk_zhihu_github_and_code_literals(self) -> None:
        raw = (
            "Read https://docs.langchain.com/oss/python/integrations/splitters and "
            "https://reference.langchain.com/python/langchain-classic. "
            "JVM flag: --add-exports java.base/jdk.internal.vm=ALL-UNNAMED and io.netty.util.internal. "
            "Article: https://zhuanlan.zhihu.com/p/19123456789 and "
            "https://link.example.org/?target=https%3A%2F%2Fzhuanlan.zhihu.com%2Fp%2F15480029393. "
            "Source: https://github.com/org/repo/blob/abc123/packages/server/src/core/graph.ts#L10-L20. "
            "Code literals: password=None, password: null, password = False, password=True, password=\"\", api_key=''."
        )
        res = self.san.sanitize_text(raw)
        self.assertEqual(res.total_redactions, 0, f"Unexpected redactions: {res.counts} -> {res.text}")
        self.assertEqual(res.text, raw)
        self.assertEqual(self.san.audit_text_for_leaks(raw), [])

    def test_redacts_high_risk_secrets_basic_pem_uri_cloud_keys_and_headers(self) -> None:
        raw = (
            "Authorization: Bearer abcdef1234567890TOKEN\n"
            "Authorization: Basic dXNlcjpzZWNyZXRwYXNzMTIz\n"
            "Cookie: SESSIONID=xyz987; theme=dark\n"
            "jwt=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV\n"
            "OPENAI_KEY=sk-proj1234567890abcdef123456\n"
            "gh=ghp_1234567890abcdefghij1234567890\n"
            "aliyun=LTAI5tAbCdEfGhIjKlMnOpQr\n"
            "gitlab=glpat-aBcDeFgHiJkLmNoPqRsT123\n"
            "google=AIzaSyDaGmWKa4JsXZ-HjGw7ISLn_3namBGqeQe\n"
            "x-api-key: myTopSecretHeaderKey999\n"
            "redis://:superRedisPass99@127.0.0.1:6379/0\n"
            "postgresql://admin:dbPassWord88@db.example.org:5432/app\n"
            "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA1234567890abcdef\n-----END RSA PRIVATE KEY-----\n"
            "password=SuperSecretValue99"
        )
        # Audit catches raw leaks before sanitization
        pre_leaks = self.san.audit_text_for_leaks(raw)
        self.assertGreaterEqual(len(pre_leaks), 12)

        res = self.san.sanitize_text(raw)
        for secret in (
            "abcdef1234567890TOKEN",
            "dXNlcjpzZWNyZXRwYXNzMTIz",
            "SESSIONID=xyz987",
            "eyJhbGciOiJIUzI1NiJ9",
            "sk-proj1234567890abcdef123456",
            "ghp_1234567890abcdefghij1234567890",
            "LTAI5tAbCdEfGhIjKlMnOpQr",
            "glpat-aBcDeFgHiJkLmNoPqRsT123",
            "AIzaSyDaGmWKa4JsXZ-HjGw7ISLn_3namBGqeQe",
            "myTopSecretHeaderKey999",
            "superRedisPass99",
            "dbPassWord88",
            "MIIEowIBAAKCAQEA1234567890abcdef",
            "SuperSecretValue99",
        ):
            self.assertNotIn(secret, res.text)
        self.assertIn("redis://:<REDACTED_URI_SECRET>@", res.text)
        self.assertIn("postgresql://admin:<REDACTED_URI_SECRET>@", res.text)
        self.assertIn("<REDACTED_PRIVATE_KEY>", res.text)
        self.assertIn("<REDACTED_BASIC_AUTH>", res.text)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_redacts_local_paths_internal_routes_and_configured_codenames(self) -> None:
        raw = (
            "Local path /Users/devuser-work/projects/acme-client and "
            "route /internalRpc/task/readList with /packages/internal-mod/src/app.ts, "
            "ac-modal, ACME-ops-panel, CHK-ANGULAR-JEST-CONTRACTS in secretproj."
        )
        res = self.san.sanitize_text(raw)
        self.assertNotIn("devuser-work", res.text)
        self.assertNotIn("/Users/", res.text)
        self.assertNotIn("/internalRpc/", res.text)
        self.assertNotIn("/packages/internal-mod/src/", res.text)
        self.assertNotIn("ac-modal", res.text)
        self.assertNotIn("acme-client", res.text.lower())
        self.assertNotIn("CHK-ANGULAR-JEST-CONTRACTS", res.text)
        self.assertNotIn("secretproj", res.text)
        self.assertIn("ui-modal", res.text)
        self.assertIn("ops-workbench", res.text)
        self.assertEqual(self.san.audit_text_for_leaks(res.text), [])

    def test_redacts_personal_pii_while_preserving_example_emails_and_url_ids(self) -> None:
        raw = (
            "Contact alice.dev@realcompany.io or 13812345678; demo user@example.com; "
            "see https://zhuanlan.zhihu.com/p/13987654321."
        )
        res = self.san.sanitize_text(raw)
        self.assertNotIn("alice.dev@realcompany.io", res.text)
        self.assertNotIn("13812345678", res.text)
        self.assertIn("user@example.com", res.text)
        self.assertIn("zhuanlan.zhihu.com/p/13987654321", res.text)
        self.assertEqual(res.counts.get("pii_contact"), 2)

    def test_audit_detects_residual_leaks_using_unified_ruleset(self) -> None:
        dirty = (
            "Leak api.corp-demo.example, 192.168.10.5, fd00::2, /Users/alice/docs, "
            "Authorization: Basic Zm9vOmJhcg==, redis://:pw1234@127.0.0.1:6379, acme-server."
        )
        leaks = self.san.audit_text_for_leaks(dirty)
        cats = {lk["category"] for lk in leaks}
        self.assertIn("intranet_domain", cats)
        self.assertIn("private_ip", cats)
        self.assertIn("local_path", cats)
        self.assertIn("auth_secret", cats)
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
