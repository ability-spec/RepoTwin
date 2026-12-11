"""Build the real clients from Settings (one place, so CLI and web stay in sync)."""

from __future__ import annotations

from .cache import DiskCache
from .config import Settings
from .github import GitHubClient
from .llm import CachedLLM, OpenAICompatLLM


def build_cache(settings: Settings) -> DiskCache:
    return DiskCache(settings.cache_dir)


def build_github(settings: Settings, cache: DiskCache) -> GitHubClient:
    return GitHubClient(token=settings.github_token, cache=cache)


def build_llm(settings: Settings, cache: DiskCache) -> CachedLLM:
    inner = OpenAICompatLLM(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout=settings.llm_timeout,
    )
    return CachedLLM(inner, cache, model_id=f"{settings.llm_base_url}|{settings.llm_model}")
