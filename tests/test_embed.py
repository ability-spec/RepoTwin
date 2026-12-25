from repotwin.embed import (
    HashingEmbedder, clean_readme, cosine, make_embedder, prefer_kind, prefilter, shortlist, stage_one, tokenize,
)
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


def test_clean_readme_strips_noise():
    raw = (
        "# Title\n![badge](https://img.shields.io/x.svg) [docs](https://x.io) <img src=a>\n"
        "```bash\npip install x\n```\nBenchmarks TTS. See https://example.com"
    )
    assert clean_readme(raw) == "# Title docs Benchmarks TTS. See"
    assert len(clean_readme("word " * 1000, limit=50)) <= 50


def test_readme_rescues_repo_with_bland_description():
    bland = hit("x/tools", "misc utilities")  # the real twin, but its description says nothing
    loud = hit("y/speech", "speech")
    query = "tts benchmark speech synthesis evaluation uzbek"
    assert prefilter(HashingEmbedder(), query, [bland, loud], top_k=1)[0][0].full_name == "y/speech"
    readmes = {"x/tools": "# Tools\nA TTS benchmark: speech synthesis evaluation for Uzbek.", "y/speech": "A todo app."}
    top = shortlist(HashingEmbedder(), query, [bland, loud], readmes, top_k=1)
    assert top[0][0].full_name == "x/tools"


def test_stage_one_keeps_githubs_top_results():
    hits = [hit(f"n/r{i}", "unrelated words") for i in range(10)]
    hits[7].query_rank = 1  # GitHub's #1 for some query, maybe matched on README
    for i, h in enumerate(hits):
        if i != 7:
            h.query_rank = 20
    pool = stage_one(HashingEmbedder(), "tts benchmark", hits, keep=3, protect_top=5)
    assert "n/r7" in {h.full_name for h in pool} and len(pool) == 4


def test_prefer_kind_reserves_slots_but_not_all():
    models = [(hit(f"m/asr{i}", "speech recognition model"), 0.9) for i in range(6)]
    benches = [(hit(f"b/asr_benchmark{i}", "speech recognition APIs"), 0.1) for i in range(6)]
    picked = [h.full_name for h, _ in prefer_kind(models + benches, "benchmark", top_k=6)]
    assert sum(n.startswith("b/") for n in picked) == 4 and sum(n.startswith("m/") for n in picked) == 2
    assert prefer_kind(models + benches, "tool", top_k=6) == models
