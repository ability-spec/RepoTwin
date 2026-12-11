import pytest

from repotwin.cache import DiskCache
from repotwin.embed import HashingEmbedder
from repotwin.github import RateLimited
from repotwin.llm import LLMError
from repotwin.pipeline import EMPTY_CARD_NOTICE, FALLBACK_NOTICE, Engine, Result

from .fakes import FakeGitHub, FakeLLM


def engine(tmp_path, gh=None, llm=None):
    return Engine(gh or FakeGitHub(), llm or FakeLLM(), HashingEmbedder(), DiskCache(tmp_path), workers=2)


@pytest.mark.parametrize(
    "mode,expected",
    [("analogs", ["a/uz-voice-eval"]), ("approach", ["b/swahili-tts-bench"]), ("neighbors", ["c/uzbek-nlp-datasets"])],
)
def test_modes_return_their_group(tmp_path, mode, expected):
    r = engine(tmp_path).similar("https://github.com/me/uz-tts-bench", mode=mode)
    assert [m.full_name for m in r.matches] == expected
    assert r.shown_mode == mode and r.notice is None
    assert r.groups == {"analogs": 1, "approach": 1, "neighbors": 1}  # todo-app dropped
    assert r.judged == 4  # the repo itself was excluded
    assert r.matches[0].total == 7


def test_scores_and_language(tmp_path):
    r = engine(tmp_path).similar("me/uz-tts-bench", mode="analogs")
    m = r.matches[0]
    assert m.matches["language"] is True and m.score == 7


def test_result_cache(tmp_path):
    llm = FakeLLM()
    e = engine(tmp_path, llm=llm)
    r1 = e.similar("me/uz-tts-bench")
    calls = llm.calls
    r2 = e.similar("me/uz-tts-bench")
    assert llm.calls == calls  # nothing recomputed
    assert r2.to_dict() == r1.to_dict()
    assert Result.from_dict(r1.to_dict()).matches[0].full_name == "a/uz-voice-eval"
    e.similar("me/uz-tts-bench", use_cache=False)
    assert llm.calls > calls


def test_fallback_to_approach_when_no_analogs(tmp_path):
    gh = FakeGitHub(only=["b/swahili-tts-bench", "d/todo-app"])
    r = engine(tmp_path, gh=gh).similar("me/uz-tts-bench", mode="analogs")
    assert r.mode == "analogs" and r.shown_mode == "approach"
    assert r.notice == FALLBACK_NOTICE
    assert [m.full_name for m in r.matches] == ["b/swahili-tts-bench"]


def test_empty_result_is_honest(tmp_path):
    r = engine(tmp_path, gh=FakeGitHub(only=["d/todo-app"])).similar("me/uz-tts-bench", mode="neighbors")
    assert r.matches == [] and r.notice is None


def test_llm_down_raises_instead_of_empty(tmp_path):
    class DownLLM(FakeLLM):
        def complete_json(self, system, user):
            if "CANDIDATE" in user:
                raise LLMError("connection refused")
            return super().complete_json(system, user)

    with pytest.raises(LLMError):
        engine(tmp_path, llm=DownLLM()).similar("me/uz-tts-bench")


def test_rate_limit_mid_way_keeps_partial(tmp_path):
    class Limited(FakeGitHub):
        def get_repo(self, full_name, details=True):
            if full_name == "c/uzbek-nlp-datasets":
                raise RateLimited("limit")
            return super().get_repo(full_name, details)

    r = engine(tmp_path, gh=Limited()).similar("me/uz-tts-bench", mode="analogs")
    assert [m.full_name for m in r.matches] == ["a/uz-voice-eval"]
    assert r.errors == 1


def test_bad_mode(tmp_path):
    with pytest.raises(ValueError):
        engine(tmp_path).similar("me/uz-tts-bench", mode="best")


def test_empty_card_gives_notice_and_is_not_cached(tmp_path):
    class NoKeywords(FakeLLM):
        def complete_json(self, system, user):
            data = super().complete_json(system, user)
            if "task_keywords" in data:
                data = {**data, "task_keywords": [], "domain_keywords": []}
            return data

    e = engine(tmp_path, llm=NoKeywords())
    r = e.similar("me/uz-tts-bench")
    assert r.matches == [] and r.notice == EMPTY_CARD_NOTICE
    assert e.cache.get("result", "anything") is None
    import os
    assert not os.path.isdir(tmp_path / "result")


def test_no_cache_also_bypasses_llm_cache(tmp_path):
    from repotwin.llm import CachedLLM

    inner = FakeLLM()
    cache = DiskCache(tmp_path)
    llm = CachedLLM(inner, cache, "m")
    e = Engine(FakeGitHub(), llm, HashingEmbedder(), cache, workers=1)
    e.similar("me/uz-tts-bench")
    n = inner.calls
    e.similar("me/uz-tts-bench")
    assert inner.calls == n  # fully cached
    e.similar("me/uz-tts-bench", use_cache=False)
    assert inner.calls == 2 * n  # every LLM call really repeated
    assert llm.refresh is False  # restored afterwards
