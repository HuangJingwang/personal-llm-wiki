"""Multi-layer Privacy & Sanitization Pipeline for Personal OKF / LLM Wiki.

Strictly strips intranet domains, private IPs, credentials/tokens/cookies,
private local user paths, proprietary repository module paths, internal
company codenames, and personal contact PII before anything enters SQLite
or the compiled Markdown vault.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Pattern, Tuple, Union


# Filenames / extensions that must NEVER be read by any ingestor.
FORBIDDEN_FILENAME_PATTERNS: Tuple[Pattern[str], ...] = (
    re.compile(r"^\.env(\..+)?$", re.IGNORECASE),
    re.compile(r".*\.(pem|key|p12|pfx|jks|keystore|kdbx|crt|cer|der)$", re.IGNORECASE),
    re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r".*(secret|credential|password|passwd|private[_-]?key|kubeconfig).*", re.IGNORECASE),
    re.compile(r"^\.npmrc$|^\.pypirc$|^\.netrc$|^\.git-credentials$", re.IGNORECASE),
)

FORBIDDEN_SOURCE_EXTENSIONS = frozenset(
    {
        ".py",
        ".java",
        ".kt",
        ".kts",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".go",
        ".rs",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cs",
        ".rb",
        ".php",
        ".swift",
        ".m",
        ".mm",
        ".scala",
        ".sql",
        ".sh",
        ".zsh",
        ".bash",
        ".ps1",
        ".bat",
    }
)


def is_forbidden_path(path: Union[str, Path], allow_code_files: bool = False) -> bool:
    """Return True if a path looks like a secret/env file or disallowed source code."""
    p = Path(path)
    name = p.name
    for pat in FORBIDDEN_FILENAME_PATTERNS:
        if pat.match(name):
            return True
    # Also block anything inside sensitive hidden directories
    lower_parts = {part.lower() for part in p.parts}
    if lower_parts & {".ssh", ".aws", ".gnupg", ".kube", "secrets"}:
        return True
    if not allow_code_files and p.suffix.lower() in FORBIDDEN_SOURCE_EXTENSIONS:
        return True
    return False


@dataclass
class SanitizeResult:
    text: str
    total_redactions: int = 0
    counts: Dict[str, int] = field(default_factory=dict)

    def merge_stats(self, other: "SanitizeResult") -> None:
        self.total_redactions += other.total_redactions
        for k, v in other.counts.items():
            self.counts[k] = self.counts.get(k, 0) + v


Replacement = Union[str, Callable[[re.Match], str]]


class Sanitizer:
    """Deterministic, auditable privacy & enterprise-decoupling sanitizer."""

    def __init__(
        self,
        extra_internal_domains: Optional[Iterable[str]] = None,
        extra_codenames: Optional[Iterable[str]] = None,
    ) -> None:
        self.extra_internal_domains = [
            d.strip().lower() for d in (extra_internal_domains or []) if d and d.strip()
        ]
        self.extra_codenames = [
            c.strip() for c in (extra_codenames or []) if c and c.strip()
        ]
        self._rules: List[Tuple[str, Pattern[str], Replacement]] = self._compile_rules()

    def _compile_rules(self) -> List[Tuple[str, Pattern[str], Replacement]]:
        rules: List[Tuple[str, Pattern[str], Replacement]] = []

        # 1. Credentials, Bearer tokens, Cookies, JWTs, API Keys
        rules.extend(
            [
                (
                    "auth_secret",
                    re.compile(
                        r"(?i)\b(authorization\s*:\s*bearer|bearer)\s+[A-Za-z0-9._~+/=-]{8,}"
                    ),
                    "<REDACTED_BEARER_TOKEN>",
                ),
                (
                    "auth_secret",
                    re.compile(r"(?i)\b(?:set-cookie|cookie)\s*:\s*[^\r\n;\"'`]+(?:;\s*[^\r\n\"'`]+)*"),
                    "<REDACTED_COOKIE>",
                ),
                (
                    "auth_secret",
                    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
                    "<REDACTED_JWT>",
                ),
                (
                    "auth_secret",
                    re.compile(
                        r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
                    ),
                    "<REDACTED_API_KEY>",
                ),
                (
                    "auth_secret",
                    re.compile(
                        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|app[_-]?secret|password|passwd|pwd|secret[_-]?key|private[_-]?key)\s*([:=])\s*['\"]?([^\s'\",;}{]{4,})['\"]?"
                    ),
                    lambda m: f"{m.group(1)}{m.group(2)}<REDACTED_SECRET>",
                ),
            ]
        )

        # 2. Intranet domains (always includes yundiz.com + corporate TLDs + configured domains)
        domain_list = ["yundiz.com"] + [
            d for d in self.extra_internal_domains if d != "yundiz.com"
        ]
        escaped_domains = "|".join(re.escape(d) for d in domain_list)
        rules.extend(
            [
                (
                    "intranet_domain",
                    re.compile(
                        rf"(?i)https?://(?:[a-z0-9-]+\.)*(?:{escaped_domains})(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    "<REDACTED_INTERNAL_URL>",
                ),
                (
                    "intranet_domain",
                    re.compile(
                        rf"(?i)\b(?:[a-z0-9-]+\.)*(?:{escaped_domains})\b(?::\d+)?"
                    ),
                    "<REDACTED_INTERNAL_DOMAIN>",
                ),
                (
                    "intranet_domain",
                    re.compile(
                        r"(?i)https?://[a-z0-9.-]+\.(?:corp|internal|intranet|lan|localdomain|intra)(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    "<REDACTED_INTERNAL_URL>",
                ),
                (
                    "intranet_domain",
                    re.compile(
                        r"(?i)\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:corp|internal|intranet|lan|localdomain|intra)\b(?::\d+)?"
                    ),
                    "<REDACTED_INTERNAL_DOMAIN>",
                ),
            ]
        )

        # 3. Private / Internal IPv4 addresses (RFC1918, CGNAT, local internal tool ports)
        rules.extend(
            [
                (
                    "private_ip",
                    re.compile(
                        r"(?i)https?://(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}|192\.168(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    "<REDACTED_INTERNAL_URL>",
                ),
                (
                    "private_ip",
                    re.compile(
                        r"(?<![.\d])(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}|192\.168(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})(?::\d+)?(?![.\d])"
                    ),
                    "<REDACTED_INTERNAL_IP>",
                ),
                (
                    "private_ip",
                    re.compile(r"(?i)https?://127\.0\.0\.1:(?:4768|8787)(?:/[^\s)\"'`<>]*)?"),
                    "<LOCAL_TOOL_ENDPOINT>",
                ),
            ]
        )

        # 4. Private local user paths & workstation usernames
        rules.extend(
            [
                (
                    "local_path",
                    re.compile(r"/Users/[A-Za-z0-9._-]+(?:/[^\s)\"'`<>|,]*)?"),
                    "<REDACTED_LOCAL_PATH>",
                ),
                (
                    "local_path",
                    re.compile(r"/home/[A-Za-z0-9._-]+(?:/[^\s)\"'`<>|,]*)?"),
                    "<REDACTED_LOCAL_PATH>",
                ),
                (
                    "local_path",
                    re.compile(r"[A-Za-z]:\\Users\\[^\s)\"'`<>|,]+"),
                    "<REDACTED_LOCAL_PATH>",
                ),
                (
                    "local_path",
                    re.compile(r"(?i)\bzqyl(?:-[a-z0-9_-]+)?\b"),
                    "<LOCAL_USER>",
                ),
            ]
        )

        # 5. Deep proprietary internal module source paths & internal API routes
        rules.extend(
            [
                (
                    "internal_path",
                    re.compile(
                        r"(?:~|\.)?/(?:app/meeting-host|meeting/src|orientation/src|packages/[a-z0-9_-]+/src)/[^\s)\"'`<>|,]+"
                    ),
                    "<INTERNAL_MODULE_PATH>",
                ),
                (
                    "internal_path",
                    re.compile(
                        r"/(?:taskManage|templateCenter|folder/workItem)(?:/[A-Za-z0-9_.-]+)*"
                    ),
                    "<INTERNAL_API_ROUTE>",
                ),
            ]
        )

        # 6. Internal company / tool codenames generalized into portable engineering vocabulary
        rules.extend(
            [
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-ops-panel\b"),
                    "ops-workbench",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-test-platform(?:-abcde)?\b"),
                    "e2e-test-platform",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-meeting-k6\b"),
                    "meeting-k6-suite",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-client\b"),
                    "desktop-client",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-server\b"),
                    "backend-server",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-task-list-view\b"),
                    "task-list-view",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses-vectra-[a-z0-9-]+\b"),
                    "template-persistence-module",
                ),
                (
                    "internal_codename",
                    re.compile(r"(?i)\bcses(?:-[a-z0-9_]+)?\b"),
                    "workspace-platform",
                ),
                (
                    "internal_codename",
                    re.compile(r"\bcs-(modal|select|dropdown|popover|drawer)([-\w]*)\b"),
                    lambda m: f"ui-{m.group(1)}{m.group(2)}",
                ),
                (
                    "internal_codename",
                    re.compile(r"\bCHK-[A-Z0-9-]+\b"),
                    "CONTRACT-CHECK",
                ),
            ]
        )

        # Dynamic extra codenames from config
        for codename in self.extra_codenames:
            if codename.lower() in {"cses"}:
                continue
            rules.append(
                (
                    "internal_codename",
                    re.compile(rf"(?i)\b{re.escape(codename)}\b"),
                    "<INTERNAL_PROJECT>",
                )
            )

        # 7. Personal PII (emails outside obvious example domains, CN mobile numbers)
        rules.extend(
            [
                (
                    "pii_contact",
                    re.compile(
                        r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b|example\.org\b|users\.noreply\.github\.com\b|local\.dev\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
                    ),
                    "<REDACTED_EMAIL>",
                ),
                (
                    "pii_contact",
                    re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
                    "<REDACTED_PHONE>",
                ),
            ]
        )

        return rules

    def sanitize_text(self, text: str) -> SanitizeResult:
        """Sanitize text and return cleaned text plus per-category redaction statistics."""
        if not text:
            return SanitizeResult(text="", total_redactions=0, counts={})

        cleaned = text
        counts: Dict[str, int] = {}
        total = 0

        for category, pattern, replacement in self._rules:
            cleaned, n = pattern.subn(replacement, cleaned)
            if n > 0:
                counts[category] = counts.get(category, 0) + n
                total += n

        return SanitizeResult(text=cleaned, total_redactions=total, counts=counts)

    def sanitize_list(self, items: Iterable[str]) -> Tuple[List[str], SanitizeResult]:
        """Sanitize a sequence of strings and return aggregated stats."""
        cleaned_items: List[str] = []
        agg = SanitizeResult(text="")
        for item in items:
            res = self.sanitize_text(str(item))
            cleaned_items.append(res.text)
            agg.merge_stats(res)
        return cleaned_items, agg

    def audit_text_for_leaks(self, text: str) -> List[Dict[str, str]]:
        """Verify compiled vault content contains zero residual sensitive leaks."""
        findings: List[Dict[str, str]] = []
        if not text:
            return findings

        leak_checks: List[Tuple[str, Pattern[str]]] = [
            ("intranet_domain", re.compile(r"(?i)\b[a-z0-9.-]*yundiz\.com\b")),
            (
                "intranet_domain",
                re.compile(r"(?i)\b[a-z0-9.-]+\.(?:corp|internal|intranet|lan)\b"),
            ),
            (
                "private_ip",
                re.compile(
                    r"(?<![.\d])(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}|192\.168(?:\.\d{1,3}){2})(?![.\d])"
                ),
            ),
            (
                "auth_secret",
                re.compile(
                    r"(?i)(?:\bbearer\s+[A-Za-z0-9._~+/=-]{12,}|\bsk-[A-Za-z0-9_-]{16,}|\bghp_[A-Za-z0-9]{20,}|\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})"
                ),
            ),
            ("local_path", re.compile(r"/Users/[A-Za-z0-9._-]+/")),
            ("local_path", re.compile(r"(?i)\bzqyl(?:-kaifa)?\b")),
            ("internal_codename", re.compile(r"(?i)\bcses(?:-[a-z0-9_]+)?\b")),
            ("internal_path", re.compile(r"/(?:taskManage|templateCenter)/[A-Za-z0-9_.-]+")),
        ]
        for domain in self.extra_internal_domains:
            if domain != "yundiz.com":
                leak_checks.append(
                    ("intranet_domain", re.compile(rf"(?i)\b[a-z0-9.-]*{re.escape(domain)}\b"))
                )

        for category, pat in leak_checks:
            for match in pat.finditer(text):
                snippet = match.group(0)
                if len(snippet) > 48:
                    snippet = snippet[:45] + "..."
                findings.append({"category": category, "match": snippet})
        return findings
