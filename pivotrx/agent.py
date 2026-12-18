"""The agent loop: Claude + the data-source tools, run with the SDK's tool runner.

Two modes share this loop, and share one set of cost controls:
  investigate()       — why a drug failed in clinical trials.
  target_indication() — where to target in an indication, across four gates.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Callable

import anthropic

from . import sources, tools
from .costs import DEFAULT_LEVEL, LEVELS, WRAP_UP_SHARE, Usage, default_cap
from .prompts import (SYSTEM_PROMPT, TARGETING_SYSTEM_PROMPT, targeting_user_prompt,
                      user_prompt)

DEFAULT_MODEL = LEVELS[DEFAULT_LEVEL]["model"]
DEFAULT_MAX_STEPS = 25

WRAP_UP_NOTE = ("The research budget for this run is nearly used up, so no more searches will "
                "run. Do not call any more tools. Write the final report now from the evidence "
                "you already have, and list in Open questions what you could not check.")


@dataclass
class RunResult:
    report: str
    tool_calls: int
    unverified: dict[str, list[str]]
    stop_reason: str | None
    trials: int = 0          # trial records retrieved
    papers: int = 0          # PubMed records retrieved
    usage: Usage = field(default_factory=Usage)
    partial: bool = False    # stopped at the spending cap before the report was written
    model: str = DEFAULT_MODEL
    effort: str = "medium"
    level: str | None = None
    mode: str = "failure"    # "failure" or "targeting"

    @property
    def cost(self) -> float:
        """Estimated cost in US dollars, at list prices."""
        return self.usage.cost


@dataclass
class Progress:
    """One progress update. kind is "info", "tool" or "cost"; step counts tool calls."""
    kind: str
    text: str
    tool: str | None = None
    args: dict = field(default_factory=dict)
    step: int = 0
    cost: float = 0.0


ProgressCallback = Callable[[Progress], None]


def resolve_level(level: str | None, model: str | None, effort: str | None) -> tuple[str, str]:
    """The model and effort a run uses: an explicit model or effort wins over the level's."""
    preset = LEVELS.get(level or "") or (None if model else LEVELS[DEFAULT_LEVEL])
    model = model or preset["model"]
    if not effort:
        effort = preset["effort"] if preset else "high"
    return model, effort


def investigate(drug: str, *, context: str = "", level: str | None = None,
                model: str | None = None, effort: str | None = None,
                use_web_search: bool = True, max_iterations: int = DEFAULT_MAX_STEPS,
                max_cost: float | None = None, quiet: bool = False,
                on_progress: ProgressCallback | None = None) -> RunResult:
    """Research why a drug failed in clinical trials and what might have worked.

    level is "standard" (Sonnet 5.5) or "thorough" (Opus 5.5); model and effort override it.
    max_cost is a spending cap in US dollars at list prices: None uses the level's default,
    0 means no cap. Near the cap the agent is told to write its report; at the cap the run
    stops and returns a partial report. Progress goes to stderr unless quiet, and to on_progress if given.
    """
    return _run(subject=drug, mode="failure", system=SYSTEM_PROMPT,
                first_message=user_prompt(drug, context), level=level, model=model,
                effort=effort, use_web_search=use_web_search, max_iterations=max_iterations,
                max_cost=max_cost, quiet=quiet, on_progress=on_progress)


def target_indication(indication: str, *, target: str = "", context: str = "",
                      level: str | None = None, model: str | None = None,
                      effort: str | None = None, use_web_search: bool = True,
                      max_iterations: int = DEFAULT_MAX_STEPS,
                      max_cost: float | None = None, quiet: bool = False,
                      on_progress: ProgressCallback | None = None) -> RunResult:
    """Assess where to target in an indication, across four gates: unmet need,
    tractability, competition and probability of success.

    target is an optional target or mechanism the user already has in mind. The settings
    and the spending cap work exactly as they do for investigate().
    """
    subject = f"{indication} ({target})" if target else indication
    return _run(subject=subject, mode="targeting", system=TARGETING_SYSTEM_PROMPT,
                first_message=targeting_user_prompt(indication, target, context),
                level=level, model=model, effort=effort, use_web_search=use_web_search,
                max_iterations=max_iterations, max_cost=max_cost, quiet=quiet,
                on_progress=on_progress)


