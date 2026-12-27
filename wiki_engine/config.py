"""Configuration loader for Personal OKF / LLM Wiki Engine."""

from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_CONFIG: Dict[str, Any] = {
    "wiki_title": "Personal OKF / LLM Wiki",
    "owner_alias": "Engineer",
    "vault_dir": "vault",
    "data_dir": "data",
    "db_path": "data/wiki.db",
    "graph_path": "data/graph.json",
    "inbox_dir": "inbox",
    "stale_days": 90,
    "sources": {
        "aster_public_content": {
            "enabled": True,
            "path": "~/workspace/aster/apps/web/content/public-content.json",
        },
        "experience_dirs": [],
        "git_repos": [],
        "inbox": {
            "enabled": True,
            "path": "inbox",
        },
    },
    "sanitizer": {
        "extra_internal_domains": [],
        "extra_codenames": [],
        "codename_replacements": {},
        "extra_internal_routes": [],
        "extra_usernames": [],
        "extra_regex_rules": [],
    },
    "llm": {
        "default_mode": "local",
        "timeout_seconds": 45,
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


@dataclass
class WikiConfig:
    root_dir: Path
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def wiki_title(self) -> str:
        return str(self.raw.get("wiki_title", "Personal OKF / LLM Wiki"))

    @property
    def owner_alias(self) -> str:
        return str(self.raw.get("owner_alias", "Engineer"))

    @property
    def vault_dir(self) -> Path:
        return self.resolve_path(str(self.raw.get("vault_dir", "vault")))

    @property
    def data_dir(self) -> Path:
        return self.resolve_path(str(self.raw.get("data_dir", "data")))

    @property
    def db_path(self) -> Path:
        return self.resolve_path(str(self.raw.get("db_path", "data/wiki.db")))

    @property
    def graph_path(self) -> Path:
        return self.resolve_path(str(self.raw.get("graph_path", "data/graph.json")))

    @property
    def inbox_dir(self) -> Path:
        inbox_cfg = self.raw.get("sources", {}).get("inbox", {})
        rel = inbox_cfg.get("path") or self.raw.get("inbox_dir", "inbox")
        return self.resolve_path(str(rel))

    @property
    def stale_days(self) -> int:
        return int(self.raw.get("stale_days", 90))

    @property
    def sources(self) -> Dict[str, Any]:
        return self.raw.get("sources", {})

    @property
    def sanitizer_cfg(self) -> Dict[str, Any]:
        return self.raw.get("sanitizer", {})

    @property
    def llm_cfg(self) -> Dict[str, Any]:
        return self.raw.get("llm", {})

    def resolve_path(self, raw_path: str) -> Path:
        expanded = os.path.expanduser(os.path.expandvars(raw_path))
        p = Path(expanded)
        if not p.is_absolute():
            p = (self.root_dir / p).resolve()
        return p


def load_config(
    config_path: Optional[str] = None,
    root_dir: Optional[Path] = None,
) -> WikiConfig:
    """Load config from explicit path, WIKI_CONFIG, config.local.json, or config.example.json."""
    resolved_root = (root_dir or Path(__file__).resolve().parent.parent).resolve()
    merged = copy.deepcopy(DEFAULT_CONFIG)

    candidates: List[Path] = []
    if config_path:
        candidates.append(Path(os.path.expanduser(config_path)).resolve())
    elif os.environ.get("WIKI_CONFIG"):
        candidates.append(Path(os.path.expanduser(os.environ["WIKI_CONFIG"])).resolve())
    else:
        for fname in ("config.example.json", "config.json", "config.local.json"):
            candidate = resolved_root / fname
            if candidate.exists():
                candidates.append(candidate)

    for path in candidates:
        if path.exists() and path.is_file():
            with path.open("r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                merged = _deep_merge(merged, loaded)

    return WikiConfig(root_dir=resolved_root, raw=merged)
