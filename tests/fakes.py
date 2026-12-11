"""Offline fakes for GitHub and the LLM, shared by pipeline/web tests."""

from __future__ import annotations

from repotwin.card import CARD_SYSTEM
from repotwin.github import RepoInfo, RepoNotFound, SearchHit
from repotwin.judge import JUDGE_SYSTEM

TARGET = RepoInfo(
    full_name="me/uz-tts-bench",
    html_url="https://github.com/me/uz-tts-bench",
    description="Benchmark of TTS models for Uzbek and Kazakh",
    topics=["tts", "benchmark", "uzbek"],
    language="Python",
    pushed_at="2026-12-01",
    readme="# UZ TTS bench\nWe compute MOS and CER for Uzbek voices. Supports a leaderboard.",
)

# name -> (description, same_task, same_domain, language, readme)
CANDIDATES = {
    "a/uz-voice-eval": ("Uzbek speech synthesis evaluation", True, True, "Python",
                        "Evaluate Uzbek TTS. Includes a web demo for listening tests."),
    "b/swahili-tts-bench": ("Benchmark TTS for Swahili", True, False, "Python",
                            "Benchmark TTS for Swahili with MOS prediction and a leaderboard."),
    "c/uzbek-nlp-datasets": ("Uzbek NLP datasets", False, True, "Jupyter Notebook",
                             "Collection of Uzbek text datasets."),
    "d/todo-app": ("A todo app", False, False, "JavaScript", "Todo list."),
}


def repo(name: str) -> RepoInfo:
    if name.lower() == TARGET.full_name:
        return TARGET
    if name not in CANDIDATES:
        raise RepoNotFound(name)
    desc, _, _, lang, readme = CANDIDATES[name]
    return RepoInfo(full_name=name, html_url=f"https://github.com/{name}", description=desc,
                    language=lang, stars=5, pushed_at="2026-11-01", readme=readme)


class FakeGitHub:
    def __init__(self, only=None):
        self.only = only  # restrict which candidates search returns
        self.searches = []

    def get_repo(self, full_name, details=True):
        return repo(full_name)

    def get_readme(self, full_name):
        return repo(full_name).readme

    def search(self, query, per_page=30):
        self.searches.append(query)
        names = self.only if self.only is not None else list(CANDIDATES)
        return [SearchHit(full_name=n, html_url=f"https://github.com/{n}", description=CANDIDATES[n][0])
                for n in names] + [SearchHit(full_name=TARGET.full_name, html_url=TARGET.html_url)]


class FakeLLM:
    def __init__(self):
        self.calls = 0

    def complete_json(self, system, user):
        self.calls += 1
        if system.startswith(CARD_SYSTEM):
            return {
                "problem": "benchmark text-to-speech models", "inputs": "audio", "outputs": "scores",
                "users": "ML researchers", "approach": "MOS and CER metrics", "domain": "Uzbek speech",
                "task_keywords": ["tts benchmark", "speech synthesis evaluation"],
                "domain_keywords": ["uzbek", "kazakh"], "features": ["MOS", "CER", "leaderboard"],
            }
        if system.startswith(JUDGE_SYSTEM):
            name = next(n for n in CANDIDATES if f"Repository: {n}\n" in user)
            _, task, dom, _, _ = CANDIDATES[name]
            return {
                "candidate_summary": f"{name} summary", "same_task": task, "same_domain": "yes" if dom else "no",
                "matches": {"problem": task, "inputs": task, "outputs": task, "users": True, "approach": task, "domain": True},
                "reason": "test",
            }
        return self.extra(system, user)

    def extra(self, system, user):  # README comparison; tests override for specifics
        return {"differences": []}
