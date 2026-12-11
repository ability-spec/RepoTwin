"""Measure quality on repos where you already know the right answers.

labeled.json:
[
  {"repo": "owner/name", "mode": "analogs", "relevant": ["owner/a", "owner/b"], "note": "optional"}
]

Fallback: when "analogs" finds nothing, the user sees "same task, other domains"
instead. Those rows are scored against the analogs labels (that's what the user got:
if real analogs exist, missing them IS a failure) but they are counted and also
excluded in a second set of numbers, so a fallback can't silently blur the metric.

Labels are never complete (there may be good matches you didn't list), so
precision@k from labels is a LOWER bound. Use --review to dump the top-k into
a CSV and mark each row by hand: that gives the real precision.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .github import GitHubError
from .llm import LLMError
from .queries import MODES
from .repo_ref import InvalidRepoRef, parse_repo_ref


@dataclass
class ItemScore:
    repo: str
    mode: str
    returned: list[str]
    relevant: list[str]
    hits: int = 0
    precision: float = 0.0
    recall: float = 0.0
    hit: bool = False
    error: str | None = None
    scores: list[int] = field(default_factory=list)
    shown_mode: str = ""

    @property
    def fallback(self) -> bool:
        return bool(self.shown_mode) and self.shown_mode != self.mode


def load_labeled(path: Path | str) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("labeled file must be a JSON list")
    items = []
    for i, d in enumerate(data):
        if not isinstance(d, dict) or "repo" not in d or not isinstance(d.get("relevant"), list):
            raise ValueError(f"item {i}: needs 'repo' and a 'relevant' list")
        mode = d.get("mode", "analogs")
        if mode not in MODES:
            raise ValueError(f"item {i}: bad mode {mode!r}")
        items.append({
            "repo": parse_repo_ref(d["repo"]).full_name,
            "mode": mode,
            "relevant": [parse_repo_ref(r).full_name for r in d["relevant"]],
        })
    return items


def score_item(repo: str, mode: str, returned: list[str], relevant: list[str], k: int) -> ItemScore:
    top = [r.lower() for r in returned[:k]]
    rel = {r.lower() for r in relevant}
    hits = sum(1 for r in top if r in rel)
    return ItemScore(
        repo=repo, mode=mode, returned=returned[:k], relevant=relevant, hits=hits,
        precision=hits / k if k else 0.0,
        recall=hits / len(rel) if rel else 0.0,
        hit=hits > 0,
    )


def evaluate(engine: Any, items: list[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    rows: list[ItemScore] = []
    for it in items:
        try:
            result = engine.similar(it["repo"], mode=it["mode"], limit=k)
        except (GitHubError, LLMError, InvalidRepoRef) as e:
            rows.append(ItemScore(it["repo"], it["mode"], [], it["relevant"], error=str(e)))
            continue
        # On fallback the shown list is another mode: score what the user actually sees.
        returned = [m.full_name for m in result.matches]
        s = score_item(it["repo"], it["mode"], returned, it["relevant"], k)
        s.scores = [m.score for m in result.matches[:k]]
        s.shown_mode = result.shown_mode
        rows.append(s)
    ok = [r for r in rows if r.error is None]
    direct = [r for r in ok if not r.fallback]
    return {
        "k": k,
        "items": len(rows),
        "errors": len(rows) - len(ok),
        "fallbacks": len(ok) - len(direct),
        **_means(ok, k, ""),
        **_means(direct, k, "_no_fallback"),
        "rows": rows,
    }


def _means(rows: list[ItemScore], k: int, suffix: str) -> dict[str, float | None]:
    if not rows:
        return {f"precision@{k}{suffix}": None, f"recall@{k}{suffix}": None, f"hit@{k}{suffix}": None}
    n = len(rows)
    return {
        f"precision@{k}{suffix}": round(sum(r.precision for r in rows) / n, 3),
        f"recall@{k}{suffix}": round(sum(r.recall for r in rows) / n, 3),
        f"hit@{k}{suffix}": round(sum(r.hit for r in rows) / n, 3),
    }


def write_review_csv(rows: list[ItemScore], path: Path | str) -> None:
    """One line per returned repo; fill the 'correct' column with y/n by hand."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["repo", "mode", "shown_mode", "rank", "candidate", "score_of_7", "in_labels", "correct"])
        for r in rows:
            rel = {x.lower() for x in r.relevant}
            for i, cand in enumerate(r.returned, 1):
                score = r.scores[i - 1] if i - 1 < len(r.scores) else ""
                w.writerow([r.repo, r.mode, r.shown_mode, i, cand, score, "yes" if cand.lower() in rel else "", ""])
