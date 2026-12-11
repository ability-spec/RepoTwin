"""Command line: python -m repotwin <command> ..."""

from __future__ import annotations

import argparse
import json
import sys

from .card import extract_card
from .config import Settings
from .factory import build_cache, build_github, build_llm
from .github import GitHubError, RateLimited, RepoNotFound
from .llm import LLMError
from .repo_ref import InvalidRepoRef, parse_repo_ref


def cmd_card(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    cache = build_cache(settings)
    gh, llm = build_github(settings, cache), build_llm(settings, cache)
    ref = parse_repo_ref(args.repo)
    repo = gh.get_repo(ref.full_name)
    card = extract_card(llm, repo)
    if args.json:
        print(json.dumps(card.to_dict(), ensure_ascii=False, indent=2))
        return 0
    print(f"{repo.full_name}  ★{repo.stars}  {repo.html_url}\n")
    for f in ("problem", "inputs", "outputs", "users", "approach", "domain"):
        print(f"{f:>9}: {getattr(card, f)}")
    print(f"{'task kw':>9}: {', '.join(card.task_keywords)}")
    print(f"{'domain kw':>9}: {', '.join(card.domain_keywords)}")
    print(f"{'features':>9}: " + "; ".join(card.features))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="repotwin", description="Find repos that solve the same task.")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("card", help="show the task card the LLM builds for a repo")
    c.add_argument("repo", help="owner/repo or a GitHub URL")
    c.add_argument("--json", action="store_true", help="print raw JSON")
    c.set_defaults(func=cmd_card)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InvalidRepoRef as e:
        print(f"error: {e}", file=sys.stderr)
    except RepoNotFound:
        print("error: repository not found (private or misspelled?)", file=sys.stderr)
    except RateLimited as e:
        print(f"error: {e}", file=sys.stderr)
    except GitHubError as e:
        print(f"error: GitHub: {e}", file=sys.stderr)
    except LLMError as e:
        print(f"error: LLM: {e}\nIs your LLM server running? Check LLM_BASE_URL / LLM_MODEL in .env", file=sys.stderr)
    return 1
