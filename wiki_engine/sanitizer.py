"""Multi-layer Privacy & Sanitization Pipeline for Personal OKF / LLM Wiki.

Enterprise-agnostic by default: all company-specific domains, usernames,
codenames, and internal routes are injected via gitignored `config.local.json`.
`sanitize_text()` and `audit_text_for_leaks()` share the exact same authoritative
rule set and false-positive guards.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Pattern, Tuple, Union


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

# Language / standard-library package namespaces that legitimately end with `.internal`
LANGUAGE_INTERNAL_PREFIXES: Tuple[str, ...] = (
    "jdk.internal",
    "java.internal",
    "javax.internal",
    "sun.internal",
    "com.sun.internal",
    "io.netty.util.internal",
    "io.grpc.internal",
    "kotlin.internal",
    "scala.internal",
    "android.internal",
    "androidx.internal",
    "org.apache.",
    "com.google.",
    "org.ietf.",
    "org.omg.",
)

# Code literals / type names / placeholders that must NOT be redacted as secrets
SAFE_SECRET_LITERALS = frozenset(
    {
        "",
        "null",
        "none",
        "nil",
        "true",
        "false",
        "undefined",
        "empty",
        "string",
        "str",
        "int",
        "integer",
        "bool",
        "boolean",
        "number",
        "object",
        "any",
        "optional",
        "required",
        "redacted",
        "placeholder",
        "example",
        "changeme",
        "your_api_key",
        "your-api-key",
        "your_token",
        "your-token",
        "xxx",
        "xxxx",
        "****",
        "env",
    }
)

URL_SPAN_RE = re.compile(
    r"https?://[^\s)\"'`<>]+|[a-z0-9.-]+\.[a-z]{2,}(?:/|%2F)[^\s)\"'`<>]+",
    re.IGNORECASE,
)

PUBLIC_FORGE_URL_RE = re.compile(
    r"https?://(?:github\.com|raw\.githubusercontent\.com|gitlab\.com|bitbucket\.org)/[^\s)\"'`<>]+",
    re.IGNORECASE,
)


def is_forbidden_path(path: Union[str, Path], allow_code_files: bool = False) -> bool:
    """Return True if a path looks like a secret/env file or disallowed source code."""
    p = Path(path)
    name = p.name
    for pat in FORBIDDEN_FILENAME_PATTERNS:
        if pat.match(name):
            return True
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


Replacement = Union[str, Callable[[re.Match[str]], str]]
Predicate = Callable[[re.Match[str], str], bool]


@dataclass(frozen=True)
class SanitizeRule:
    category: str
    pattern: Pattern[str]
    replacement: Replacement
    audit: bool = True
    skip_in_url: bool = False
    skip_in_public_forge_url: bool = False
    predicate: Optional[Predicate] = None


def _span_overlaps(start: int, end: int, spans: List[Tuple[int, int]]) -> bool:
    for s, e in spans:
        if start >= s and end <= e:
            return True
    return False


def _is_real_secret_value(raw_val: str) -> bool:
    val = (raw_val or "").strip().strip("'\"")
    if len(val) < 4:
        return False
    low = val.lower()
    if low in SAFE_SECRET_LITERALS:
        return False
    if val.startswith("<") and val.endswith(">"):
        return False
    if low.startswith(("<redacted", "process.env", "os.environ", "${", "$")):
        return False
    return True


def _is_intranet_tld_host(match: re.Match[str], _text: str) -> bool:
    host = match.group(0).split(":")[0].lower()
    for prefix in LANGUAGE_INTERNAL_PREFIXES:
        if host == prefix or host.startswith(prefix):
            return False
    return True


def _is_real_uri_secret(match: re.Match[str], _text: str) -> bool:
    secret_part = match.group(3)
    return _is_real_secret_value(secret_part)


def _is_real_kv_secret(match: re.Match[str], _text: str) -> bool:
    val = match.group(4)
    return _is_real_secret_value(val)


def _is_real_cookie(match: re.Match[str], _text: str) -> bool:
    text = match.group(0)
    return "<REDACTED_COOKIE>" not in text


def _is_ipv6_ula(match: re.Match[str], _text: str) -> bool:
    raw = match.group(0)
    if raw.startswith("["):
        closing = raw.find("]")
        if closing == -1:
            return False
        core = raw[1:closing]
    else:
        core = raw
    try:
        addr = ipaddress.IPv6Address(core)
    except ValueError:
        return False
    # fc00::/7 (Unique Local Addresses)
    return (int(addr) >> 121) == 0x7E


class Sanitizer:
    """Deterministic, auditable privacy & enterprise-decoupling sanitizer."""

    def __init__(
        self,
        extra_internal_domains: Optional[Iterable[str]] = None,
        extra_codenames: Optional[Iterable[str]] = None,
        codename_replacements: Optional[Dict[str, str]] = None,
        extra_internal_routes: Optional[Iterable[str]] = None,
        extra_usernames: Optional[Iterable[str]] = None,
        extra_regex_rules: Optional[Iterable[Dict[str, Any]]] = None,
    ) -> None:
        self.extra_internal_domains = sorted(
            {d.strip().lower() for d in (extra_internal_domains or []) if d and d.strip()},
            key=len,
            reverse=True,
        )
        self.extra_codenames = [
            c.strip() for c in (extra_codenames or []) if c and c.strip()
        ]
        self.codename_replacements: Dict[str, str] = {
            str(k).strip(): str(v)
            for k, v in (codename_replacements or {}).items()
            if str(k).strip()
        }
        self.extra_internal_routes = sorted(
            {r.strip().strip("/") for r in (extra_internal_routes or []) if r and r.strip()},
            key=len,
            reverse=True,
        )
        self.extra_usernames = sorted(
            {u.strip() for u in (extra_usernames or []) if u and u.strip()},
            key=len,
            reverse=True,
        )
        self.extra_regex_rules = [
            dict(r) for r in (extra_regex_rules or []) if isinstance(r, dict) and r.get("pattern")
        ]
        self._rules: List[SanitizeRule] = self._compile_rules()

    @classmethod
    def from_config(cls, sanitizer_cfg: Optional[Dict[str, Any]] = None) -> "Sanitizer":
        cfg = sanitizer_cfg or {}
        return cls(
            extra_internal_domains=cfg.get("extra_internal_domains"),
            extra_codenames=cfg.get("extra_codenames"),
            codename_replacements=cfg.get("codename_replacements"),
            extra_internal_routes=cfg.get("extra_internal_routes"),
            extra_usernames=cfg.get("extra_usernames"),
            extra_regex_rules=cfg.get("extra_regex_rules"),
        )

    def _compile_rules(self) -> List[SanitizeRule]:
        rules: List[SanitizeRule] = []

        # 1. High-risk Credentials, PEM Private Keys, Basic/Bearer Auth, URI Creds, Cookies, JWTs, API Keys
        rules.extend(
            [
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
                    ),
                    replacement="<REDACTED_PRIVATE_KEY>",
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(r"(?i)\bauthorization\s*:\s*basic\s+[A-Za-z0-9+/=]{6,}"),
                    replacement="<REDACTED_BASIC_AUTH>",
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"(?i)\b(?:authorization\s*:\s*bearer|bearer)\s+[A-Za-z0-9._~+/=-]{8,}"
                    ),
                    replacement="<REDACTED_BEARER_TOKEN>",
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"(?i)\b((?:redis|rediss|postgres|postgresql|mysql|mariadb|mongodb|mongodb\+srv|amqp|amqps|mssql|sqlserver|clickhouse|kafka)://)([^/\s@]*):([^/\s@]+)@"
                    ),
                    replacement=lambda m: f"{m.group(1)}{m.group(2)}:<REDACTED_URI_SECRET>@",
                    predicate=_is_real_uri_secret,
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"(?i)\b(?:set-cookie|cookie)\s*:\s*[^\r\n;\"'`]+(?:;\s*[^\r\n\"'`]+)*"
                    ),
                    replacement="<REDACTED_COOKIE>",
                    predicate=_is_real_cookie,
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
                    ),
                    replacement="<REDACTED_JWT>",
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                        r"AKIA[0-9A-Z]{16}|LTAI[0-9A-Za-z]{12,24}|glpat-[A-Za-z0-9_-]{16,}|"
                        r"AIza[0-9A-Za-z_-]{30,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
                    ),
                    replacement="<REDACTED_API_KEY>",
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"(?i)\b(x-api-key)\s*([:=])\s*(['\"]?)([^\s'\",;}{<>]*)['\"]?"
                    ),
                    replacement=lambda m: f"{m.group(1)}{m.group(2)}<REDACTED_API_KEY>",
                    predicate=_is_real_kv_secret,
                ),
                SanitizeRule(
                    category="auth_secret",
                    pattern=re.compile(
                        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
                        r"app[_-]?secret|password|passwd|pwd|secret[_-]?key|private[_-]?key)"
                        r"\s*([:=])\s*(['\"]?)([^\s'\",;}{]*)['\"]?"
                    ),
                    replacement=lambda m: f"{m.group(1)}{m.group(2)}<REDACTED_SECRET>",
                    predicate=_is_real_kv_secret,
                ),
            ]
        )

        # 2. Intranet domains (configured domains + generic corporate TLDs with strict host-end boundary)
        if self.extra_internal_domains:
            escaped_domains = "|".join(re.escape(d) for d in self.extra_internal_domains)
            rules.extend(
                [
                    SanitizeRule(
                        category="intranet_domain",
                        pattern=re.compile(
                            rf"(?i)https?://(?:[a-z0-9-]+\.)*(?:{escaped_domains})(?=$|[:/?#\s)\"'`<>])(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                        ),
                        replacement="<REDACTED_INTERNAL_URL>",
                    ),
                    SanitizeRule(
                        category="intranet_domain",
                        pattern=re.compile(
                            rf"(?i)(?<![a-z0-9_.-])(?:[a-z0-9-]+\.)*(?:{escaped_domains})(?::\d+)?(?![a-z0-9_-]|(?:\.[a-z0-9_-]))"
                        ),
                        replacement="<REDACTED_INTERNAL_DOMAIN>",
                    ),
                ]
            )

        rules.extend(
            [
                SanitizeRule(
                    category="intranet_domain",
                    pattern=re.compile(
                        r"(?i)https?://[a-z0-9.-]+\.(?:corp|internal|intranet|lan|localdomain|intra)"
                        r"(?=$|[:/?#\s)\"'`<>])(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    replacement="<REDACTED_INTERNAL_URL>",
                ),
                SanitizeRule(
                    category="intranet_domain",
                    pattern=re.compile(
                        r"(?i)(?<![a-z0-9_.-])[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:corp|internal|intranet|lan|localdomain|intra)"
                        r"(?::\d+)?(?![a-z0-9_-]|(?:\.[a-z0-9_-]))"
                    ),
                    replacement="<REDACTED_INTERNAL_DOMAIN>",
                    predicate=_is_intranet_tld_host,
                ),
            ]
        )

        # 3. Private / Internal IPv4 & IPv6 ULA addresses
        rules.extend(
            [
                SanitizeRule(
                    category="private_ip",
                    pattern=re.compile(
                        r"(?i)https?://(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}|"
                        r"192\.168(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})"
                        r"(?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    replacement="<REDACTED_INTERNAL_URL>",
                ),
                SanitizeRule(
                    category="private_ip",
                    pattern=re.compile(
                        r"(?<![.\d])(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[0-1])(?:\.\d{1,3}){2}|"
                        r"192\.168(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})"
                        r"(?::\d+)?(?![.\d])"
                    ),
                    replacement="<REDACTED_INTERNAL_IP>",
                ),
                SanitizeRule(
                    category="private_ip",
                    pattern=re.compile(
                        r"(?i)https?://\[f[cd][0-9a-f]{2}:[0-9a-f:]{1,35}\](?::\d+)?(?:/[^\s)\"'`<>]*)?"
                    ),
                    replacement="<REDACTED_INTERNAL_URL>",
                ),
                SanitizeRule(
                    category="private_ip",
                    pattern=re.compile(
                        r"(?i)(?<![0-9a-f:])\[?f[cd][0-9a-f]{2}:[0-9a-f]{0,4}:[0-9a-f:]{0,30}\]?(?::\d+)?(?![0-9a-f:])"
                    ),
                    replacement="<REDACTED_INTERNAL_IP>",
                    predicate=_is_ipv6_ula,
                ),
                SanitizeRule(
                    category="private_ip",
                    pattern=re.compile(
                        r"(?i)https?://127\.0\.0\.1:(?:4768|8787)(?:/[^\s)\"'`<>]*)?"
                    ),
                    replacement="<LOCAL_TOOL_ENDPOINT>",
                ),
            ]
        )

        # 4. Private local workstation paths & configured usernames
        rules.extend(
            [
                SanitizeRule(
                    category="local_path",
                    pattern=re.compile(r"/Users/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._~/@%+-]*)*"),
                    replacement="<REDACTED_LOCAL_PATH>",
                ),
                SanitizeRule(
                    category="local_path",
                    pattern=re.compile(r"/home/[A-Za-z0-9._-]+(?:/[A-Za-z0-9._~/@%+-]*)*"),
                    replacement="<REDACTED_LOCAL_PATH>",
                ),
                SanitizeRule(
                    category="local_path",
                    pattern=re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._~\\@%+-]+"),
                    replacement="<REDACTED_LOCAL_PATH>",
                ),
            ]
        )
        for uname in self.extra_usernames:
            rules.append(
                SanitizeRule(
                    category="local_path",
                    pattern=re.compile(rf"(?i)\b{re.escape(uname)}(?:-[a-z0-9_-]+)?\b"),
                    replacement="<LOCAL_USER>",
                )
            )

        # 5. Internal module source paths & configured internal API routes (skip public GitHub/GitLab URLs)
        rules.append(
            SanitizeRule(
                category="internal_path",
                pattern=re.compile(r"(?:~|\.)?/packages/[a-z0-9_-]+/src/[^\s)\"'`<>|,]+"),
                replacement="<INTERNAL_MODULE_PATH>",
                skip_in_public_forge_url=True,
            )
        )
        if self.extra_internal_routes:
            escaped_routes = "|".join(re.escape(r) for r in self.extra_internal_routes)
            rules.append(
                SanitizeRule(
                    category="internal_path",
                    pattern=re.compile(rf"/(?:{escaped_routes})(?:/[A-Za-z0-9_.-]+)*"),
                    replacement="<INTERNAL_API_ROUTE>",
                    skip_in_public_forge_url=True,
                )
            )

        # 6. Configured enterprise codename replacements, regex rules, and extra codenames
        for key in sorted(self.codename_replacements.keys(), key=len, reverse=True):
            rules.append(
                SanitizeRule(
                    category="internal_codename",
                    pattern=re.compile(rf"(?i)\b{re.escape(key)}\b"),
                    replacement=self.codename_replacements[key],
                )
            )

        for rcfg in self.extra_regex_rules:
            try:
                compiled = re.compile(str(rcfg["pattern"]))
            except re.error:
                continue
            rules.append(
                SanitizeRule(
                    category=str(rcfg.get("category") or "internal_codename"),
                    pattern=compiled,
                    replacement=str(rcfg.get("replacement") or "<REDACTED_CUSTOM>"),
                    audit=bool(rcfg.get("audit", True)),
                    skip_in_url=bool(rcfg.get("skip_in_url", False)),
                    skip_in_public_forge_url=bool(rcfg.get("skip_in_public_forge_url", False)),
                )
            )

        for codename in self.extra_codenames:
            rules.append(
                SanitizeRule(
                    category="internal_codename",
                    pattern=re.compile(rf"(?i)\b{re.escape(codename)}\b"),
                    replacement="<INTERNAL_PROJECT>",
                )
            )

        # 7. Personal PII (emails outside obvious example domains; CN mobile numbers outside URLs)
        rules.extend(
            [
                SanitizeRule(
                    category="pii_contact",
                    pattern=re.compile(
                        r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b|example\.org\b|"
                        r"users\.noreply\.github\.com\b|local\.dev\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
                    ),
                    replacement="<REDACTED_EMAIL>",
                ),
                SanitizeRule(
                    category="pii_contact",
                    pattern=re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
                    replacement="<REDACTED_PHONE>",
                    skip_in_url=True,
                ),
            ]
        )

        return rules

    def _apply_rule(self, rule: SanitizeRule, text: str) -> Tuple[str, int]:
        url_spans = (
            [(m.start(), m.end()) for m in URL_SPAN_RE.finditer(text)] if rule.skip_in_url else []
        )
        forge_spans = (
            [(m.start(), m.end()) for m in PUBLIC_FORGE_URL_RE.finditer(text)]
            if rule.skip_in_public_forge_url
            else []
        )

        count = 0

        def _replacer(match: re.Match[str]) -> str:
            nonlocal count
            s, e = match.start(), match.end()
            if url_spans and _span_overlaps(s, e, url_spans):
                return match.group(0)
            if forge_spans and _span_overlaps(s, e, forge_spans):
                return match.group(0)
            if rule.predicate and not rule.predicate(match, text):
                return match.group(0)
            if callable(rule.replacement):
                out = rule.replacement(match)
            else:
                out = match.expand(rule.replacement) if "\\" in rule.replacement else rule.replacement
            if out != match.group(0):
                count += 1
            return out

        cleaned = rule.pattern.sub(_replacer, text)
        return cleaned, count

    def sanitize_text(self, text: str) -> SanitizeResult:
        """Sanitize text and return cleaned text plus per-category redaction statistics."""
        if not text:
            return SanitizeResult(text="", total_redactions=0, counts={})

        cleaned = text
        counts: Dict[str, int] = {}
        total = 0

        for rule in self._rules:
            cleaned, n = self._apply_rule(rule, cleaned)
            if n > 0:
                counts[rule.category] = counts.get(rule.category, 0) + n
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
        """Verify compiled vault content contains zero residual sensitive leaks.

        Uses the exact same authoritative rule set and false-positive guards as `sanitize_text()`.
        """
        findings: List[Dict[str, str]] = []
        if not text:
            return findings

        url_spans = [(m.start(), m.end()) for m in URL_SPAN_RE.finditer(text)]
        forge_spans = [(m.start(), m.end()) for m in PUBLIC_FORGE_URL_RE.finditer(text)]

        for rule in self._rules:
            if not rule.audit:
                continue
            for match in rule.pattern.finditer(text):
                s, e = match.start(), match.end()
                if rule.skip_in_url and _span_overlaps(s, e, url_spans):
                    continue
                if rule.skip_in_public_forge_url and _span_overlaps(s, e, forge_spans):
                    continue
                if rule.predicate and not rule.predicate(match, text):
                    continue
                snippet = match.group(0).replace("\n", " ")
                if len(snippet) > 48:
                    snippet = snippet[:45] + "..."
                findings.append({"category": rule.category, "match": snippet})
        return findings
