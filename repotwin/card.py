"""Task card: a short structured description of WHAT TASK a repo solves,
kept separate from WHICH DOMAIN it is in. Everything else builds on this split."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .github import RepoInfo
from .llm import LLM
from .safety import untrusted, with_rule

CARD_SYSTEM = """You analyse GitHub repositories for a search engine that finds projects solving the SAME TASK.
Describe the repository below. Keep TWO things strictly separate:
- the TASK: what the software does, independent of subject area
  (e.g. "benchmark text-to-speech models", "convert HTML to Markdown", "track expenses")
- the DOMAIN: the subject area, language, data or audience it applies to
  (e.g. "Uzbek and Kazakh speech", "finance for students", "chess")

Example: an Uzbek speech-synthesis benchmark has
  task_keywords: ["tts benchmark", "speech synthesis evaluation", "voice quality metrics"]
  domain_keywords: ["uzbek", "kazakh", "low-resource languages", "central asia"]
Task keywords and "problem" must NOT contain domain words, and domain keywords must NOT describe the task.
  bad problem:  "evaluates speech synthesis for Uzbek"
  good problem: "evaluates speech synthesis models"

"kind" is what the repository itself is:
- "benchmark": measures or compares other systems (metrics, leaderboard, evaluation suite)
- "dataset": mainly data
- "list": a curated list of links or resources
- "tutorial": course, notes or example code for learning
- "tool": software that does the job itself: app, library, framework, toolkit, model or training code
- "other": none of these is clearly the main purpose

Use only what the repository text supports. If something is unknown, write "unknown".
Answer in English. Return ONLY a JSON object with exactly these keys:
{
  "kind": "benchmark | dataset | list | tutorial | tool | other",
  "problem": "one sentence: what problem it solves",
  "inputs": "what goes in (data, files, user actions)",
  "outputs": "what comes out",
  "users": "who uses it",
  "approach": "how it works technically, one sentence",
  "domain": "subject area, one short phrase",
  "task_keywords": ["2-4 word search phrases about the task", "... 3 to 6 items"],
  "domain_keywords": ["1-3 word phrases about the domain", "... 2 to 5 items"],
  "features": ["concrete capabilities, max 8"]
}"""

KINDS = ("benchmark", "dataset", "list", "tutorial", "tool", "other")
TEXT_FIELDS = ("problem", "inputs", "outputs", "users", "approach", "domain")


def _clean_str(value: Any, limit: int = 300) -> str:
    if value is None:
        return "unknown"
    s = " ".join(str(value).split())
    return s[:limit] if s else "unknown"


def clean_kind(value: Any) -> str:
    """One of KINDS; anything unexpected becomes "other", which never blocks a match."""
    s = str(value or "").strip().lower()
    return s if s in KINDS else "other"


def _clean_list(value: Any, max_items: int, limit: int = 80) -> list[str]:
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        s = " ".join(str(item).split())[:limit].strip()
        if s and s.lower() != "unknown" and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
        if len(out) >= max_items:
            break
    return out


@dataclass
class TaskCard:
    problem: str = "unknown"
    inputs: str = "unknown"
    outputs: str = "unknown"
    users: str = "unknown"
    approach: str = "unknown"
    domain: str = "unknown"
    task_keywords: list[str] = field(default_factory=list)
    domain_keywords: list[str] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    kind: str = "other"

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TaskCard":
        """Tolerant: LLMs return strings instead of lists, extra keys, nulls..."""
        return cls(
            **{f: _clean_str(d.get(f)) for f in TEXT_FIELDS},
            task_keywords=_clean_list(d.get("task_keywords"), 6),
            domain_keywords=_clean_list(d.get("domain_keywords"), 5),
            features=_clean_list(d.get("features"), 8, limit=160),
            kind=clean_kind(d.get("kind")),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def task_text(self) -> str:
        return " | ".join([self.problem, self.inputs, self.outputs, self.approach, ", ".join(self.task_keywords)])

    def domain_text(self) -> str:
        return " | ".join([self.domain, self.users, ", ".join(self.domain_keywords)])

    def full_text(self) -> str:
        return self.task_text() + " | " + self.domain_text()


def repo_digest(repo: RepoInfo, readme_chars: int = 5000, tree_items: int = 50) -> str:
    """Compact text view of a repo for the LLM."""
    langs = ", ".join(sorted(repo.languages, key=repo.languages.get, reverse=True)[:5]) or (repo.language or "unknown")
    parts = [
        f"Description: {repo.description or '(none)'}",
        f"Topics: {', '.join(repo.topics) or '(none)'}",
        f"Languages: {langs}",
    ]
    if repo.tree:
        parts.append("Files:\n" + "\n".join(repo.tree[:tree_items]))
    readme = repo.readme.strip()
    parts.append("README:\n" + (readme[:readme_chars] if readme else "(no README)"))
    # full_name comes from GitHub and is validated; everything else is the repo author's text
    return f"Repository: {repo.full_name}\n" + untrusted("\n\n".join(parts))


def extract_card(llm: LLM, repo: RepoInfo) -> TaskCard:
    return TaskCard.from_dict(llm.complete_json(with_rule(CARD_SYSTEM), repo_digest(repo)))
