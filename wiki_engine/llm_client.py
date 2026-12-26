"""Optional OpenAI-compatible LLM enhancement client using Python stdlib urllib.

Works completely offline when unconfigured: callers check `client.available`
and fall back deterministically to the local distillation engine.
Every response is sanitized before returning.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .sanitizer import Sanitizer


class OptionalLLMClient:
    """Zero-dependency OpenAI-compatible chat completions client."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: int = 45,
        sanitizer: Optional[Sanitizer] = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get("WIKI_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.environ.get("WIKI_LLM_API_KEY", "")
        self.model = model or os.environ.get("WIKI_LLM_MODEL", "")
        self.timeout_seconds = timeout_seconds
        self.sanitizer = sanitizer or Sanitizer()

    @property
    def available(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> Optional[str]:
        """Call an OpenAI-compatible `/chat/completions` endpoint; returns None on fallback."""
        if not self.available:
            return None

        endpoint = self.base_url
        if not endpoint.endswith("/chat/completions"):
            endpoint = f"{endpoint}/chat/completions"

        # Sanitize outbound prompts too so secrets never leave the workstation
        clean_user = self.sanitizer.sanitize_text(user_prompt).text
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
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            choices: List[Dict[str, Any]] = body.get("choices") or []
            if not choices:
                return None
            content = choices[0].get("message", {}).get("content", "")
            if not content:
                return None
            return self.sanitizer.sanitize_text(str(content)).text
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError):
            return None
