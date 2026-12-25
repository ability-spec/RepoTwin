"""LLM access through any OpenAI-compatible /chat/completions endpoint
(Ollama, OpenAI, OpenRouter, vLLM, LM Studio...). We only ever ask for JSON."""

from __future__ import annotations

import json
import re
import threading
from typing import Any, Protocol

import httpx

from .cache import DiskCache


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    def complete_json(self, system: str, user: str) -> dict[str, Any]: ...


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, tolerating ```json fences and chatter around it."""
    s = _FENCE.sub("", (text or "").strip())
    try:
        value = json.loads(s)
    except json.JSONDecodeError:
        start, end = s.find("{"), s.rfind("}")
        if start == -1 or end <= start:
            raise ValueError(f"no JSON object in model output: {text[:200]!r}") from None
        value = json.loads(s[start : end + 1])  # may raise ValueError, handled by caller
    if not isinstance(value, dict):
        raise ValueError("model output is JSON but not an object")
    return value


class OpenAICompatLLM:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 120.0,
        temperature: float = 0.0,
        retries: int = 1,
        transport: httpx.BaseTransport | None = None,
    ):
        self.model = model
        self.temperature = temperature
        self.retries = retries
        self._http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
        }
        attempt = 0
        while True:
            err: Exception
            try:
                r = self._http.post("/chat/completions", json=payload)
            except httpx.HTTPError as e:
                err = e
            else:
                if r.status_code == 400 and "response_format" in payload:
                    # Some servers don't support JSON mode: retry once without it.
                    payload = {k: v for k, v in payload.items() if k != "response_format"}
                    continue
                if r.status_code >= 400:
                    raise LLMError(f"LLM HTTP {r.status_code}: {r.text[:300]}")
                try:
                    content = r.json()["choices"][0]["message"]["content"] or ""
                    return parse_json_object(content)
                except (ValueError, KeyError, IndexError, TypeError) as e:
                    err = e
            attempt += 1
            if attempt > self.retries:
                raise LLMError(f"LLM call failed after {attempt} attempt(s): {err}")


class CachedLLM:
    """Wraps an LLM: same (model, prompt) -> same answer from disk, no second API call."""

    def __init__(self, inner: LLM, cache: DiskCache, model_id: str):
        self.inner = inner
        self.cache = cache
        self.model_id = model_id
        self.calls = 0  # real (uncached) calls, handy for cost tracking
        self.refresh = False  # True: ignore cached answers (still writes new ones)
        self._lock = threading.Lock()
        # Same prompt -> same lock, so two tabs opened at once share one answer
        # instead of getting two slightly different task cards (and paying twice).
        self._prompt_locks = [threading.Lock() for _ in range(256)]

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        key = json.dumps([self.model_id, system, user], ensure_ascii=False)
        with self._prompt_locks[hash(key) % len(self._prompt_locks)]:
            cached = None if self.refresh else self.cache.get("llm", key)
            if isinstance(cached, dict):
                return cached
            with self._lock:  # the pipeline judges candidates in parallel threads
                self.calls += 1
            result = self.inner.complete_json(system, user)
            self.cache.set("llm", key, result)
            return result
