# RepoTwin

<p align="center">
  <img src="assets/repotwin-demo.gif" alt="RepoTwin product demo" width="100%">
</p>

## Demo

https://github.com/user-attachments/assets/72f67fc2-175e-46b9-b618-924776fd59c7

<p align="center"><strong>Find GitHub projects that do the same job as yours, even in another field.</strong></p>

## What it does

RepoTwin reads a repository's README and project structure, builds a short task description, then searches GitHub for useful comparisons. It looks beyond names, stars, and shared keywords.

You can explore three kinds of matches:

| View | Finds |
|---|---|
| **Twins** | The same job in the same field |
| **Same job, other field** | The same job in a different field or for a different audience |
| **Same field, other job** | Different jobs being solved in the same field |

Paste a public GitHub repository URL into the web app. Once the custom domain is configured, you can also swap `github.com` for `gitrepotwin.com`:

```text
github.com/owner/repo  →  gitrepotwin.com/owner/repo
```

## Understand the results

Each candidate is scored against seven checks: **job, inputs, outputs, users, approach, field, and language**. The score is a count of matching checks, not a probability or a vague similarity percentage.

Select a result to see what matches and what differs. When README comparison is available, RepoTwin can show short, verified quotes as evidence. It does not treat an undocumented feature as proof that the feature is missing.

If no result looks convincing, RepoTwin can return no matches instead of padding the list.

## Run locally

Requires Python 3.10 or newer.

```bash
git clone https://github.com/ability-spec/RepoTwin.git
cd RepoTwin

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate

pip install -e ".[dev,web]"
cp .env.example .env
```

Set a GitHub token and an OpenAI-compatible LLM endpoint in `.env`. The example configuration uses local Ollama by default.

Start the app:

```bash
uvicorn repotwin.web:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Run the tests with:

```bash
pytest
```

For CLI commands, model configuration, evaluation, and deployment, see the [developer guide](docs/DEVELOPMENT.md).

## Limitations

- GitHub search can miss relevant projects described in very different language.
- RepoTwin compares repository metadata and text; it does not execute or inspect every candidate's code.
- Task cards and scores depend partly on the configured LLM, so review surprising results.

## License

MIT. See [LICENSE](LICENSE).
