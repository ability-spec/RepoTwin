# RepoTwin

**Meet your repo's twin.** Find GitHub repositories that solve the same job, even when they work in a different field.

RepoTwin looks beyond names, stars, and shared keywords. It reads a repository's README and project structure, builds a short description of the job it does, then compares it with other projects it finds on GitHub.

## Three ways to find a match

| View | What it finds |
|---|---|
| **Twins** | The same task in the same field. |
| **Same job, other field** | The same task applied to a different field or audience. |
| **Same field, other job** | Different tasks being tackled in the same field. |

Paste a GitHub URL into RepoTwin, or use the URL swap after the custom domain is configured:

```text
github.com/owner/repo  →  gitrepotwin.com/owner/repo
```

Deep GitHub links such as `/tree/main`, `/issues`, and `/pulls` are redirected to the repository's RepoTwin page.

## Results you can inspect

Each candidate gets a checklist score out of seven. The score is not a probability or an opaque similarity percentage. It counts how many of these dimensions match:

- **Job:** the problem the software solves.
- **Inputs:** the data or actions it takes in.
- **Outputs:** what it produces.
- **Users:** who it is built for.
- **Approach:** how it works.
- **Field:** its subject area or domain.
- **Language:** its primary programming language.

Select a candidate to see which points match and which differ. The folder characters make the score visible at a glance: taller folders have more in common.

When README comparison is available, RepoTwin also shows concrete differences with short, verbatim quotes. Each quote is checked against the source README before it is displayed. The wording is deliberately limited to what the README says; it does not claim that a project lacks a feature just because the README does not mention it.

No plausible match is better than a misleading one. When nothing passes the checks, RepoTwin says so instead of filling the page with weak results.

## How it works

```text
GitHub repository
       ↓
Read repository metadata, README, and file tree
       ↓
Build a task card (job kept separate from field)
       ↓
Create search queries for the selected view
       ↓
Collect GitHub candidates and rank the shortlist
       ↓
LLM evaluates candidates against the seven-point checklist
       ↓
Show matches and verify optional README differences
```

The search pipeline combines GitHub search, a first-stage candidate ranker, and an LLM judge. Sentence-transformers embeddings can be enabled for semantic ranking; without that optional dependency, RepoTwin uses its built-in hashing embedder. Any OpenAI-compatible chat-completions endpoint can power the task-card and judging steps.

## Run locally

Requires Python 3.10 or newer.

```bash
git clone https://github.com/ability-spec/RepoTwin.git
cd RepoTwin

python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -e ".[dev,web]"          # add ,embed for sentence-transformers
cp .env.example .env                # Windows: copy .env.example .env
```

Edit `.env` and set a GitHub token and an OpenAI-compatible LLM endpoint. The example configuration uses local Ollama by default. For longer repository READMEs, give Ollama a sufficiently large context window before starting it.

Start the web app:

```bash
uvicorn repotwin.web:app --reload
```

Open `http://127.0.0.1:8000` and paste a public GitHub repository URL. A repository results page is also available directly at `http://127.0.0.1:8000/owner/repo`.

Run the test suite:

```bash
pytest
```

## CLI

RepoTwin also exposes its pipeline through the command line:

```bash
# Inspect the task card extracted from a repository
python -m repotwin card owner/repo

# Find repositories solving the same task in other fields
python -m repotwin similar owner/repo --mode approach --compare 3

# Evaluate against a labeled repository set and prepare a review file
python -m repotwin eval eval/labeled.json --k 5 --review eval/results/review.csv
```

The three supported modes are `analogs`, `approach`, and `neighbors`.

## Configuration

Copy `.env.example` to `.env`. The main settings are:

| Variable | Purpose |
|---|---|
| `GITHUB_TOKEN` | Raises the GitHub API rate limit. Use a token with access to public repository data; never commit it. |
| `LLM_BASE_URL` | Base URL for an OpenAI-compatible chat API. |
| `LLM_API_KEY` | API key for the selected provider. For local Ollama, the example uses `ollama`. |
| `LLM_MODEL` | Chat model identifier understood by the provider. |
| `LLM_WORKERS` | Number of parallel LLM judge calls. Keep this low for local models. |
| `EMBED_MODEL` | Optional sentence-transformers model for semantic candidate ranking. |
| `CACHE_DIR` | Location for cached GitHub and LLM responses. |

If sentence-transformers is not installed, RepoTwin falls back to the hashing embedder. GitHub search and the configured LLM still have their own rate limits and availability constraints.

## Deploy on Render

The repository includes a `render.yaml` Blueprint for the FastAPI service.

1. Connect this repository to Render and create the service from the Blueprint.
2. Set `GITHUB_TOKEN`, `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` in the Render dashboard.
3. Wait for the `/healthz` health check to pass.
4. Add a custom domain in Render only after the service is deployed, then configure the DNS records Render provides.

Do not put API keys or other secrets in the repository. The default cache is local to the running service; on hosts with ephemeral storage, cached entries may disappear after a restart.

## Limitations

- **Search recall:** GitHub search is keyword-based. A relevant repository described in very different language may not be discovered.
- **README evidence:** RepoTwin uses repository text and metadata; it does not inspect or execute every candidate's code. A feature not mentioned in a README may still exist.
- **LLM judgment:** Task cards and candidate scores depend on the configured model. Review surprising results rather than treating them as ground truth.
- **Evaluation coverage:** More labeled repositories are needed to measure ranking quality across different fields and project types.

## Project structure

```text
repotwin/
  repo_ref.py   Parse GitHub repository references
  github.py     GitHub API client and response cache
  llm.py        OpenAI-compatible JSON client
  card.py       Task card: job separated from field
  queries.py    Search queries for the three views
  embed.py      Candidate prefilter and ranking
  judge.py      Candidate judgment and seven-point checklist
  compare.py    README differences with verified quotes
  pipeline.py   End-to-end search pipeline
  evaluate.py   Precision/recall evaluation tools
  web.py        FastAPI routes and page bootstrapping
  page.py       Browser UI
  cli.py        Command-line interface

tests/          Unit and regression tests
docs/           Development and deployment notes
eval/           Example evaluation data
```

See [the developer guide](docs/DEVELOPMENT.md) for local setup, model configuration, CLI usage, and deployment details.

## License

MIT. See [LICENSE](LICENSE).
