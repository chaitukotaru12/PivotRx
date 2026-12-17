"""Command line: pivotrx "carbetocin ACP-101" """

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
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
    parser.add_argument("--model", default=None, help="Claude model (default: claude-opus-5-5)")
    parser.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"],
                        help="How hard the model thinks (default: high)")
    parser.add_argument("--no-web", action="store_true",
                        help="Turn off web search (press releases, regulatory news)")
    parser.add_argument("--max-steps", type=int, default=40, help="Cap on tool-call rounds")
    parser.add_argument("--quiet", action="store_true", help="Don't print progress")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    _load_env()
    from .agent import DEFAULT_MODEL, investigate  # import after .env is loaded

    try:
        result = investigate(args.drug, context=args.context,
                             model=args.model or os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL,
                             effort=args.effort, use_web_search=not args.no_web,
                             max_iterations=args.max_steps, quiet=args.quiet)
    except Exception as exc:  # show a readable message, not a traceback
        name = type(exc).__name__
        if "Authentication" in name or "api_key" in str(exc).lower():
            print("Could not sign in to the Claude API. Run `ant auth login`, or put "
                  "ANTHROPIC_API_KEY in a .env file (see .env.example).", file=sys.stderr)
        else:
            print(f"Error: {name}: {exc}", file=sys.stderr)
        return 1

    path = save_report(args.drug, result.report, args.out, meta={
        "context": args.context, "model": args.model or os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL,
        "effort": args.effort, "web_search": not args.no_web, "searches": result.tool_calls,
        "trials": result.trials, "papers": result.papers,
        "unverified": sum(len(v) for v in result.unverified.values())})
    print(result.report)
    print(f"\nSaved to {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
