from repotwin.embed import HashingEmbedder, cosine, make_embedder, prefilter, tokenize
from repotwin.github import SearchHit


def hit(name, desc, topics=()):
    return SearchHit(full_name=name, html_url="", description=desc, topics=list(topics))


def test_tokenize_keeps_cpp_and_bigrams():
    toks = tokenize("The C++ TTS benchmark")
    assert "c++" in toks and "tts" in toks and "tts_benchmark" in toks and "the" not in toks


def test_hashing_is_deterministic_and_normalized():
    e = HashingEmbedder(dim=64)
    a1, a2 = e.embed(["speech benchmark", "speech benchmark"])
    assert a1 == a2
    assert abs(sum(x * x for x in a1) - 1) < 1e-9
    assert e.embed([""])[0] == [0.0] * 64
    assert cosine(e.embed([""])[0], a1) == 0.0


def test_prefilter_ranks_relevant_first():
    hits = [
        hit("x/todo-app", "a todo list app for teams"),
        hit("y/tts-eval", "benchmark for text to speech models", ["tts", "benchmark"]),
        hit("z/speech-bench", "speech synthesis benchmark and metrics"),
    ]
    top = prefilter(HashingEmbedder(), "tts benchmark speech synthesis evaluation", hits, top_k=2)
    assert {h.full_name for h, _ in top} == {"y/tts-eval", "z/speech-bench"}
    assert top[0][1] >= top[1][1]
    assert prefilter(HashingEmbedder(), "x", [], 5) == []


def test_make_embedder_falls_back(capsys):
    assert isinstance(make_embedder(None), HashingEmbedder)
    assert isinstance(make_embedder("definitely/not-a-real-model-xyz"), HashingEmbedder)
