import csv
import json

import pytest

from repotwin.cache import DiskCache
from repotwin.embed import HashingEmbedder
from repotwin.evaluate import evaluate, load_labeled, score_item, write_review_csv
from repotwin.pipeline import Engine

from .fakes import FakeGitHub, FakeLLM


def test_score_item():
    s = score_item("me/r", "analogs", ["a/x", "b/y", "c/z"], ["B/Y", "d/w"], k=2)
    assert s.hits == 1 and s.precision == 0.5 and s.recall == 0.5 and s.hit


def test_load_labeled_validates(tmp_path):
    p = tmp_path / "l.json"
    p.write_text(json.dumps([{"repo": "https://github.com/me/r", "relevant": ["a/x"]}]))
    assert load_labeled(p) == [{"repo": "me/r", "mode": "analogs", "relevant": ["a/x"]}]
    p.write_text(json.dumps([{"repo": "me/r", "mode": "best", "relevant": []}]))
    with pytest.raises(ValueError):
        load_labeled(p)
    p.write_text(json.dumps({"repo": "me/r"}))
    with pytest.raises(ValueError):
        load_labeled(p)


def test_evaluate_end_to_end_and_review_csv(tmp_path):
    engine = Engine(FakeGitHub(), FakeLLM(), HashingEmbedder(), DiskCache(tmp_path))
    items = [
        {"repo": "me/uz-tts-bench", "mode": "analogs", "relevant": ["a/uz-voice-eval"]},
        {"repo": "me/uz-tts-bench", "mode": "approach", "relevant": ["x/not-returned"]},
        {"repo": "nobody/missing", "mode": "analogs", "relevant": []},
    ]
    report = evaluate(engine, items, k=3)
    assert report["errors"] == 1
    assert report["hit@3"] == 0.5
    assert report["recall@3"] == 0.5
    out = tmp_path / "review.csv"
    write_review_csv(report["rows"], out)
    rows = list(csv.reader(out.open()))
    assert rows[0][-1] == "correct"
    assert rows[1][:6] == ["me/uz-tts-bench", "analogs", "1", "a/uz-voice-eval", "7", "yes"]
