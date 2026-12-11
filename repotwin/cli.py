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
from .queries import MODE_LABELS, MODES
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


def _positive(text: str) -> int:
    n = int(text)
    if n < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return n


def _print_result(result) -> None:
    t = result.target
    print(f"{t['full_name']}  ★{t['stars']}  {t['html_url']}")
    print(f"task:   {result.card['problem']}")
    print(f"domain: {result.card['domain']}\n")
    if result.notice:
        print(f"note: {result.notice}\n")
    print(f"== {MODE_LABELS[result.shown_mode]} ==")
    if not result.matches:
        print("nothing found (that's an honest answer, not a bug)")
    for i, m in enumerate(result.matches, 1):
        checks = " ".join(f"{k}{'✓' if ok else '·'}" for k, ok in m.matches.items())
        print(f"{i:>2}. {m.full_name}  ★{m.stars}  {m.score}/{m.total} match  {m.html_url}")
        print(f"    {m.summary or m.description}")
        print(f"    why: {m.reason}")
        print(f"    {checks}")
        for d in m.differences:
            print(f"    - {d['label']}: {d['feature']}  (\"{d['quote']}\")")
    g = result.groups
    print(
        f"\nsearched {result.candidates_found} repos, judged {result.judged}: "
        f"{g['analogs']} analogs, {g['approach']} same task elsewhere, {g['neighbors']} neighbors"
        + (f", {result.errors} errors" if result.errors else "")
    )
    print("queries: " + " | ".join(result.queries))


def cmd_similar(args: argparse.Namespace) -> int:
    from .pipeline import Engine  # heavier import, only when needed

    engine = Engine.from_settings()
    result = engine.similar(
        args.repo, mode=args.mode, limit=args.limit, compare_top=args.compare, use_cache=not args.no_cache
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_result(result)
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    from .evaluate import evaluate, load_labeled, write_review_csv
    from .pipeline import Engine

    try:
        items = load_labeled(args.labeled)
    except ValueError as e:  # bad JSON or bad item; real bugs elsewhere still show a traceback
        print(f"error: {args.labeled}: {e}", file=sys.stderr)
        return 1
    report = evaluate(Engine.from_settings(), items, k=args.k)
    for r in report["rows"]:
        status = f"ERROR {r.error}" if r.error else f"{r.hits}/{len(r.relevant)} labeled found"
        if r.fallback:
            status += f"  (fell back to {r.shown_mode})"
        print(f"{r.repo:<45} {r.mode:<10} {status}")
    k = report["k"]
    print(f"\nitems {report['items']}, errors {report['errors']}, fallbacks {report['fallbacks']}")
    print(f"{'':14}{'as shown':>10}{'no fallback':>13}")
    for name in ("precision", "recall", "hit"):
        a, b = report[f"{name}@{k}"], report[f"{name}@{k}_no_fallback"]
        print(f"{name + '@' + str(k):14}{a if a is not None else '-':>10}{b if b is not None else '-':>13}")
    print("precision is a lower bound: labels are incomplete. Use --review for the real number.")
    if args.review:
        write_review_csv(report["rows"], args.review)
        print(f"review sheet: {args.review} (fill the 'correct' column by hand)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="repotwin", description="Find repos that solve the same task.")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("card", help="show the task card the LLM builds for a repo")
    c.add_argument("repo", help="owner/repo or a GitHub URL")
    c.add_argument("--json", action="store_true", help="print raw JSON")
    c.set_defaults(func=cmd_card)

    s = sub.add_parser("similar", help="find similar repos")
    s.add_argument("repo", help="owner/repo or a GitHub URL")
    s.add_argument("--mode", choices=MODES, default="analogs")
    s.add_argument("--limit", type=_positive, default=8)
    s.add_argument("--compare", type=int, default=0, metavar="N",
                   help="list README differences for the top N matches (1 LLM call each)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--no-cache", action="store_true", help="recompute even if a cached result exists")
    s.set_defaults(func=cmd_similar)

    e = sub.add_parser("eval", help="measure quality on a labeled set")
    e.add_argument("labeled", help="path to labeled.json (see eval/labeled.example.json)")
    e.add_argument("--k", type=_positive, default=5)
    e.add_argument("--review", metavar="CSV", help="also write a CSV to check results by hand")
    e.set_defaults(func=cmd_eval)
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
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
    except LLMError as e:
        print(f"error: LLM: {e}\nIs your LLM server running? Check LLM_BASE_URL / LLM_MODEL in .env", file=sys.stderr)
    return 1
