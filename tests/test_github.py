import httpx
import pytest

from repotwin.cache import DiskCache
from repotwin.github import GitHubClient, GitHubError, RateLimited, RepoNotFound

META = {
    "full_name": "acme/voice-bench",
    "html_url": "https://github.com/acme/voice-bench",
    "description": "TTS benchmark",
    "topics": ["tts", "benchmark"],
    "language": "Python",
    "stargazers_count": 7,
    "fork": False,
    "archived": False,
    "pushed_at": "2026-12-01T00:00:00Z",
    "default_branch": "dev/main",
}


def make_client(tmp_path, handler, cache=True):
    calls = []

    def wrapped(request: httpx.Request):
        calls.append(request)
        return handler(request)

    gh = GitHubClient(token="t", cache=DiskCache(tmp_path, enabled=cache), transport=httpx.MockTransport(wrapped))
    return gh, calls


def ok_handler(request):
    p = request.url.path
    if p == "/repos/acme/voice-bench":
        return httpx.Response(200, json=META)
    if p == "/repos/acme/voice-bench/readme":
        return httpx.Response(200, text="# Voice bench\n" + "x" * 20000)
    if p == "/repos/acme/voice-bench/languages":
        return httpx.Response(200, json={"Python": 1000})
    if p == "/repos/acme/voice-bench/git/trees/HEAD":
        return httpx.Response(200, json={"tree": [
            {"path": "src/bench.py", "type": "blob"},
            {"path": "src", "type": "tree"},
            {"path": "node_modules/x.js", "type": "blob"},
            {"path": "README.md", "type": "blob"},
        ]})
    if p == "/search/repositories":
        return httpx.Response(200, json={"items": [
            {"full_name": "b/one", "html_url": "https://github.com/b/one", "stargazers_count": 3},
            {"no_name": True},
        ]})
    return httpx.Response(500)


def test_get_repo_details_and_cache(tmp_path):
    gh, calls = make_client(tmp_path, ok_handler)
    info = gh.get_repo("acme/voice-bench")
    assert info.full_name == "acme/voice-bench"
    assert info.readme.startswith("# Voice bench") and len(info.readme) == 12_000
    assert info.languages == {"Python": 1000}
    assert info.tree == ["src/bench.py", "README.md"]  # dirs and node_modules skipped
    assert calls[0].headers["Authorization"] == "Bearer t"
    n = len(calls)
    assert gh.get_repo("ACME/voice-bench").stars == 7  # served from cache
    assert len(calls) == n


def test_search_parses_and_skips_broken_items(tmp_path):
    gh, _ = make_client(tmp_path, ok_handler)
    hits = gh.search("tts benchmark")
    assert [h.full_name for h in hits] == ["b/one"]
    assert hits[0].stars == 3


def test_errors(tmp_path):
    gh, _ = make_client(tmp_path, lambda r: httpx.Response(404), cache=False)
    with pytest.raises(RepoNotFound):
        gh.get_repo("a/b")

    gh, _ = make_client(
        tmp_path,
        lambda r: httpx.Response(403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "123"}),
        cache=False,
    )
    with pytest.raises(RateLimited) as e:
        gh.search("x")
    assert e.value.reset_at == 123.0

    gh, _ = make_client(tmp_path, lambda r: httpx.Response(422, text="bad query"), cache=False)
    with pytest.raises(GitHubError):
        gh.search("x")


def test_missing_readme_and_empty_repo_are_not_errors(tmp_path):
    def handler(request):
        p = request.url.path
        if p == "/repos/acme/voice-bench":
            return httpx.Response(200, json=META)
        if p.endswith("/readme"):
            return httpx.Response(404)
        if "/git/trees/" in p:
            return httpx.Response(409, json={"message": "Git Repository is empty."})
        return httpx.Response(200, json={})

    gh, _ = make_client(tmp_path, handler, cache=False)
    info = gh.get_repo("acme/voice-bench")
    assert info.readme == "" and info.tree == [] and info.languages == {}


def test_get_readme_is_cached(tmp_path):
    gh, calls = make_client(tmp_path, ok_handler)
    assert gh.get_readme("acme/voice-bench").startswith("# Voice bench")
    n = len(calls)
    gh.get_readme("acme/voice-bench")
    assert len(calls) == n
