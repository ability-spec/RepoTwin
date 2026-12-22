# RepoTwin

**Find repositories that solve the same problem, not just repositories that share the same topic.**

RepoTwin helps you discover meaningful GitHub analogs by separating three kinds of similarity:

| View | What it finds |
|---|---|
| **Analogs** | Repositories with the same task and domain |
| **Same task, other domains** | Different domains using a similar approach |
| **Same domain, other tasks** | Other problems being solved in the same field |

Paste a GitHub repository URL, or replace `github.com` with `gitrepotwin.com`:

```
github.com/owner/repo  →  gitrepotwin.com/owner/repo
```

RepoTwin reads repository descriptions, READMEs, and file trees to understand what a project actually does. That helps surface useful comparisons even when repositories have few stars or belong to different communities.

## Honest output, by design

- **No fake percentages.** A 7-point checklist (problem, inputs, outputs, users, approach, domain, programming language) gives a transparent result such as "5/7 match", with the matched points visible.
- **Evidence before claims.** A statement like "they have X, not found in yours" appears only when supported by a verified, verbatim README quote. We say "not found in README" because a README isn't the code.
- **Empty is allowed.** If nothing passes the checks, RepoTwin says so instead of padding the results.

## How it works

```
repository
   ↓
task card (task and domain kept separate)
   ↓
mode-specific GitHub search
   ↓
candidate collection and two-stage ranking
   ↓
LLM judgment and checklist
   ↓
three similarity views
   ↓
verified README comparison for top results
```

## Known weak spots

1. **Recall:** GitHub search is largely keyword-based. A similar project described in very different words can be missed. A dedicated embedding index is a future improvement.
2. **Task-card quality:** If the initial task/domain split is wrong, downstream results can be wrong too.
3. **Evaluation:** More labeled repositories are needed to measure quality reliably before making major prompt or ranking changes.

## Built for inspection

The project is intentionally structured into separate modules for repository parsing, GitHub access, LLM interaction, task cards, candidate search, judging, comparison, evaluation, and the web app.

**Want to run RepoTwin locally, use the CLI, configure an LLM, or deploy your own instance?**  
See the [Developer guide](docs/DEVELOPMENT.md).
