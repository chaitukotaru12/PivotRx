"""Indication targeting: where to aim a programme, across four gates."""

import os
from pathlib import Path

import streamlit as st

from pivotrx.agent import DEFAULT_MAX_STEPS, Progress, target_indication
from pivotrx.app import ui
from pivotrx.cli import run_meta
from pivotrx.costs import DEFAULT_LEVEL, LEVELS
from pivotrx.reports import save_report

state = st.session_state
run = state.running
running = run is not None and run.get("mode") == "targeting"

ui.page_title("Research", "Indication targeting",
              "Where the open evidence supports aiming a programme, and what it cannot tell "
              "you.")
if not os.getenv("ANTHROPIC_API_KEY"):
    st.warning("No ANTHROPIC_API_KEY found. Add it to the .env file in the PivotRx folder and "
               "restart the app. If you signed in with `ant auth login`, ignore this.")

form_col, info_col = st.columns([3, 2], gap="large")
with form_col:
    with st.form("targeting"):
        indication = st.text_input("Indication", placeholder="e.g. ulcerative colitis")
        target = st.text_input("Target or mechanism (optional)", placeholder="e.g. TYK2",
                               help="Given one, the analysis assesses it directly, then "
                                    "ranks it against the alternatives.")
        context = st.text_area("Context (optional)", height=80,
                               placeholder="Modality, patient segment or constraint, e.g. "
                                           "oral small molecule, moderate to severe, "
                                           "biologic-experienced patients")
        c1, c2 = st.columns(2)
        level = c1.radio("Analysis level", options=list(LEVELS),
                         index=list(LEVELS).index(DEFAULT_LEVEL), format_func=ui.LEVEL_LABELS.get,
                         captions=[lv["blurb"] for lv in LEVELS.values()])
        cap = c2.selectbox("Spending cap", options=ui.CAPS, format_func=ui.cap_label,
                           help="Estimated at list prices. Near the cap the analysis stops "
                                "searching and writes its report; at the cap it stops and "
                                "keeps what it found as a partial report.")
        web = c2.toggle("Include news and press releases", value=True,
                        help="Web searches cost about one US cent each.")
        with st.expander("Advanced settings"):
            max_steps = st.number_input("Maximum search rounds", min_value=5, max_value=100,
                                        value=DEFAULT_MAX_STEPS, step=5,
                                        help="Near this limit the analysis writes its report.")
            effort = st.selectbox("Reasoning effort", options=list(ui.EFFORTS),
                                  format_func=ui.EFFORTS.get,
                                  help="Higher effort thinks longer and costs more.")
            model = st.text_input("Claude model", value=os.getenv("CLAUDE_MODEL") or "",
                                  placeholder="Level default",
                                  help="Leave empty to use the level's model.")
        submitted = st.form_submit_button("Run analysis", type="primary",
                                          disabled=run is not None, width="stretch")

with info_col:
    with st.container(border=True):
        st.markdown("**The four gates**")
        st.markdown("- **Unmet need:** what approved treatment leaves unaddressed, and in whom\n"
                    "- **Tractability:** whether the target is druggable and genetics support it\n"
                    "- **Competition:** who else is developing here, and at what phase\n"
                    "- **Probability of success:** published phase-transition rates for the "
                    "therapeutic group")
        st.markdown("**Not covered**")
        st.markdown("Market size, patient numbers, pricing, the payer environment and cost to "
                    "approve. Credible figures for those sit in subscription databases with no "
                    "open API, so the analysis names the gap rather than estimating one.")
        st.caption("An analysis takes a few minutes and uses Claude API credit: roughly "
                   "US\\$0.40 to \\$1 at Standard and \\$1.50 to \\$3 at Thorough (rough "
                   "estimates). Each report shows its own estimated cost.")

if submitted:
    if not indication.strip():
        st.error("Enter an indication first.")
    else:
        # Start on a fresh pass so the page menu is hidden while the analysis runs.
        state.running = dict(mode="targeting", indication=indication.strip(),
                             target=target.strip(), context=context.strip(), level=level,
                             effort=effort or None, web=web, max_steps=int(max_steps),
                             max_cost=cap, model=model.strip() or None)
        state.last_error = None
        st.rerun()

if running:
    subject = run["indication"] + (f" ({run['target']})" if run["target"] else "")
    st.info("Analysis in progress. Keep this tab open until the report appears.")
    status = st.status(f"Assessing {subject} ...", expanded=True)

    def on_progress(event: Progress) -> None:
        label = (f"Assessing {subject} ... {event.step} searches so far, "
                 f"about ${event.cost:.2f}")
        if event.kind == "tool":
            status.write(ui.describe(event))
            status.update(label=label)
        elif event.kind == "cost":
            status.update(label=label)
        else:
            status.caption(event.text)

    try:
        result = target_indication(run["indication"], target=run["target"],
                                   context=run["context"], level=run["level"],
                                   model=run["model"], effort=run["effort"],
                                   use_web_search=run["web"], max_iterations=run["max_steps"],
                                   max_cost=run["max_cost"], quiet=True,
                                   on_progress=on_progress)
    except Exception as exc:  # show a readable message, not a traceback
        state.last_error = ui.error_text(exc)
    else:
        path = save_report(subject, result.report, ui.REPORTS_DIR,
                           meta=run_meta(result, context=run["context"],
                                         web_search=run["web"], target=run["target"]))
        state.last_report = str(path)
    state.running = None
    st.rerun()

if state.get("last_error"):
    st.error(state.last_error)
elif state.last_report and Path(state.last_report).exists():
    st.write("")
    ui.render_report(Path(state.last_report))
