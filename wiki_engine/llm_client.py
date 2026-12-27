"""Optional OpenAI-compatible LLM enhancement client using Python stdlib urllib.

Works completely offline when unconfigured: callers check `client.available`
and fall back deterministically to the local distillation engine.
Supports SQLite-backed `llm_cache` so repeated compilations skip duplicate calls,
records fallback reasons, and sanitizes both outbound prompts and inbound responses.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from .sanitizer import Sanitizer

if TYPE_CHECKING:
    from .store import WikiStore


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class OptionalLLMClient:
    """Zero-dependency OpenAI-compatible chat completions client with SQLite cache."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: int = 45,
        sanitizer: Optional[Sanitizer] = None,
        store: Optional["WikiStore"] = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get("WIKI_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("WIKI_LLM_API_KEY", "")
        self.model = model or os.environ.get("WIKI_LLM_MODEL", "")
        self.timeout_seconds = timeout_seconds
        self.sanitizer = sanitizer or Sanitizer()
        self.store = store
        self.cache_hits = 0
        self.api_calls = 0
        self.last_error: Optional[str] = None

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def resolve_mode(self, requested_mode: str) -> Dict[str, Optional[str]]:
        """Determine effective execution mode and fallback reason if LLM is unavailable."""
        req = (requested_mode or "local").strip().lower()
        if req != "llm":
            return {
                "requested_mode": "local",
                "effective_mode": "local",
                "fallback_reason": None,
            }
        if not self.available:
            missing = []
            if not self.base_url:
                missing.append("WIKI_LLM_BASE_URL")
            if not self.api_key:
                missing.append("WIKI_LLM_API_KEY")
            if not self.model:
                missing.append("WIKI_LLM_MODEL")
            return {
                "requested_mode": "llm",
                "effective_mode": "local",
                "fallback_reason": f"llm_unconfigured({','.join(missing)})",
            }
        return {
            "requested_mode": "llm",
            "effective_mode": "llm",
            "fallback_reason": None,
        }

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> Optional[str]:
        """Call an OpenAI-compatible `/chat/completions` endpoint with SQLite caching."""
        if not self.available:
            self.last_error = "llm_unconfigured"
            return None

        clean_user = self.sanitizer.sanitize_text(user_prompt).text
        prompt_hash = _sha256(f"{system_prompt}\n---\n{clean_user}")
        cache_key = _sha256(f"{self.model}|{temperature:.2f}|{max_tokens}|{prompt_hash}")

        if self.store is not None:
            cached = self.store.get_llm_cache(cache_key)
            if cached is not None:
                self.cache_hits += 1
                return self.sanitizer.sanitize_text(cached).text

        endpoint = self.base_url
        if not endpoint.endswith("/chat/completions"):
            endpoint = f"{endpoint}/chat/completions"

        payload: Dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": clean_user},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            self.api_calls += 1
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            choices: List[Dict[str, Any]] = body.get("choices") or []
            if not choices:
                self.last_error = "empty_choices"
                return None
            content = choices[0].get("message", {}).get("content", "")
            if not content:
                self.last_error = "empty_content"
                return None
            sanitized = self.sanitizer.sanitize_text(str(content)).text
            if self.store is not None:
                self.store.set_llm_cache(cache_key, self.model, prompt_hash, sanitized)
            return sanitized
        except urllib.error.HTTPError as exc:
            self.last_error = f"http_{exc.code}"
            return None
        except TimeoutError:
            self.last_error = "timeout"
            return None
        except (urllib.error.URLError, json.JSONDecodeError, KeyError, ValueError, OSError) as exc:
            self.last_error = type(exc).__name__
            return None
