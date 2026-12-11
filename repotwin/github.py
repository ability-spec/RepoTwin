"""GitHub REST API client: repo metadata, README, languages, file tree, search."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
import httpx

from .cache import DiskCache

API_URL = "https://api.github.com"
README_LIMIT = 12_000  # characters kept from a README
TREE_LIMIT = 300  # file paths kept from the tree
SKIP_DIRS = {
    "node_modules", ".git", "vendor", "dist", "build", "__pycache__",
    ".venv", "venv", "site-packages", ".next", "target",
}
REPO_TTL = 24 * 3600
SEARCH_TTL = 6 * 3600


class GitHubError(RuntimeError):
    pass


class RepoNotFound(GitHubError):
    pass


class RateLimited(GitHubError):
    def __init__(self, message: str, reset_at: float | None = None):
        super().__init__(message)
        self.reset_at = reset_at


@dataclass
class RepoInfo:
    full_name: str
    html_url: str
    description: str = ""
    topics: list[str] = field(default_factory=list)
    language: str | None = None
    stars: int = 0
    fork: bool = False
    archived: bool = False
    pushed_at: str = ""
    default_branch: str = "main"
    languages: dict[str, int] = field(default_factory=dict)
    readme: str = ""
    tree: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RepoInfo":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class SearchHit:
    full_name: str
    html_url: str
    description: str = ""
    topics: list[str] = field(default_factory=list)
    language: str | None = None
    stars: int = 0
    fork: bool = False
    archived: bool = False
    query_rank: int = 0  # position in GitHub's own result list for the query that found it (1 = first)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SearchHit":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def _hit_from_api(item: dict[str, Any]) -> SearchHit:
    return SearchHit(
        full_name=item["full_name"],
        html_url=item.get("html_url") or f"https://github.com/{item['full_name']}",
        description=item.get("description") or "",
        topics=list(item.get("topics") or []),
        language=item.get("language"),
        stars=int(item.get("stargazers_count") or 0),
        fork=bool(item.get("fork")),
        archived=bool(item.get("archived")),
    )


class GitHubClient:
    def __init__(
        self,
        token: str | None = None,
        cache: DiskCache | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 20.0,
    ):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repotwin",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.cache = cache or DiskCache("/tmp/repotwin-cache", enabled=False)
        self._http = httpx.Client(
            base_url=API_URL, headers=headers, timeout=timeout,
            transport=transport, follow_redirects=True,
        )

    def close(self) -> None:
        self._http.close()

    # -- low level -------------------------------------------------------
    def _get(self, path: str, params: dict[str, Any] | None = None, accept: str | None = None) -> httpx.Response:
        headers = {"Accept": accept} if accept else None
        try:
            r = self._http.get(path, params=params, headers=headers)
        except httpx.HTTPError as e:
            raise GitHubError(f"network error on {path}: {e}") from e
        if r.status_code == 404:
            raise RepoNotFound(path)
        if r.status_code == 429 or (
            r.status_code == 403
            and (r.headers.get("x-ratelimit-remaining") == "0" or "rate limit" in r.text.lower())
        ):
            reset = r.headers.get("x-ratelimit-reset", "")
            raise RateLimited(
                "GitHub rate limit hit (set GITHUB_TOKEN to get 5000 req/h)",
                float(reset) if reset.isdigit() else None,
            )
        if r.status_code >= 400:
            raise GitHubError(f"GitHub {r.status_code} on {path}: {r.text[:200]}")
        return r

    # -- public ----------------------------------------------------------
    def get_repo(self, full_name: str, details: bool = True) -> RepoInfo:
        """Metadata; with details=True also README, languages and file tree."""
        key = f"{full_name.lower()}|details={details}"
        cached = self.cache.get("repo", key, max_age=REPO_TTL)
        if cached is not None:
            return RepoInfo.from_dict(cached)

        meta = self._get(f"/repos/{full_name}").json()
        info = RepoInfo(
            full_name=meta["full_name"],
            html_url=meta.get("html_url") or f"https://github.com/{meta['full_name']}",
            description=meta.get("description") or "",
            topics=list(meta.get("topics") or []),
            language=meta.get("language"),
            stars=int(meta.get("stargazers_count") or 0),
            fork=bool(meta.get("fork")),
            archived=bool(meta.get("archived")),
            pushed_at=meta.get("pushed_at") or "",
            default_branch=meta.get("default_branch") or "main",
        )
        if details:
            info.readme = self._readme(info.full_name)
            info.languages = self._languages(info.full_name)
            info.tree = self._tree(info.full_name)
        self.cache.set("repo", key, info.to_dict())
        return info

    def get_readme(self, full_name: str) -> str:
        """README only (1 API call, cached): cheap enough to fetch for ~40 candidates."""
        key = full_name.lower()
        cached = self.cache.get("readme", key, max_age=REPO_TTL)
        if isinstance(cached, str):
            return cached
        text = self._readme(full_name)
        self.cache.set("readme", key, text)
        return text

    def search(self, query: str, per_page: int = 30) -> list[SearchHit]:
        """Repository search (best match order)."""
        per_page = max(1, min(per_page, 100))
        key = f"{query}|{per_page}"
        cached = self.cache.get("search", key, max_age=SEARCH_TTL)
        if cached is not None:
            return [SearchHit.from_dict(h) for h in cached]
        data = self._get("/search/repositories", params={"q": query, "per_page": per_page}).json()
        hits = [_hit_from_api(item) for item in data.get("items", []) if item.get("full_name")]
        self.cache.set("search", key, [h.to_dict() for h in hits])
        return hits

    # -- helpers ---------------------------------------------------------
    def _readme(self, full_name: str) -> str:
        try:
            r = self._get(f"/repos/{full_name}/readme", accept="application/vnd.github.raw+json")
        except RepoNotFound:
            return ""
        return r.text[:README_LIMIT]

    def _languages(self, full_name: str) -> dict[str, int]:
        try:
            data = self._get(f"/repos/{full_name}/languages").json()
        except RateLimited:
            raise
        except GitHubError:
            return {}
        return {str(k): int(v) for k, v in data.items()} if isinstance(data, dict) else {}

    def _tree(self, full_name: str) -> list[str]:
        # HEAD resolves to the default branch and avoids escaping branch names with '/'.
        try:
            data = self._get(f"/repos/{full_name}/git/trees/HEAD", params={"recursive": "1"}).json()
        except RateLimited:
            raise
        except GitHubError:  # empty repo (409), missing branch, ...
            return []
        paths: list[str] = []
        for item in data.get("tree", []):
            path = item.get("path") or ""
            if item.get("type") != "blob" or any(part in SKIP_DIRS for part in path.split("/")):
                continue
            paths.append(path)
            if len(paths) >= TREE_LIMIT:
                break
        return paths
