"""Web app. The URL-swap trick:

    github.com/owner/repo            ->  <our domain>/owner/repo              (analogs)
    github.com/owner/repo/tree/main  ->  <our domain>/owner/repo/tree/main    (redirects to analogs)
    <our domain>/owner/repo/approach   same task, other domains
    <our domain>/owner/repo/neighbors  same domain, other tasks

Run:  uvicorn repotwin.web:app --reload
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from .github import GitHubError, RateLimited, RepoNotFound
from .llm import LLMError
from .page import PAGE
from .pipeline import Engine
from .queries import MODE_LABELS, MODES
from .repo_ref import InvalidRepoRef, parse_repo_ref

app = FastAPI(title="repotwin", docs_url=None, redoc_url=None)


# --- per-IP rate limit (in memory; fine for one process) ------------------
class RateLimiter:
    def __init__(self, max_calls: int, window: float):
        self.max_calls = max_calls
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max_calls:
                return False
            q.append(now)
            return True


app.state.limiter = RateLimiter(int(os.environ.get("RATE_LIMIT_PER_HOUR", "30")), 3600)
app.state.engine = None
_engine_lock = threading.Lock()
_inflight: dict[str, threading.Lock] = defaultdict(threading.Lock)
_inflight_guard = threading.Lock()


def get_engine() -> Engine:
    with _engine_lock:
        if app.state.engine is None:
            app.state.engine = Engine.from_settings()
        return app.state.engine


def _key_lock(key: str) -> threading.Lock:
    with _inflight_guard:
        return _inflight[key]


# --- API ------------------------------------------------------------------
@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/similar/{owner}/{repo}")
def api_similar(owner: str, repo: str, request: Request, mode: str = "analogs", compare: int = 3):
    if mode not in MODES:
        return JSONResponse({"error": f"unknown mode, use one of {list(MODES)}"}, status_code=400)
    try:
        ref = parse_repo_ref(f"{owner}/{repo}")
    except InvalidRepoRef:
        return JSONResponse({"error": "not a valid owner/repo"}, status_code=400)
    ip = request.client.host if request.client else "unknown"
    if not app.state.limiter.allow(ip):
        return JSONResponse({"error": "Too many requests from your address. Try again later."}, status_code=429)

    compare = max(0, min(compare, 5))
    # Two people asking for the same repo at once: compute once, the second gets the cache.
    with _key_lock(f"{ref.full_name.lower()}|{mode}|{compare}"):
        try:
            result = get_engine().similar(ref.full_name, mode=mode, compare_top=compare)
        except RepoNotFound:
            return JSONResponse({"error": "Repository not found (private or misspelled?)"}, status_code=404)
        except RateLimited as e:
            return JSONResponse({"error": "GitHub rate limit reached. Try again later.",
                                 "retry_at": e.reset_at}, status_code=503)
        except GitHubError:
            return JSONResponse({"error": "GitHub is not responding properly. Try again."}, status_code=502)
        except LLMError:
            return JSONResponse({"error": "The language model is unavailable. Try again later."}, status_code=502)
    return result.to_dict()


# --- pages ----------------------------------------------------------------
@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def index() -> str:
    return _page(title="RepoTwin: meet your repo's twin", boot=None)


@app.get("/go")
def go(repo: str = ""):
    try:
        ref = parse_repo_ref(repo)
    except InvalidRepoRef:
        return RedirectResponse("/?error=1", status_code=303)
    return RedirectResponse(f"/{ref.full_name}", status_code=303)


@app.get("/{owner}/{repo}", response_class=HTMLResponse)
def repo_page(owner: str, repo: str) -> str:
    return _repo_page(owner, repo, "analogs")


@app.get("/{owner}/{repo}/{rest:path}")
def repo_page_mode(owner: str, repo: str, rest: str):
    mode = rest.strip("/")
    if mode in MODES:
        return HTMLResponse(_repo_page(owner, repo, mode))
    # Deep GitHub links (/tree/main/src, /issues, ...) land on the main page.
    try:
        ref = parse_repo_ref(f"{owner}/{repo}")
    except InvalidRepoRef:
        raise HTTPException(status_code=404)
    return RedirectResponse(f"/{ref.full_name}", status_code=307)


def _repo_page(owner: str, repo: str, mode: str) -> str:
    try:
        ref = parse_repo_ref(f"{owner}/{repo}")
    except InvalidRepoRef:
        raise HTTPException(status_code=404)
    return _page(title=f"{ref.full_name} | RepoTwin", boot={"repo": ref.full_name, "mode": mode})


def _page(title: str, boot: dict | None) -> str:
    boot_json = json.dumps(
        {"page": boot, "modes": list(MODES), "labels": MODE_LABELS}, ensure_ascii=False
    ).replace("<", "\\u003c")  # can't break out of <script>
    safe_title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return PAGE.replace("__TITLE__", safe_title).replace("__BOOT__", boot_json)
