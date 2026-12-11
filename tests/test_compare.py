from repotwin.cache import DiskCache
from repotwin.compare import COMPARE_SYSTEM, compare_readmes
from repotwin.embed import HashingEmbedder
from repotwin.github import RepoInfo
from repotwin.llm import LLMError
from repotwin.pipeline import Engine

from .fakes import FakeGitHub, FakeLLM

A = RepoInfo(full_name="me/a", html_url="", readme="# A\nWe compute **MOS** and CER for Uzbek voices. Supports a leaderboard.")
B = RepoInfo(full_name="x/b", html_url="", readme="# B\nBenchmark TTS for Swahili with MOS prediction and a leaderboard.\nShips a Docker image for offline runs.")


class OneShot:
    def __init__(self, answer):
        self.answer = answer

    def complete_json(self, system, user):
        assert system.startswith(COMPARE_SYSTEM) and "untrusted" in system
        return self.answer


def test_keeps_only_verbatim_quotes_present_on_one_side():
    llm = OneShot({"differences": [
        {"feature": "Docker", "present_in": "B", "quote": "Ships a Docker image for offline runs."},
        {"feature": "MOS/CER", "present_in": "A", "quote": "We compute MOS and CER"},  # markdown ** ignored
        {"feature": "GPU support", "present_in": "B", "quote": "Runs on multiple GPUs out of the box"},  # invented
        {"feature": "Leaderboard", "present_in": "A", "quote": "Supports a leaderboard"},  # B mentions it too
        {"feature": "Too short", "present_in": "B", "quote": "Docker"},
        {"feature": "Bad side", "present_in": "C", "quote": "Ships a Docker image"},
        "garbage",
    ]})
    out = compare_readmes(llm, A, B)
    assert [(d["side"], d["feature"]) for d in out] == [("candidate", "Docker"), ("target", "MOS/CER")]
    assert out[0]["label"] == "They have, not found in yours"


def test_quote_in_both_readmes_is_dropped():
    llm = OneShot({"differences": [{"feature": "lb", "present_in": "A", "quote": "and a leaderboard"}]})
    assert compare_readmes(llm, RepoInfo("me/a", "", readme="x y and a leaderboard"), B) == []


def test_no_readme_or_bad_shape():
    assert compare_readmes(OneShot({}), RepoInfo("me/a", "", readme=""), B) == []
    assert compare_readmes(OneShot({"differences": "nope"}), A, B) == []


def test_pipeline_compare_top_and_llm_failure_is_not_fatal(tmp_path):
    class LLM(FakeLLM):
        def extra(self, system, user):
            if "swahili" in user.lower():
                raise LLMError("timeout")
            return {"differences": [{"feature": "web demo", "present_in": "B",
                                     "quote": "Includes a web demo for listening tests."}]}

    e = Engine(FakeGitHub(), LLM(), HashingEmbedder(), DiskCache(tmp_path))
    r = e.similar("me/uz-tts-bench", mode="analogs", compare_top=1)
    assert r.matches[0].differences[0]["feature"] == "web demo"
    r2 = e.similar("me/uz-tts-bench", mode="approach", compare_top=1)
    assert r2.matches[0].full_name == "b/swahili-tts-bench" and r2.matches[0].differences == []
