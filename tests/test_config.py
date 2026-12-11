from pathlib import Path

from repotwin.config import Settings


def test_defaults_without_env(monkeypatch, tmp_path):
    for k in ["LLM_WORKERS", "GITHUB_TOKEN", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "EMBED_MODEL", "CACHE_DIR", "LLM_TIMEOUT"]:
        monkeypatch.delenv(k, raising=False)
    s = Settings.from_env(dotenv=tmp_path / "missing.env")
    assert s.github_token is None
    assert s.llm_base_url == "http://localhost:11434/v1"
    assert s.embed_model is None
    assert s.cache_dir == Path(".cache/repotwin")
    assert s.llm_workers == 2


def test_dotenv_does_not_override_real_env(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text('LLM_MODEL="from-file"\nGITHUB_TOKEN=abc\n# comment\nLLM_BASE_URL=http://x/v1/\n')
    monkeypatch.setenv("LLM_MODEL", "from-env")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    s = Settings.from_env(dotenv=env)
    assert s.llm_model == "from-env"
    assert s.github_token == "abc"
    assert s.llm_base_url == "http://x/v1"  # trailing slash stripped
