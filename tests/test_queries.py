import pytest

from repotwin.card import TaskCard
from repotwin.github import GitHubError, RateLimited, SearchHit
from repotwin.queries import KIND_QUALIFIERS, QUALIFIERS, build_queries, collect_candidates

CARD = TaskCard(
    task_keywords=["TTS benchmark", "speech synthesis evaluation metrics suite", "voice: quality"],
    domain_keywords=["Uzbek", "low-resource languages", "kazakh"],
)


def test_analogs_mix_task_and_domain():
    qs = build_queries(CARD, "analogs")
    assert qs[0] == f"tts benchmark uzbek {QUALIFIERS}"
    assert f"speech synthesis uzbek {QUALIFIERS}" in qs  # combined: max 2 task words
    assert f"tts benchmark low-resource languages {QUALIFIERS}" in qs
    assert qs[-1] == f"tts benchmark {QUALIFIERS}"  # plain task query keeps 3 words
    assert len(qs) <= 4
    assert "in:" in QUALIFIERS and "readme" in QUALIFIERS


def test_approach_has_no_domain_words():
    qs = build_queries(CARD, "approach")
    assert all("uzbek" not in q and "kazakh" not in q for q in qs)
    assert f"voice quality {QUALIFIERS}" in qs  # ':' stripped, no fake qualifier
    assert f"speech synthesis evaluation {QUALIFIERS}" in qs


def test_neighbors_are_domain_only():
    assert build_queries(CARD, "neighbors")[0] == f"uzbek {QUALIFIERS}"


def test_unknown_mode():
    with pytest.raises(ValueError):
        build_queries(CARD, "nope")


def test_empty_card_gives_no_queries():
    assert build_queries(TaskCard(), "analogs") == []


class FakeGH:
    def __init__(self, results):
        self.results = results

    def search(self, q, per_page=30):
        r = self.results[q]
        if isinstance(r, Exception):
            raise r
        return r


def hit(name, fork=False):
    return SearchHit(full_name=name, html_url=f"https://github.com/{name}", fork=fork)


def test_collect_dedupes_and_excludes():
    gh = FakeGH({
        "q1": [hit("me/repo"), hit("a/one"), hit("b/fork", fork=True)],
        "q2": GitHubError("422"),
        "q3": [hit("A/One"), hit("c/two")],
    })
    out = collect_candidates(gh, ["q1", "q2", "q3"], exclude="Me/Repo")
    assert [h.full_name for h in out] == ["a/one", "c/two"]
    assert [h.query_rank for h in out] == [2, 2]  # position in that query's GitHub results


def test_rate_limit_keeps_partial_results_or_raises():
    gh = FakeGH({"q1": [hit("a/one")], "q2": RateLimited("x")})
    assert [h.full_name for h in collect_candidates(gh, ["q1", "q2"], "me/r")] == ["a/one"]
    with pytest.raises(RateLimited):
        collect_candidates(FakeGH({"q2": RateLimited("x")}), ["q2"], "me/r")


def test_benchmark_is_searched_by_noun_not_verb():
    # keywords as the live model wrote them for central-asian-voice-benchmark
    card = TaskCard(
        kind="benchmark",
        task_keywords=["evaluate speech recognition", "benchmark translation systems", "evaluate dubbing"],
        domain_keywords=["uzbek", "kazakh"],
    )
    approach = build_queries(card, "approach")
    assert f"speech recognition benchmark {KIND_QUALIFIERS}" in approach
    assert f"translation benchmark {KIND_QUALIFIERS}" in approach
    assert len(approach) == 4
    analogs = build_queries(card, "analogs")
    assert analogs[-1] == f"speech recognition benchmark {KIND_QUALIFIERS}" and len(analogs) == 4
    assert all("benchmark in:" not in q for q in build_queries(card, "neighbors"))
