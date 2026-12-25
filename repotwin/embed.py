"""Cheap prefilter: rank ~100 search hits by text similarity so that only
the best ~12 go to the (slow, paid) LLM judge.

Two embedders:
- HashingEmbedder: zero dependencies, bag of words + bigrams hashed into a vector.
  Crude but deterministic; good enough to throw out obvious junk.
- SentenceTransformerEmbedder: real semantic embeddings (pip install -e ".[embed]",
  EMBED_MODEL=BAAI/bge-small-en-v1.5). Runs fine on CPU, faster on your GPU.

Ranking is two-stage (see shortlist()): metadata first, then metadata + README,
because small repos often have a useless description but a clear README.

Note: these scores are only for ordering. They are NOT "% similar" and never shown as such.
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
from typing import Protocol

from .github import SearchHit

_WORD = re.compile(r"[a-z0-9]+(?:[+#][a-z0-9+#]*)?")
_STOP = {
    "a", "an", "the", "and", "or", "for", "of", "to", "in", "on", "with", "by", "is", "it",
    "this", "that", "your", "you", "from", "as", "at", "be", "are", "unknown", "using", "based",
}


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


def tokenize(text: str) -> list[str]:
    words = [w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]


class HashingEmbedder:
    def __init__(self, dim: int = 1024):
        self.dim = dim

    def _bucket(self, token: str) -> tuple[int, float]:
        h = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "big")
        return h % self.dim, (1.0 if (h >> 63) & 1 else -1.0)

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for tok in tokenize(text):
                i, sign = self._bucket(tok)
                vec[i] += sign
            out.append(_normalize(vec))
        return out


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # optional dependency

        self.model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


def make_embedder(model_name: str | None) -> Embedder:
    if not model_name:
        return HashingEmbedder()
    try:
        return SentenceTransformerEmbedder(model_name)
    except Exception as e:  # missing package, bad model name, no network...
        print(f"warning: EMBED_MODEL={model_name!r} unavailable ({e}); using HashingEmbedder", file=sys.stderr)
        return HashingEmbedder()


def _normalize(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in vec))
    return [x / n for x in vec] if n else vec


def cosine(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if not na or not nb:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def hit_text(h: SearchHit) -> str:
    name = h.full_name.split("/", 1)[-1].replace("-", " ").replace("_", " ")
    return f"{name}. {h.description}. {' '.join(t.replace('-', ' ') for t in h.topics)}"


_CODE = re.compile(r"```.*?```", re.DOTALL)
_IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+")


def clean_readme(text: str, limit: int = 2000) -> str:
    """README prose for ranking: no code blocks, badges, link targets, HTML or URLs."""
    s = _CODE.sub(" ", text)
    s = _IMG.sub(" ", s)
    s = _LINK.sub(r"\1", s)
    s = _HTML.sub(" ", s)
    s = _URL.sub(" ", s)
    return " ".join(s.split())[:limit]


def prefilter(
    embedder: Embedder,
    query_text: str,
    hits: list[SearchHit],
    top_k: int,
    extra: dict[str, str] | None = None,
) -> list[tuple[SearchHit, float]]:
    """Return the top_k hits by similarity to query_text, best first. Stable for ties.
    extra: full_name -> additional text (README) appended to that hit's text."""
    if not hits:
        return []
    extra = extra or {}
    texts = [(hit_text(h) + " " + extra.get(h.full_name, "")).strip() for h in hits]
    vecs = embedder.embed([query_text] + texts)
    q, rest = vecs[0], vecs[1:]
    scored = [(h, cosine(q, v), i) for i, (h, v) in enumerate(zip(hits, rest))]
    scored.sort(key=lambda t: (-t[1], t[2]))
    return [(h, s) for h, s, _ in scored[:top_k]]


def stage_one(
    embedder: Embedder, query_text: str, hits: list[SearchHit], keep: int = 30, protect_top: int = 5
) -> list[SearchHit]:
    """Wide first cut on metadata only. GitHub's own top results per query are always kept:
    GitHub may have matched them on README text that our metadata view can't see."""
    best = [h for h, _ in prefilter(embedder, query_text, hits, top_k=keep)]
    names = {h.full_name for h in best}
    protected = [h for h in hits if 0 < h.query_rank <= protect_top and h.full_name not in names]
    return best + protected


_KIND_HINT = {
    "benchmark": re.compile(r"benchmark|leaderboard|evaluat|\b(bench|eval)\b", re.IGNORECASE),
    "dataset": re.compile(r"dataset|corpus|corpora", re.IGNORECASE),
    "list": re.compile(r"awesome|curated", re.IGNORECASE),
    "tutorial": re.compile(r"tutorial|course|learn", re.IGNORECASE),
}


def prefer_kind(
    ranked: list[tuple[SearchHit, float]], kind: str, top_k: int
) -> list[tuple[SearchHit, float]]:
    """Give up to 2/3 of the judge's slots to repos that look like the same kind of project.
    The rest stays open, because a description doesn't always say what a repo is."""
    hint = _KIND_HINT.get(kind)
    if hint is None:
        return ranked[:top_k]
    same = [t for t in ranked if hint.search(hit_text(t[0]))][: top_k * 2 // 3]
    names = {h.full_name for h, _ in same}
    return (same + [t for t in ranked if t[0].full_name not in names])[:top_k]


def shortlist(
    embedder: Embedder,
    query_text: str,
    hits: list[SearchHit],
    readmes: dict[str, str],
    top_k: int,
    kind: str = "other",
) -> list[tuple[SearchHit, float]]:
    """Second cut: rank the stage-one pool on metadata + cleaned README."""
    extra = {name: clean_readme(text) for name, text in readmes.items() if text}
    ranked = prefilter(embedder, query_text, hits, top_k=len(hits), extra=extra)
    return prefer_kind(ranked, kind, top_k)
