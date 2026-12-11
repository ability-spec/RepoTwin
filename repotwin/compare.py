"""'They have X, not found in yours' - with proof.

The LLM must copy a verbatim quote for every claim. We then check the quote
really is in that README (and not in the other one). Claims that fail the
check are dropped, so hallucinated features never reach the user.
Wording is deliberately "not found in README", never "doesn't have":
a README is not the code.
"""

from __future__ import annotations

import re

from .github import RepoInfo
from .llm import LLM
from .safety import untrusted, with_rule

COMPARE_SYSTEM = """You compare two GitHub READMEs: README A (the user's project) and README B (a similar project).
List concrete capabilities or features that are mentioned in ONE README and NOT mentioned in the other.
For every item copy an EXACT quote of 4 to 25 words, verbatim, from the README that mentions it.
Do not paraphrase the quote. Do not invent features. Ignore badges, install steps, licenses and thanks.
Return ONLY JSON: {"differences": [{"feature": "short name", "present_in": "A" or "B", "quote": "exact words"}]}
At most 6 items. If there are none, return {"differences": []}."""

LABELS = {
    "candidate": "They have, not found in yours",
    "target": "You have, not found in theirs",
}

_MD = re.compile(r"[`*_>#|\[\]()~]")
_TOKEN = re.compile(r"[a-z0-9+#]{3,}")
_GENERIC = {"support", "supports", "the", "and", "for", "with", "feature", "features", "built", "based"}


def _norm(text: str) -> str:
    return " ".join(_MD.sub(" ", text).lower().split())


def _mentioned(feature: str, other_words: set[str]) -> bool:
    """True if every meaningful word of the feature name appears in the other README.
    Catches 'present in both, worded differently', which the quote check alone misses."""
    tokens = [t for t in _TOKEN.findall(feature.lower()) if t not in _GENERIC]
    return bool(tokens) and all(t in other_words for t in tokens)


def compare_readmes(llm: LLM, target: RepoInfo, cand: RepoInfo, chars: int = 4000, max_items: int = 6) -> list[dict[str, str]]:
    if not target.readme.strip() or not cand.readme.strip():
        return []
    user = (
        f"README A ({target.full_name}):\n{untrusted(target.readme[:chars])}\n\n"
        f"README B ({cand.full_name}):\n{untrusted(cand.readme[:chars])}"
    )
    data = llm.complete_json(with_rule(COMPARE_SYSTEM), user)
    items = data.get("differences")
    if not isinstance(items, list):
        return []

    norm_a, norm_b = _norm(target.readme[:chars]), _norm(cand.readme[:chars])
    words = {"A": set(_TOKEN.findall(norm_a)), "B": set(_TOKEN.findall(norm_b))}
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        side = str(item.get("present_in", "")).strip().upper()
        quote = " ".join(str(item.get("quote", "")).split()).strip("\"' ")
        feature = " ".join(str(item.get("feature", "")).split())[:80]
        q = _norm(quote)
        if side not in {"A", "B"} or not feature or len(q.split()) < 3:
            continue
        has, other = (norm_a, norm_b) if side == "A" else (norm_b, norm_a)
        if q not in has or q in other or q in seen:
            continue  # not verbatim, or same words in both: drop
        if _mentioned(feature, words["B" if side == "A" else "A"]):
            continue  # the other README mentions it too
        seen.add(q)
        key = "target" if side == "A" else "candidate"
        out.append({"side": key, "label": LABELS[key], "feature": feature, "quote": quote[:300]})
        if len(out) >= max_items:
            break
    return out
