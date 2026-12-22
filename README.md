# repotwin

Swap `github.com` for our domain and see repos that **solve the same task** as yours,
not just repos that share its topic or its audience.

```
github.com/owner/repo  →  gitrepotwin.com/owner/repo
```

Three tabs, because "similar" means three different things:

| Tab | Same task | Same domain | Example for an Uzbek TTS benchmark |
|---|---|---|---|
| **Analogs** | ✓ | ✓ | another Uzbek speech-synthesis evaluation |
| **Same task, other domains** | ✓ | | a TTS benchmark for Swahili (borrow the method) |
| **Same domain, other tasks** | | ✓ | Uzbek text datasets |

Most existing tools rank by shared stars or by co-mentions, which finds the same *audience*.
repotwin reads the README and file tree and asks *what problem does this solve*, so it also
works for small repos with no stars.

## Honest output, by design

- **No fake percentages.** A 7-point checklist (problem, inputs, outputs, users, approach,
  domain, programming language) gives "5/7 match", and you can see which points matched.
- **"They have X, not found in yours"** only appears with a verbatim README quote that we
  verify; invented features are dropped. We say "not found in README", because a README
  isn't the code.
- **Empty is allowed.** If nothing passes the check, we say so instead of padding the list.

## How it works

```
repo ─► task card (LLM: task vs domain, kept separate)
     ─► mode-specific GitHub search queries
     ─► ~100 candidates ─► stage 1: metadata ranking, keep 30 (+ GitHub's top 5 per query)
     ─► stage 2: re-rank on metadata + README ─► top 12
     ─► LLM judge per candidate: same_task? same_domain? checklist
     ─► group into tabs ─► top 3 get a verified README comparison
```

Everything (GitHub responses, LLM answers, results) is cached on disk, so a repeat costs nothing.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,web]"          # add ,embed for sentence-transformers
cp .env.example .env                  # set GITHUB_TOKEN and LLM settings
pytest
```

LLM: any OpenAI-compatible endpoint. Free local option on your GPU:

```bash
ollama pull qwen2.5:7b-instruct      # default in .env.example
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
```

Without `OLLAMA_CONTEXT_LENGTH`, Ollama on an 8 GB GPU uses a 4096-token context and
silently cuts long prompts (the OpenAI-compatible endpoint can't raise it per request).
If cards suddenly look like nonsense, check this first, then rerun with `--no-cache`.

## Use

```bash
python -m repotwin card ability-spec/central-asian-voice-benchmark
python -m repotwin similar ability-spec/central-asian-voice-benchmark --mode approach --compare 3
python -m repotwin eval eval/labeled.json --k 5 --review eval/results/review.csv

uvicorn repotwin.web:app --reload
# open http://127.0.0.1:8000/ability-spec/central-asian-voice-benchmark
```

## Deploying on Render

This repository includes a `render.yaml` Blueprint for the FastAPI web service.
Connect the GitHub repository in Render and create the service from the Blueprint.
Set these environment variables in the Render dashboard (do not commit secrets):

- `GITHUB_TOKEN`: a GitHub token for public repository metadata/search.
- `LLM_BASE_URL`: the HTTPS base URL of an OpenAI-compatible hosted model endpoint.
- `LLM_API_KEY`: the provider API key.
- `LLM_MODEL`: a model ID supported by that provider.

The local Ollama default (`http://localhost:11434/v1`) is for development only and will
not work on a hosted Render instance unless you separately expose and secure Ollama.
The `/healthz` endpoint is configured as the deployment health check.

After the first successful deploy, add `gitrepotwin.com` in Render's Custom Domains
settings and create the exact DNS records Render displays at your domain registrar.
Do not guess the target: Render's required DNS values are service-specific.

The default cache directory is ephemeral on hosts without a persistent disk. This affects
cache retention, not correctness. Configure a persistent disk and set `CACHE_DIR` to its
mount path if persistent caching is desired.

## Deploying behind a reverse proxy

Behind a reverse proxy (Render, Fly, Nginx, Cloudflare) every request comes from the proxy's IP,
so the per-IP limit would hit everyone at once. Let uvicorn read the real client IP:

```bash
uvicorn repotwin.web:app --host 0.0.0.0 --proxy-headers --forwarded-allow-ips="*"
```

Only use `"*"` when the app is reachable *only* through your proxy.

## Cost and limits

- Per new repo and tab: 1 card + up to 12 judge calls + up to 3 comparison calls.
  With local Ollama that's free; with a paid API, use a small model and keep the cache on.
- GitHub search has its own per-minute limit; `GITHUB_TOKEN` is required for real use.
- The web app limits each IP (`RATE_LIMIT_PER_HOUR`, default 30) and computes each
  repo+tab only once at a time.

## Known weak spots (where to improve next)

1. **Recall:** GitHub search matches words. A twin described in other words won't be found.
   Next step: our own embedding index over many repos.
2. **The card is everything.** If the task/domain split is wrong, every tab is wrong.
   Tune `CARD_SYSTEM` in `repotwin/card.py` first.
3. **Quality numbers:** build `eval/labeled.json` (20-50 repos) before changing prompts,
   and bump `PIPELINE_VERSION` in `pipeline.py` when you do.

## Layout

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
