from repotwin.card import CARD_SYSTEM, TaskCard, extract_card, repo_digest
from repotwin.github import RepoInfo


def repo():
    return RepoInfo(
        full_name="acme/voice-bench",
        html_url="https://github.com/acme/voice-bench",
        description="Benchmark for Uzbek TTS",
        topics=["tts"],
        language="Python",
        languages={"Python": 900, "Shell": 100},
        readme="# Voice bench\nEvaluates TTS models.",
        tree=["bench.py"],
    )


def test_from_dict_is_tolerant():
    card = TaskCard.from_dict({
        "problem": "  Evaluates   TTS  ",
        "inputs": None,
        "task_keywords": "tts benchmark, speech eval, tts benchmark, unknown",
        "domain_keywords": ["uzbek", "", "kazakh"],
        "features": 42,
        "extra": "ignored",
    })
    assert card.problem == "Evaluates TTS"
    assert card.inputs == "unknown"
    assert card.outputs == "unknown"
    assert card.task_keywords == ["tts benchmark", "speech eval"]
    assert card.domain_keywords == ["uzbek", "kazakh"]
    assert card.features == []


def test_digest_contains_key_parts():
    d = repo_digest(repo())
    assert "acme/voice-bench" in d and "Python, Shell" in d and "bench.py" in d and "Evaluates TTS" in d


def test_extract_card_uses_card_prompt():
    class FakeLLM:
        def complete_json(self, system, user):
            assert system.startswith(CARD_SYSTEM) and "untrusted" in system
            assert "acme/voice-bench" in user
            return {"problem": "benchmark TTS", "task_keywords": ["tts benchmark"], "domain_keywords": ["uzbek"]}

    card = extract_card(FakeLLM(), repo())
    assert card.problem == "benchmark TTS"
    assert "tts benchmark" in card.task_text()
    assert "uzbek" in card.domain_text()
    assert "uzbek" not in card.task_text()


def test_kind_is_validated():
    assert TaskCard.from_dict({"kind": " Benchmark "}).kind == "benchmark"
    assert TaskCard.from_dict({"kind": "spaceship"}).kind == "other"
    assert TaskCard.from_dict({}).kind == "other"
