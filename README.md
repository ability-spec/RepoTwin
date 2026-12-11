# repotwin

Swap `github.com` for our domain and see repos that **solve the same task** as yours,
not just repos that share its topic.

Status: MVP in progress.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # then fill in GITHUB_TOKEN and the LLM settings
pytest
```
