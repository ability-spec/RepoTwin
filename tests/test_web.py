import pytest
from fastapi.testclient import TestClient

from repotwin import web
from repotwin.cache import DiskCache
from repotwin.embed import HashingEmbedder
from repotwin.github import RateLimited
from repotwin.llm import LLMError
from repotwin.pipeline import Engine

from .fakes import FakeGitHub, FakeLLM


@pytest.fixture
def client(tmp_path):
    web.app.state.engine = Engine(FakeGitHub(), FakeLLM(), HashingEmbedder(), DiskCache(tmp_path))
    web.app.state.limiter = web.RateLimiter(100, 3600)
    yield TestClient(web.app)
    web.app.state.engine = None


def test_api_returns_matches(client):
    r = client.get("/api/similar/me/uz-tts-bench?mode=approach")
    assert r.status_code == 200
    data = r.json()
    assert [m["full_name"] for m in data["matches"]] == ["b/swahili-tts-bench"]
    assert data["groups"] == {"analogs": 1, "approach": 1, "neighbors": 1}


@pytest.mark.parametrize("url,code", [
    ("/api/similar/me/uz-tts-bench?mode=best", 400),
    ("/api/similar/-bad/x", 400),
    ("/api/similar/nobody/nothing", 404),
])
def test_api_errors(client, url, code):
    assert client.get(url).status_code == code


def test_api_upstream_errors(client):
    class Boom(FakeGitHub):
        def __init__(self, exc):
            super().__init__()
            self.exc = exc

        def get_repo(self, full_name, details=True):
            raise self.exc

    web.app.state.engine.gh = Boom(RateLimited("x", 1.0))
    assert client.get("/api/similar/me/uz-tts-bench").status_code == 503
    web.app.state.engine.gh = FakeGitHub()

    class DownLLM(FakeLLM):
        def complete_json(self, system, user):
            raise LLMError("down")

    web.app.state.engine.llm = DownLLM()
    assert client.get("/api/similar/me/uz-tts-bench").status_code == 502


def test_rate_limit(client):
    web.app.state.limiter = web.RateLimiter(1, 3600)
    assert client.get("/api/similar/me/uz-tts-bench").status_code == 200
    assert client.get("/api/similar/me/uz-tts-bench").status_code == 429


def test_pages_and_url_swap(client):
    r = client.get("/me/uz-tts-bench")
    assert r.status_code == 200 and '"mode": "analogs"' in r.text
    assert '"mode": "neighbors"' in client.get("/me/uz-tts-bench/neighbors").text
    r = client.get("/me/uz-tts-bench/tree/main/src", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/me/uz-tts-bench"
    assert client.get("/-bad/repo").status_code == 404
    home = client.get("/")
    assert home.status_code == 200
    assert "gitrepotwin.com/" in home.text
    assert "this-site/owner/repo" not in home.text


def test_go_redirects(client):
    r = client.get("/go", params={"repo": "https://github.com/me/uz-tts-bench/issues"}, follow_redirects=False)
    assert r.headers["location"] == "/me/uz-tts-bench"
    r = client.get("/go", params={"repo": "nonsense"}, follow_redirects=False)
    assert r.headers["location"] == "/?error=1"


def test_boot_json_cannot_break_out_of_script():
    html = web._page("x", {"repo": "a/b</script><script>alert(1)</script>", "mode": "analogs"})
    assert "</script><script>alert(1)" not in html


def test_head_works_for_uptime_checks(client):
    assert client.head("/").status_code == 200
    assert client.head("/healthz").status_code == 200


def test_page_never_puts_outside_text_into_inner_html():
    assert web.PAGE.count("innerHTML =") == 1
