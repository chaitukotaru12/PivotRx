"""Command line.

Why a drug failed:   pivotrx "carbetocin ACP-101"
Where to target:     pivotrx --indication "ulcerative colitis" --target TYK2
"""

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


def _render_only(md_path: str, parser: argparse.ArgumentParser) -> int:
    """--render: make the readable files for a report that is already on disk."""
    from pathlib import Path

    from .render import pdf_available
    from .reports import load_meta, write_renderings

    src = Path(md_path)
    if not src.is_file():
        parser.error(f"No such report: {src}")
    meta = load_meta(src)
    written = write_renderings(src, src.read_text(encoding="utf-8"),
                               subject=meta.get("drug") or src.stem, meta=meta or None)
    if not written:
        print(f"Could not render {src}. Is the 'markdown' package installed?", file=sys.stderr)
        return 1
    print("Wrote " + ", ".join(str(p) for p in written), file=sys.stderr)
    if not pdf_available():
        print('For a PDF as well, install PDF support:  pip install -e ".[pdf]"', file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pivotrx",
        description="Two analyses, from ClinicalTrials.gov, PubMed, Europe PMC, Open "
                    "Targets and (optionally) ScienceDirect. Give a drug to research why "
                    "it failed and what might have made it succeed. Give --indication to "
                    "assess where to target: unmet need, tractability, competition and "
                    "probability of success.")
    parser.add_argument("drug", nargs="?", default=None,
                        help='Drug name and/or code, e.g. "carbetocin ACP-101"')
    parser.add_argument("--indication", default=None,
                        help='Run the targeting analysis on this indication instead, '
                             'e.g. "ulcerative colitis"')
    parser.add_argument("--target", default="",
                        help="With --indication: a target or mechanism you already have in "
                             'mind, e.g. "TYK2". Assessed directly, then ranked against '
                             "the alternatives.")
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
    parser.add_argument("--render", metavar="REPORT.md", default=None,
                        help="Don't run anything: turn a report you already have into a "
                             "styled .html and .pdf beside it. Needs no API key.")
    parser.add_argument("--quiet", action="store_true", help="Don't print progress")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    if args.render:
        return _render_only(args.render, parser)

    if args.drug and args.indication:
        parser.error("Give a drug or --indication, not both: they are different analyses.")
    if not args.drug and not args.indication:
        parser.error('Give a drug to research why it failed, e.g. pivotrx "carbetocin", '
                     'or --indication to assess where to target.')
    if args.target and not args.indication:
        parser.error("--target goes with --indication.")

    _load_env()
    from .agent import investigate, target_indication  # import after .env is loaded

    model = args.model or (None if args.level else os.getenv("CLAUDE_MODEL")) or None
    subject = args.indication or args.drug
    try:
        if args.indication:
            result = target_indication(args.indication, target=args.target,
                                       context=args.context, level=args.level, model=model,
                                       effort=args.effort, use_web_search=not args.no_web,
                                       max_iterations=args.max_steps, max_cost=args.max_cost,
                                       quiet=args.quiet)
        else:
            result = investigate(args.drug, context=args.context, level=args.level,
                                 model=model, effort=args.effort,
                                 use_web_search=not args.no_web,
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

    path = save_report(subject, result.report, args.out, meta=run_meta(
        result, context=args.context, web_search=not args.no_web, target=args.target))
    print(result.report)
    saved = [path] + [p for p in (path.with_suffix(".html"), path.with_suffix(".pdf"))
                      if p.exists()]
    print("\nSaved to " + ", ".join(str(p) for p in saved), file=sys.stderr)
    print(f"Estimated cost: ${result.cost:.2f} at list prices "
          f"({result.usage.cached_share:.0%} of input read from cache). "
          "Your bill is what the Anthropic Console shows.", file=sys.stderr)
    if result.partial:
        print("The run stopped early, so the report is partial.", file=sys.stderr)
    return 0


def run_meta(result, *, context: str, web_search: bool, target: str = "") -> dict:
    """What is saved beside a report (the app's library reads it)."""
    meta = {"context": context, "model": result.model, "effort": result.effort,
            "level": result.level, "mode": result.mode, "web_search": web_search,
            "searches": result.tool_calls, "trials": result.trials, "papers": result.papers,
            "unverified": sum(len(v) for v in result.unverified.values()),
            "cost": round(result.cost, 4), "cached_share": round(result.usage.cached_share, 3),
            "partial": result.partial}
    if target:
        meta["target"] = target
    return meta


if __name__ == "__main__":
    raise SystemExit(main())
