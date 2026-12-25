"""The whole flow for one request:

repo -> task card -> mode queries -> GitHub search -> prefilter -> LLM judge -> grouped matches
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Any

from .cache import DiskCache
from .card import TaskCard, extract_card
from .compare import compare_readmes
from .config import Settings
from .embed import Embedder, make_embedder, shortlist, stage_one
from .factory import build_cache, build_github, build_llm
from .github import GitHubError, RateLimited, RepoInfo
from .judge import Verdict, judge_candidate
from .llm import LLM, LLMError
from .queries import MODES, build_queries, collect_candidates
from .repo_ref import parse_repo_ref

RESULT_TTL = 24 * 3600
PIPELINE_VERSION = "v5"  # bump when prompts/logic change, to invalidate cached results

FALLBACK_NOTICE = "No direct analogs found. Showing projects that solve the same task in other domains."
EMPTY_CARD_NOTICE = (
    "Could not work out what this repo does (no usable keywords from its README), so nothing was searched. "
    "This is a problem on our side, not proof that no similar projects exist."
)


@dataclass
class Match:
    full_name: str
    html_url: str
    description: str
    stars: int
    language: str | None
    group: str
    score: int
    total: int
    matches: dict[str, bool]
    reason: str
    summary: str
    prefilter_score: float
    differences: list[dict[str, str]] = field(default_factory=list)
    facts: dict[str, dict[str, str]] = field(default_factory=dict)


@dataclass
class Result:
    target: dict[str, Any]
    mode: str
    shown_mode: str
    notice: str | None
    card: dict[str, Any]
    queries: list[str]
    candidates_found: int
    judged: int
    groups: dict[str, int]
    matches: list[Match]
    errors: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Result":
        d = dict(d)
        d["matches"] = [Match(**m) for m in d.get("matches", [])]
        return cls(**d)


@dataclass
class _ModeRun:
    queries: list[str]
    candidates_found: int
    judged: list[tuple[Verdict, RepoInfo, float]]
    errors: int


class Engine:
    def __init__(
        self,
        gh: Any,
        llm: LLM,
        embedder: Embedder,
        cache: DiskCache | None = None,
        judge_limit: int = 12,
        stage_one_limit: int = 30,
        workers: int = 4,
    ):
        self.gh = gh
        self.llm = llm
        self.embedder = embedder
        self.cache = cache or DiskCache("/tmp/repotwin-cache", enabled=False)
        self.judge_limit = judge_limit
        self.stage_one_limit = stage_one_limit
        self.workers = max(1, workers)

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "Engine":
        settings = settings or Settings.from_env()
        cache = build_cache(settings)
        return cls(
            build_github(settings, cache), build_llm(settings, cache), make_embedder(settings.embed_model), cache,
            workers=settings.llm_workers,
        )

    # ------------------------------------------------------------------
    def similar(
        self,
        repo_text: str,
        mode: str = "analogs",
        limit: int = 8,
        compare_top: int = 0,
        use_cache: bool = True,
    ) -> Result:
        """compare_top: for the best N matches also list README differences (1 extra LLM call each)."""
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        ref = parse_repo_ref(repo_text)
        repo = self.gh.get_repo(ref.full_name)
        key = f"{PIPELINE_VERSION}|{repo.full_name.lower()}|{repo.pushed_at}|{mode}|{limit}|{compare_top}"
        if use_cache:
            cached = self.cache.get("result", key, max_age=RESULT_TTL)
            if cached is not None:
                return Result.from_dict(cached)

        refresh_before = getattr(self.llm, "refresh", None)
        if not use_cache and refresh_before is not None:
            self.llm.refresh = True  # really recompute, don't replay cached LLM answers
        try:
            return self._compute(repo, mode, limit, compare_top, key)
        finally:
            if refresh_before is not None:
                self.llm.refresh = refresh_before

    def _compute(self, repo: RepoInfo, mode: str, limit: int, compare_top: int, key: str) -> Result:
        card = extract_card(self.llm, repo)
        run = self._run_mode(repo, card, mode)
        shown_mode, notice = mode, None
        selected = self._select(run, mode, limit)

        if not run.queries:
            notice = EMPTY_CARD_NOTICE
        elif mode == "analogs" and not selected:
            # Niche repos often have no direct analogs; the same task elsewhere is the useful answer.
            fallback = self._run_mode(repo, card, "approach")
            alt = self._select(fallback, "approach", limit)
            if alt:
                run = _merge(run, fallback)
                selected, shown_mode, notice = alt, "approach", FALLBACK_NOTICE

        for verdict, cand, _ in selected[:compare_top]:
            try:
                verdict.differences = compare_readmes(self.llm, repo, cand)
            except LLMError:
                verdict.differences = []  # comparison is a bonus; never fail the request on it

        groups = {m: 0 for m in MODES}
        for v, _, _ in run.judged:
            if v.group:
                groups[v.group] += 1

        result = Result(
            target={
                "full_name": repo.full_name, "html_url": repo.html_url, "description": repo.description,
                "stars": repo.stars, "language": repo.language,
            },
            mode=mode,
            shown_mode=shown_mode,
            notice=notice,
            card=card.to_dict(),
            queries=run.queries,
            candidates_found=run.candidates_found,
            judged=len(run.judged),
            groups=groups,
            matches=[_to_match(v, info, sim) for v, info, sim in selected],
            errors=run.errors,
        )
        if run.queries:  # don't cache a failure for 24h
            self.cache.set("result", key, result.to_dict())
        return result

    # ------------------------------------------------------------------
    def _run_mode(self, repo: RepoInfo, card: TaskCard, mode: str) -> _ModeRun:
        queries = build_queries(card, mode)
        hits = collect_candidates(self.gh, queries, exclude=repo.full_name)
        query_text = {"analogs": card.full_text(), "approach": card.task_text(), "neighbors": card.domain_text()}[mode]
        pool_hits = stage_one(self.embedder, query_text, hits, keep=self.stage_one_limit)
        readmes = self._readmes([h.full_name for h in pool_hits])
        kind = "other" if mode == "neighbors" else card.kind  # neighbors do other tasks, any kind is fine
        short = shortlist(self.embedder, query_text, pool_hits, readmes, top_k=self.judge_limit, kind=kind)

        def judge_one(item):
            hit, sim = item
            try:
                cand = self.gh.get_repo(hit.full_name)
                return judge_candidate(self.llm, repo, card, cand), cand, sim, None
            except (GitHubError, LLMError) as e:  # RateLimited is a GitHubError too
                return None, None, sim, e

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            outcomes = list(pool.map(judge_one, short))  # keeps shortlist order

        judged, errors, fatal = [], 0, None
        for verdict, cand, sim, err in outcomes:
            if err is not None:
                errors += 1
                if isinstance(err, (LLMError, RateLimited)):
                    fatal = err
                continue
            judged.append((verdict, cand, sim))
        if short and not judged and fatal is not None:
            # LLM down or GitHub limit hit before anything was judged: say so, not "no results".
            raise fatal
        return _ModeRun(queries, len(hits), judged, errors)

    def _readmes(self, names: list[str]) -> dict[str, str]:
        """README per candidate for ranking. Failures just mean 'rank on metadata'."""

        def one(name: str) -> tuple[str, str]:
            try:
                return name, self.gh.get_readme(name)
            except GitHubError:
                return name, ""

        # GitHub calls are I/O-bound and cached; this does not touch the LLM.
        with ThreadPoolExecutor(max_workers=8) as pool:
            return dict(pool.map(one, names))

    @staticmethod
    def _select(run: _ModeRun, mode: str, limit: int) -> list[tuple[Verdict, RepoInfo, float]]:
        picked = [t for t in run.judged if t[0].group == mode]
        picked.sort(key=lambda t: (-t[0].score, -t[2]))
        return picked[:limit]


def _merge(a: _ModeRun, b: _ModeRun) -> _ModeRun:
    seen = {v.full_name.lower() for v, _, _ in a.judged}
    extra = [t for t in b.judged if t[0].full_name.lower() not in seen]
    return _ModeRun(a.queries + [q for q in b.queries if q not in a.queries],
                    a.candidates_found + b.candidates_found, a.judged + extra, a.errors + b.errors)


def _to_match(v: Verdict, info: RepoInfo, sim: float) -> Match:
    return Match(
        full_name=info.full_name, html_url=info.html_url, description=info.description, stars=info.stars,
        language=info.language, group=v.group or "", score=v.score, total=v.total, matches=v.matches,
        reason=v.reason, summary=v.summary, prefilter_score=round(sim, 4), differences=list(v.differences),
        facts=v.facts,
    )
