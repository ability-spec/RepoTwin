from repotwin import cli
from repotwin.cache import DiskCache
from repotwin.embed import HashingEmbedder
from repotwin.pipeline import Engine

from .fakes import FakeGitHub, FakeLLM


def test_similar_prints_result(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        Engine, "from_settings",
        classmethod(lambda cls, s=None: cls(FakeGitHub(), FakeLLM(), HashingEmbedder(), DiskCache(tmp_path))),
    )
    assert cli.main(["similar", "me/uz-tts-bench", "--mode", "approach"]) == 0
    out = capsys.readouterr().out
    assert "== Same task, other domains ==" in out
    assert "b/swahili-tts-bench" in out and "match" in out


def test_errors_exit_1(capsys):
    assert cli.main(["similar", "nope"]) == 1
    assert "error" in capsys.readouterr().err


def test_limit_must_be_positive(capsys):
    import pytest
    with pytest.raises(SystemExit):
        cli.main(["similar", "me/uz-tts-bench", "--limit", "0"])
