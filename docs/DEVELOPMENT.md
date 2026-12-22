# Developer guide

This page contains setup, CLI, configuration, and deployment notes for contributors.

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,web]"   # add ,embed for sentence-transformers
cp .env.example .env
pytest
```

Set `GITHUB_TOKEN` and your LLM settings in `.env`. Never commit secrets.

## LLM configuration

RepoTwin accepts any OpenAI-compatible chat-completions endpoint.

For local development with Ollama:

```bash
ollama pull qwen2.5:7b-instruct
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
```

On an 8 GB GPU, Ollama may otherwise use a 4096-token context and silently truncate long prompts. If generated cards look incorrect, check the context length and rerun with `--no-cache`.

The default local endpoint (`http://localhost:11434/v1`) is development-only. A hosted deployment needs a reachable HTTPS endpoint.

## CLI and local web app

```bash
python -m repotwin card ability-spec/central-asian-voice-benchmark
python -m repotwin similar ability-spec/central-asian-voice-benchmark --mode approach --compare 3
python -m repotwin eval eval/labeled.json --k 5 --review eval/results/review.csv

uvicorn repotwin.web:app --reload
```

Then open:
`http://127.0.0.1:8000/ability-spec/central-asian-voice-benchmark`

## Deploying on Render

The repository includes a `render.yaml` Blueprint for the FastAPI web service. Connect the GitHub repository in Render and create the service from the Blueprint.

Set these environment variables in the Render dashboard:

- `GITHUB_TOKEN`: GitHub token for repository metadata and search.
- `LLM_BASE_URL`: HTTPS base URL of an OpenAI-compatible hosted model endpoint.
- `LLM_API_KEY`: provider API key.
- `LLM_MODEL`: model ID supported by the provider.

Do not commit secrets. The `/healthz` endpoint is the deployment health check.

After the first successful deploy, add `gitrepotwin.com` in Render's Custom Domains settings and create the exact DNS records Render displays. DNS targets are service-specific; do not guess them.

The default cache directory is ephemeral on hosts without a persistent disk. This affects cache retention, not correctness. For persistent caching, attach a disk and set `CACHE_DIR` to its mount path.

## Reverse proxy

Behind a reverse proxy, configure Uvicorn to read the forwarded client IP:

```bash
uvicorn repotwin.web:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"
```

Only use `--forwarded-allow-ips="*"` when the app is reachable exclusively through your trusted proxy.

## Cost and limits

- Per new repository and tab: 1 task card, up to 12 judge calls, and up to 3 comparison calls.
- Local Ollama inference has no API cost. For paid APIs, use a small model and keep caching enabled.
- GitHub search has its own rate limit; configure `GITHUB_TOKEN` for real use.
- The web app rate-limits each IP (`RATE_LIMIT_PER_HOUR`, default 30) and computes each repository/tab only once at a time.

## Project layout

```
repotwin/
  repo_ref.py   parse owner/repo from any URL
  github.py     GitHub API client (+ cache)
  llm.py        OpenAI-compatible JSON client (+ cache)
  card.py       task card: task vs domain
  queries.py    mode-specific search + candidate collection
  embed.py      prefilter (hashing or sentence-transformers)
  judge.py      same_task / same_domain / checklist
  compare.py    verified README differences
  pipeline.py   Engine.similar(): the whole flow
  evaluate.py   precision/recall on labeled repos
  web.py        FastAPI app with the URL swap
  cli.py        command line
```
