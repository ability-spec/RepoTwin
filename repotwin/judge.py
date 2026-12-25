"""LLM judge: for one candidate decide same_task / same_domain and compare a
fixed checklist. The checklist gives an honest score ("5 of 7 match"),
which we show instead of a fake "% similar"."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

from .card import TaskCard, clean_kind, repo_digest
from .github import RepoInfo
from .llm import LLM
from .safety import untrusted, with_rule

LLM_FIELDS = ("problem", "inputs", "outputs", "users", "approach", "domain")
# "language" = same primary programming language, computed from GitHub data, not asked.
# (It used to be called "stack", which promised more than it checks: two Python repos
# can have completely different libraries and architecture.)
CHECK_FIELDS = LLM_FIELDS + ("language",)

JUDGE_SYSTEM = """You judge whether a CANDIDATE GitHub repository is similar to a TARGET project.
TARGET is given as a task card. CANDIDATE is given as raw repository text.

Answer two SEPARATE questions:
- same_task: would a user of TARGET accept CANDIDATE as a solution to the same problem
  (same kind of inputs -> same kind of outputs), even if it is for another subject area?
  Sharing a buzzword, a library, a field or a language is NOT the same task.
  Doing X and measuring X are DIFFERENT tasks: a speech recognition model is not the same task
  as a speech recognition benchmark, and a dataset is not the same task as a tool that uses it.
- same_domain: is CANDIDATE about the same subject area / human language / data / audience as TARGET?

"candidate_kind" is what CANDIDATE itself is: "benchmark" (measures or compares other systems),
"dataset", "list" (curated links), "tutorial", "tool" (does the job itself: app, library, toolkit,
model or training code) or "other" (not clear).

Then compare field by field. A field is true only if it is clearly the same for both.
Judge only from the candidate text. If it is too thin to tell, answer false.

"facts" says the same in words, for the page: 1 to 5 plain words for TARGET ("yours") and for
CANDIDATE ("theirs") in each field. No full sentences. If the text doesn't say, use "".
In "reason" say "your project" and "this one". Never write TARGET or CANDIDATE there.

Return ONLY a JSON object:
{
  "candidate_summary": "one sentence: what the candidate does",
  "candidate_kind": "benchmark | dataset | list | tutorial | tool | other",
  "reason": "one short sentence: the main similarity or difference in what they DO",
  "same_task": true or false,
  "same_domain": true or false,
  "matches": {"problem": bool, "inputs": bool, "outputs": bool, "users": bool, "approach": bool, "domain": bool},
  "facts": {"problem": {"yours": "", "theirs": ""}, "inputs": {"yours": "", "theirs": ""},
            "outputs": {"yours": "", "theirs": ""}, "users": {"yours": "", "theirs": ""},
            "approach": {"yours": "", "theirs": ""}, "domain": {"yours": "", "theirs": ""}}
}"""

GROUPS = {(True, True): "analogs", (True, False): "approach", (False, True): "neighbors"}


def group_for(same_task: bool, same_domain: bool) -> str | None:
    return GROUPS.get((same_task, same_domain))


def to_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in {"true", "yes", "y", "1"}
    return False


def kinds_conflict(a: str, b: str) -> bool:
    """A benchmark and a model can share every keyword and still do different jobs.
    "other" means unknown, so it never blocks a match."""
    return a != b and "other" not in (a, b)


def same_language(a: RepoInfo, b: RepoInfo) -> bool:
    return bool(a.language and b.language and a.language.lower() == b.language.lower())


@dataclass
class Verdict:
    full_name: str
    same_task: bool
    same_domain: bool
    matches: dict[str, bool]
    reason: str
    summary: str
    group: str | None
    score: int
    total: int = len(CHECK_FIELDS)
    differences: list[dict[str, str]] = field(default_factory=list)
    facts: dict[str, dict[str, str]] = field(default_factory=dict)  # field -> {"yours", "theirs"}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Verdict":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def _clean_facts(raw: Any, target: RepoInfo, cand: RepoInfo) -> dict[str, dict[str, str]]:
    """Every checklist field is always present; empty strings mean no supporting fact."""
    raw = raw if isinstance(raw, dict) else {}

    def short(value: Any) -> str:
        s = " ".join(value.split()) if isinstance(value, str) else ""
        return "" if s.lower() in {"unknown", "none", "n/a"} else s[:60]

    facts = {}
    for f in LLM_FIELDS:
        pair = raw.get(f) if isinstance(raw.get(f), dict) else {}
        facts[f] = {"yours": short(pair.get("yours")), "theirs": short(pair.get("theirs"))}
    facts["language"] = {"yours": target.language or "", "theirs": cand.language or ""}
    return facts


def judge_prompt(target: RepoInfo, card: TaskCard, cand: RepoInfo) -> str:
    card_json = json.dumps(card.to_dict(), ensure_ascii=False, indent=1)
    return (
        # the card was written by the model from untrusted text, so it is wrapped too
        f"TARGET ({target.full_name}) task card:\n{untrusted(card_json)}\n\n"
        f"CANDIDATE:\n{repo_digest(cand, readme_chars=3000, tree_items=40)}"
    )


def judge_candidate(llm: LLM, target: RepoInfo, card: TaskCard, cand: RepoInfo) -> Verdict:
    data = llm.complete_json(with_rule(JUDGE_SYSTEM), judge_prompt(target, card, cand))
    same_task = to_bool(data.get("same_task"))
    same_domain = to_bool(data.get("same_domain"))
    raw = data.get("matches") if isinstance(data.get("matches"), dict) else {}
    matches = {f: to_bool(raw.get(f)) for f in LLM_FIELDS}
    reason = " ".join(str(data.get("reason") or "").split())
    kind = clean_kind(data.get("candidate_kind"))
    if kinds_conflict(card.kind, kind):
        # Checked in code, because small models say "same task" too easily.
        same_task = False
        matches["problem"] = False
        reason = f"Different kind of project ({kind}, yours is {card.kind}). {reason}".strip()
    matches["domain"] = same_domain  # keep the checklist consistent with the verdict
    matches["language"] = same_language(target, cand)
    return Verdict(
        full_name=cand.full_name,
        same_task=same_task,
        same_domain=same_domain,
        matches=matches,
        reason=reason[:300],
        summary=" ".join(str(data.get("candidate_summary") or "").split())[:300],
        group=group_for(same_task, same_domain),
        score=sum(matches.values()),
        facts=_clean_facts(data.get("facts"), target, cand),
    )
