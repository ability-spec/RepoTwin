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
@app.get("/healthz")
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
@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _page(title="repotwin", boot=None)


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
    return _page(title=f"{ref.full_name} · repotwin", boot={"repo": ref.full_name, "mode": mode})


def _page(title: str, boot: dict | None) -> str:
    boot_json = json.dumps(
        {"page": boot, "modes": list(MODES), "labels": MODE_LABELS}, ensure_ascii=False
    ).replace("<", "\\u003c")  # can't break out of <script>
    safe_title = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return PAGE.replace("__TITLE__", safe_title).replace("__BOOT__", boot_json)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --bg:#fbfbfa; --fg:#1d1d1b; --muted:#6b6b66; --line:#e4e3de; --card:#fff; --accent:#2f5d50; --ok:#2f7a4f; --chip:#f0efea; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#141413; --fg:#ecebe6; --muted:#9a9a93; --line:#2c2c29; --card:#1c1c1a; --accent:#8cc5b0; --ok:#7fc79b; --chip:#262624; }
  }
  * { box-sizing:border-box }
  body { margin:0; background:var(--bg); color:var(--fg); font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif }
  main { max-width:860px; margin:0 auto; padding:32px 20px 64px }
  a { color:var(--accent) }
  h1 { font-size:26px; margin:0 0 4px; word-break:break-word }
  .muted { color:var(--muted) }
  .brand { font-weight:600; text-decoration:none; color:var(--fg) }
  form { display:flex; gap:8px; margin:24px 0 }
  input { flex:1; padding:10px 12px; border:1px solid var(--line); border-radius:8px; background:var(--card); color:var(--fg); font:inherit }
  button { padding:10px 16px; border:0; border-radius:8px; background:var(--accent); color:var(--bg); font:inherit; cursor:pointer }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px 18px; margin:12px 0 }
  .tabs { display:flex; gap:6px; flex-wrap:wrap; margin:24px 0 8px; border-bottom:1px solid var(--line) }
  .tabs a { padding:8px 12px; text-decoration:none; color:var(--muted); border-bottom:2px solid transparent; margin-bottom:-1px }
  .tabs a.on { color:var(--fg); border-color:var(--accent); font-weight:600 }
  .notice { background:var(--chip); border-radius:8px; padding:10px 14px; margin:12px 0 }
  .row { display:flex; justify-content:space-between; gap:12px; align-items:baseline; flex-wrap:wrap }
  .name { font-weight:600; font-size:17px; word-break:break-word }
  .score { font-weight:600; white-space:nowrap }
  .chips { display:flex; flex-wrap:wrap; gap:6px; margin:8px 0 }
  .chip { font-size:13px; padding:2px 8px; border-radius:99px; background:var(--chip); color:var(--muted) }
  .chip.yes { color:var(--ok) }
  .diff { font-size:14px; margin:4px 0 }
  .diff q { color:var(--muted) }
  .err { color:#b4442f }
  footer { margin-top:32px; font-size:13px }
</style>
</head>
<body>
<main id="app"></main>
<script>
const BOOT = __BOOT__;
const app = document.getElementById("app");

function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") n.className = v; else n.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) n.append(k.nodeType ? k : String(k));
  return n;
}
const gh = (name) => "https://github.com/" + name;  // names are validated server-side

function header() {
  return el("p", {}, el("a", {href: "/", class: "brand"}, "repotwin"),
    el("span", {class: "muted"}, " · repos that solve the same task, not just the same topic"));
}

function searchForm() {
  return el("form", {action: "/go", method: "get"},
    el("input", {name: "repo", placeholder: "github.com/owner/repo", required: "", "aria-label": "GitHub repository"}),
    el("button", {type: "submit"}, "Find twins"));
}

function renderIndex() {
  app.append(header(), el("h1", {}, "Swap github.com for gitrepotwin.com"),
    el("p", {class: "muted"}, "github.com/owner/repo → gitrepotwin.com/owner/repo. Or paste a link:"), searchForm());
  if (location.search.includes("error=1")) app.append(el("p", {class: "err"}, "That doesn't look like a GitHub repo."));
}

function renderMatch(m) {
  const chips = el("div", {class: "chips"});
  for (const [k, ok] of Object.entries(m.matches)) chips.append(el("span", {class: "chip" + (ok ? " yes" : "")}, (ok ? "✓ " : "· ") + k));
  const card = el("div", {class: "card"},
    el("div", {class: "row"},
      el("a", {class: "name", href: gh(m.full_name), target: "_blank", rel: "noopener"}, m.full_name),
      el("span", {class: "score", title: "checklist items that match"}, `${m.score}/${m.total} match · ★${m.stars}`)),
    el("div", {}, m.summary || m.description || ""),
    chips,
    el("div", {class: "muted"}, "Why: " + (m.reason || "—")));
  for (const d of m.differences || []) {
    card.append(el("div", {class: "diff"}, el("b", {}, d.label + ": "), d.feature + " ", el("q", {}, d.quote)));
  }
  return card;
}

async function renderRepo(repo, mode) {
  app.append(header(), el("h1", {}, repo),
    el("p", {}, el("a", {href: gh(repo), target: "_blank", rel: "noopener"}, "Open on GitHub")));
  const tabs = el("nav", {class: "tabs"});
  for (const m of BOOT.modes) tabs.append(el("a", {href: `/${repo}/${m}`, class: m === mode ? "on" : ""}, BOOT.labels[m]));
  app.append(tabs);
  const body = el("div", {}, el("p", {class: "muted"}, "Reading the repo, searching GitHub and checking candidates… this can take a minute the first time."));
  app.append(body);

  let data;
  try {
    const r = await fetch(`/api/similar/${repo}?mode=${encodeURIComponent(mode)}`);
    data = await r.json();
    if (!r.ok) throw new Error(data.error || "Something went wrong.");
  } catch (e) {
    body.replaceChildren(el("p", {class: "err"}, e.message || "Network error."));
    return;
  }
  body.replaceChildren();
  body.append(el("div", {class: "card"},
    el("div", {}, el("b", {}, "Task: "), data.card.problem),
    el("div", {}, el("b", {}, "Domain: "), data.card.domain)));
  // Each tab runs its own search, so only the active tab's count is meaningful.
  const active = tabs.querySelector("a.on");
  if (active) active.textContent = `${BOOT.labels[mode]} (${data.shown_mode === mode ? data.matches.length : 0})`;
  if (data.notice) body.append(el("div", {class: "notice"}, data.notice));
  if (!data.matches.length) body.append(el("p", {}, "Nothing found here. That's an honest answer: we only show projects the checker agreed on."));
  for (const m of data.matches) body.append(renderMatch(m));
  body.append(el("footer", {class: "muted"},
    `Searched ${data.candidates_found} repos, checked ${data.judged}. Queries: ${data.queries.join(" | ")}. ` +
    "Scores count matching checklist items; they are not a percentage. Feature differences come from READMEs, not code."));
  app.append(searchForm());
}

if (BOOT.page) renderRepo(BOOT.page.repo, BOOT.page.mode); else renderIndex();
</script>
</body>
</html>
"""
