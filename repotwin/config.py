"""Settings loaded from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: Path = Path(".env")) -> None:
    """Minimal .env loader: KEY=VALUE lines. Never overrides real env vars."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or default


@dataclass(frozen=True)
class Settings:
    github_token: str | None = None
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:7b-instruct"
    llm_timeout: float = 120.0
    llm_workers: int = 2  # parallel judge calls; 1-2 for local Ollama, 4-8 for hosted APIs
    embed_model: str | None = None
    cache_dir: Path = Path(".cache/repotwin")

    @classmethod
    def from_env(cls, dotenv: Path | None = Path(".env")) -> "Settings":
        if dotenv is not None:
            load_dotenv(dotenv)
        return cls(
            github_token=_env("GITHUB_TOKEN"),
            llm_base_url=(_env("LLM_BASE_URL", cls.llm_base_url) or "").rstrip("/"),
            llm_api_key=_env("LLM_API_KEY", cls.llm_api_key) or "",
            llm_model=_env("LLM_MODEL", cls.llm_model) or cls.llm_model,
            llm_timeout=float(_env("LLM_TIMEOUT", str(cls.llm_timeout)) or cls.llm_timeout),
            llm_workers=max(1, int(_env("LLM_WORKERS", str(cls.llm_workers)) or cls.llm_workers)),
            embed_model=_env("EMBED_MODEL"),
            cache_dir=Path(_env("CACHE_DIR", str(cls.cache_dir)) or cls.cache_dir),
        )
