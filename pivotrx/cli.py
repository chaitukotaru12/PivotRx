"""Command line: pivotrx "carbetocin ACP-101" """

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .costs import LEVELS
from .reports import save_report


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pivotrx",
        description="Research why a drug failed in clinical trials and what might have "
                    "made it succeed, using ClinicalTrials.gov, PubMed, Europe PMC "
                    "and (optionally) ScienceDirect.")
    parser.add_argument("drug", help='Drug name and/or code, e.g. "carbetocin ACP-101"')
    parser.add_argument("--context", default="",
                        help='Extra hints, e.g. "Phase 3 COMPASS PWS, Sept 2025"')
    parser.add_argument("--out", default="reports", help="Folder for the report (default: reports)")
    parser.add_argument("--level", default=None, choices=list(LEVELS),
                        help="standard: Claude Sonnet 5.5, economical (default). "
                             "thorough: Claude Opus 5.5, deeper and about 2-3x the cost.")
    parser.add_argument("--model", default=None,
                        help="Use this Claude model instead of the level's")
    parser.add_argument("--effort", default=None, choices=["low", "medium", "high", "xhigh", "max"],
                        help="How hard the model thinks (default: the level's)")
    parser.add_argument("--no-web", action="store_true",
                        help="Turn off web search (press releases, regulatory news)")
    parser.add_argument("--max-steps", type=int, default=25,
                        help="Cap on search rounds (default: 25)")
    parser.add_argument("--max-cost", type=float, default=None,
                        help="Spending cap in US dollars, estimated at list prices. Near it the "
                             "agent writes its report; at it the run stops with a partial "
                             "report. 0 means no cap (default: $1.50 standard, $4.00 thorough)")
    parser.add_argument("--quiet", action="store_true", help="Don't print progress")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    _load_env()
    from .agent import investigate  # import after .env is loaded

    model = args.model or (None if args.level else os.getenv("CLAUDE_MODEL")) or None
    try:
        result = investigate(args.drug, context=args.context, level=args.level, model=model,
                             effort=args.effort, use_web_search=not args.no_web,
                             max_iterations=args.max_steps, max_cost=args.max_cost,
                             quiet=args.quiet)
    except Exception as exc:  # show a readable message, not a traceback
        name = type(exc).__name__
        if "Authentication" in name or "api_key" in str(exc).lower():
            print("Could not sign in to the Claude API. Run `ant auth login`, or put "
                  "ANTHROPIC_API_KEY in a .env file (see .env.example).", file=sys.stderr)
        else:
            print(f"Error: {name}: {exc}", file=sys.stderr)
        return 1

    path = save_report(args.drug, result.report, args.out, meta=run_meta(
        result, context=args.context, web_search=not args.no_web))
    print(result.report)
    print(f"\nSaved to {path}", file=sys.stderr)
    print(f"Estimated cost: ${result.cost:.2f} at list prices "
          f"({result.usage.cached_share:.0%} of input read from cache). "
          "Your bill is what the Anthropic Console shows.", file=sys.stderr)
    if result.partial:
        print("The run stopped early, so the report is partial.", file=sys.stderr)
    return 0


def run_meta(result, *, context: str, web_search: bool) -> dict:
    """What is saved beside a report (the app's library reads it)."""
    return {"context": context, "model": result.model, "effort": result.effort,
            "level": result.level, "web_search": web_search, "searches": result.tool_calls,
            "trials": result.trials, "papers": result.papers,
            "unverified": sum(len(v) for v in result.unverified.values()),
            "cost": round(result.cost, 4), "cached_share": round(result.usage.cached_share, 3),
            "partial": result.partial}


if __name__ == "__main__":
    raise SystemExit(main())
