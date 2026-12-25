"""Turn a task card into GitHub search queries, differently for each mode.

  analogs   = same task + same domain   -> task words AND domain words
  approach  = same task, other domains  -> task words only
  neighbors = same domain, other tasks  -> domain words only

GitHub search ANDs all words, so queries stay short or they return nothing.
"""

from __future__ import annotations

import re

from .card import TaskCard
from .github import GitHubClient, GitHubError, RateLimited, SearchHit

MODES = ("analogs", "approach", "neighbors")
MODE_LABELS = {
    "analogs": "Analogs",
    "approach": "Same task, other domains",
    "neighbors": "Same domain, other tasks",
}
# Without in:readme GitHub only searches name/description/topics, and small repos
# often have an empty description: their README is where the words are.
QUALIFIERS = "in:name,description,topics,readme archived:false"

# For these kinds the noun matters more than the verb: "evaluate speech recognition" finds
# Whisper, "speech recognition benchmark" finds benchmarks. No in:readme here, because almost
# every model README mentions a benchmark somewhere.
KIND_NOUN = {"benchmark": "benchmark", "dataset": "dataset", "list": "awesome", "tutorial": "tutorial"}
KIND_QUALIFIERS = "in:name,description,topics archived:false"
_KIND_WORDS = re.compile(
    r"^(evaluat\w*|benchmark\w*|measur\w*|assess\w*|compar\w*|metrics?|leaderboards?|test(s|ing)?"
    r"|datasets?|corpus|corpora|awesome|curated|lists?|tutorials?|courses?|models?|systems?|of|for|the|and)$"
)

_ALLOWED = re.compile(r"[^\w\s+#.-]", re.UNICODE)


def _clean(phrase: str, max_words: int) -> str:
    s = _ALLOWED.sub(" ", phrase.lower())  # drops ':' (qualifiers), quotes, brackets...
    words = [w for w in s.split() if w.strip(".-")]
    return " ".join(words[:max_words])


def kind_queries(card: TaskCard, max_queries: int) -> list[str]:
    """"evaluate speech recognition" + kind benchmark -> "speech recognition benchmark"."""
    noun = KIND_NOUN.get(card.kind)
    if not noun:
        return []
    out: list[str] = []
    for keyword in card.task_keywords:
        subject = [w for w in _clean(keyword, 6).split() if not _KIND_WORDS.match(w)][:2]
        q = f"{' '.join(subject)} {noun} {KIND_QUALIFIERS}"
        if subject and q not in out:
            out.append(q)
    return out[:max_queries]


def build_queries(card: TaskCard, mode: str, max_queries: int = 4) -> list[str]:
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}; expected one of {MODES}")
    task = [q for q in (_clean(k, 3) for k in card.task_keywords) if q]
    domain = [q for q in (_clean(k, 2) for k in card.domain_keywords) if q]

    raw: list[str] = []
    if mode == "analogs":
        if domain:
            # every word must match, so combined queries use at most 2 task words + the domain
            short = [" ".join(t.split()[:2]) for t in task]
            for t in short[:2]:
                raw.append(f"{t} {domain[0]}")
            if len(domain) > 1 and short:
                raw.append(f"{short[0]} {domain[1]}")
        raw.extend(task[:1])  # safety net: plain task query
    elif mode == "approach":
        raw.extend(task[:max_queries])
    else:  # neighbors
        raw.extend(domain[:max_queries])

    out: list[str] = []
    for q in raw:
        if q and q not in out:
            out.append(q)
    plain = [f"{q} {QUALIFIERS}" for q in out]
    if mode == "analogs":
        by_kind = kind_queries(card, 1)
    elif mode == "approach":
        by_kind = kind_queries(card, max_queries - 1)
    else:
        by_kind = []
    # Always leave room for the kind queries; the plain ones fill the rest.
    return plain[: max_queries - len(by_kind)] + by_kind


def collect_candidates(
    gh: GitHubClient,
    queries: list[str],
    exclude: str,
    per_query: int = 30,
    limit: int = 120,
) -> list[SearchHit]:
    """Run queries, merge results, drop the repo itself and forks, keep first-seen order."""
    seen = {exclude.lower()}
    out: list[SearchHit] = []
    for q in queries:
        try:
            hits = gh.search(q, per_page=per_query)
        except RateLimited:
            if out:
                break  # work with what we have
            raise
        except GitHubError:
            continue  # e.g. 422 on an odd query: skip it
        for rank, h in enumerate(hits, 1):
            name = h.full_name.lower()
            if name in seen or h.fork:
                continue
            seen.add(name)
            h.query_rank = rank
            out.append(h)
        if len(out) >= limit:
            break
    return out[:limit]