def _run(*, subject: str, mode: str, system: str, first_message: str,
         level: str | None, model: str | None, effort: str | None,
         use_web_search: bool, max_iterations: int, max_cost: float | None,
         quiet: bool, on_progress: ProgressCallback | None) -> RunResult:
    """The agent loop both modes run on, including the spending cap and the citation check."""
    drug = subject
    if max_cost is None:
        max_cost = default_cap(level, model)
    model, effort = resolve_level(level, model, effort)

    def log(event: Progress) -> None:
        if not quiet:
            print(event.text, file=sys.stderr, flush=True)
        if on_progress is not None:
            on_progress(event)

    sources.REGISTRY.clear()  # each run checks citations against its own searches only
    tools.set_wrap_up(None)
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY or an `ant auth login` profile
    tool_defs = tools.build_tools(use_web_search=use_web_search, mode=mode)

    if not sources.sciencedirect_available():
        log(Progress("info", "ScienceDirect: off (set ELSEVIER_API_KEY to turn it on)"))
    cap_text = f", spending cap ${max_cost:.2f}" if max_cost else ""
    verb = "Assessing" if mode == "targeting" else "Investigating"
    log(Progress("info", f"{verb} {drug!r} with {model} (effort {effort}{cap_text}) ..."))

    runner = client.beta.messages.tool_runner(
        model=model,
        max_tokens=20000,
        system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        # Prompt caching: each request re-sends the whole conversation so far. This marks
        # its end, so the next request reads that part from the cache at a small fraction
        # of the input price. The prompt has no timestamps, so the prefix stays identical.
        cache_control={"type": "ephemeral"},
        # If a safety classifier declines a turn, the API retries it on the model's
        # default fallback (Opus 5.5 -> Opus 4.8, Sonnet 5.5 -> Sonnet 5).
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        tools=tool_defs,
        max_iterations=max_iterations,
        messages=[{"role": "user", "content": first_message}],
    )

    usage = Usage()
    wrap_up_at = max_cost * WRAP_UP_SHARE if max_cost else None
    wrapping = capped = False
    notes: list[str] = []  # text the model wrote along the way, kept for a partial report
    tool_calls = 0
    final = None
    try:
        for message in runner:
            final = message
            usage.add(getattr(message, "usage", None), getattr(message, "model", None) or model)
            for block in message.content:
                if block.type in ("tool_use", "server_tool_use"):
                    tool_calls += 1
                    inputs = dict(block.input or {})
                    args = ", ".join(f"{k}={v!r}" for k, v in inputs.items())
                    log(Progress("tool", f"  [{tool_calls:>2}] {block.name}({args[:140]})",
                                 tool=block.name, args=inputs, step=tool_calls,
                                 cost=usage.cost))
                elif block.type == "text" and block.text.strip():
                    notes.append(block.text.strip())
            log(Progress("cost", f"       estimated cost so far: ${usage.cost:.2f}",
                         step=tool_calls, cost=usage.cost))

            more_to_do = message.stop_reason in ("tool_use", "pause_turn")
            if max_cost and usage.cost >= max_cost and more_to_do:
                capped = True
                log(Progress("info", f"Spending cap of ${max_cost:.2f} reached; stopping.",
                             cost=usage.cost))
                close = getattr(runner, "close", None)
                if close is not None:
                    close()
                break
            near_cap = wrap_up_at is not None and usage.cost >= wrap_up_at
            near_step_limit = usage.requests >= max_iterations - 2
            if more_to_do and not wrapping and (near_cap or near_step_limit):
                wrapping = True
                tools.set_wrap_up(WRAP_UP_NOTE)
                why = "spending cap" if near_cap else "search-round limit"
                log(Progress("info", f"Nearing the {why}; asking for the report now.",
                             cost=usage.cost))
    finally:
        tools.set_wrap_up(None)

    if final is None:
        raise RuntimeError("The model returned no response.")
    if final.stop_reason == "refusal":
        raise RuntimeError("The request was declined by the model's safety system.")

    report = "\n".join(b.text for b in final.content if b.type == "text").strip()
    partial = capped or final.stop_reason in ("tool_use", "pause_turn") or not report
    if partial:
        report = _partial_report(drug, notes, max_cost if capped else None)

    unverified = sources.REGISTRY.unverified(report)
    if any(unverified.values()):
        lines = ["", "---", "## Citation check",
                 "These identifiers appear in the report but were not returned by any "
                 "search in this run. Verify them before relying on them:"]
        for kind, ids in unverified.items():
            for ident in ids:
                lines.append(f"- {kind} {ident}")
        report += "\n".join(lines)
    report += (f"\n\n---\n_Generated by PivotRx with {model} (effort {effort}); "
               f"{tool_calls} tool calls; {sources.REGISTRY.summary()}; {usage.summary()}. "
               "AI-generated analysis: check key facts against the cited sources._\n")
    log(Progress("info", f"Done: {usage.summary()}", cost=usage.cost))
    return RunResult(report=report, tool_calls=tool_calls, unverified=unverified,
                     stop_reason=final.stop_reason, trials=len(sources.REGISTRY.ncts),
                     papers=len(sources.REGISTRY.pmids), usage=usage, partial=partial,
                     model=model, effort=effort, level=level, mode=mode)


def _partial_report(drug: str, notes: list[str], cap: float | None) -> str:
    """What a run that stopped early hands back: the model's notes and the sources found."""
    why = (f"the spending cap of ${cap:.2f}" if cap is not None
           else "the limit on search rounds")
    parts = [f"# {drug}: partial analysis", "",
             f"> This run stopped at {why} before the full report was written. Below are the "
             "notes the analysis made along the way and the records it retrieved. Raise the "
             "cap or the search-round limit and run it again for a complete report.", ""]
    if notes:
        parts += ["## Notes from the analysis", "", *notes, ""]
    ncts = sorted(sources.REGISTRY.ncts)
    pmids = sorted(sources.REGISTRY.pmids)
    genes = sorted(sources.REGISTRY.genes)
    terms = sorted(sources.REGISTRY.terms)
    if ncts:
        parts += ["## Trial records retrieved", "", ", ".join(ncts), ""]
    if pmids:
        parts += ["## PubMed records retrieved", "", ", ".join(f"PMID {p}" for p in pmids), ""]
    if terms:
        parts += ["## Disease terms retrieved", "", ", ".join(terms), ""]
    if genes:
        parts += ["## Targets retrieved", "", ", ".join(genes), ""]
    apps = sorted(sources.REGISTRY.apps)
    if apps:
        parts += ["## FDA applications retrieved", "", ", ".join(apps), ""]
    return "\n".join(parts).rstrip()
