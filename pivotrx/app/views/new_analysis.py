"""New analysis: the request form, live progress and the finished report."""

import os
from pathlib import Path

import streamlit as st

from pivotrx.agent import DEFAULT_MAX_STEPS, Progress, investigate
from pivotrx.app import branding, ui
from pivotrx.cli import run_meta
from pivotrx.costs import DEFAULT_LEVEL, LEVELS
from pivotrx.reports import save_report

state = st.session_state
run = state.running
running = run is not None and run.get("mode", "failure") == "failure"

ui.page_title("Research", "Failure analysis", branding.DESCRIPTION)
if not os.getenv("ANTHROPIC_API_KEY"):
    st.warning("No ANTHROPIC_API_KEY found. Add it to the .env file in the PivotRx folder and "
               "restart the app. If you signed in with `ant auth login`, ignore this.")

form_col, info_col = st.columns([3, 2], gap="large")
with form_col:
    with st.form("research"):
        drug = st.text_input("Drug name or code", placeholder="e.g. carbetocin ACP-101")
        context = st.text_area("Context (optional)", height=80,
                               placeholder="Sponsor, trial name, phase or date, e.g. "
                                           "Acadia, phase 3 COMPASS PWS, September 2025")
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
        st.markdown("**Sources reviewed**")
        st.markdown("- ClinicalTrials.gov registry and posted results\n"
                    "- PubMed and Europe PMC, including open-access full text\n"
                    "- ScienceDirect, when an Elsevier key is configured\n"
                    "- Company announcements and regulatory news")
        st.markdown("**Deliverable**")
        st.markdown("- Programme snapshot and trial data\n"
                    "- Failure hypotheses weighed against the evidence\n"
                    "- Prioritised recommendations and open questions\n"
                    "- Every claim sourced; unverified citations flagged")
        st.caption("An analysis takes a few minutes and uses Claude API credit: roughly "
                   "US\\$0.40 to \\$1 at Standard and \\$1.50 to \\$3 at Thorough (rough "
                   "estimates). Each report shows its own estimated cost.")

if submitted:
    if not drug.strip():
        st.error("Enter a drug name or code first.")
    else:
        # Start on a fresh pass so the page menu is hidden while the analysis runs.
        state.running = dict(mode="failure", drug=drug.strip(),
                             context=context.strip(), level=level,
                             effort=effort or None, web=web, max_steps=int(max_steps),
                             max_cost=cap, model=model.strip() or None)
        state.last_error = None
        st.rerun()

if running:
    st.info("Analysis in progress. Keep this tab open until the report appears.")
    status = st.status(f"Analysing {run['drug']} ...", expanded=True)

    def on_progress(event: Progress) -> None:
        label = (f"Analysing {run['drug']} ... {event.step} searches so far, "
                 f"about ${event.cost:.2f}")
        if event.kind == "tool":
            status.write(ui.describe(event))
            status.update(label=label)
        elif event.kind == "cost":
            status.update(label=label)
        else:
            status.caption(event.text)

    try:
        result = investigate(run["drug"], context=run["context"], level=run["level"],
                             model=run["model"], effort=run["effort"],
                             use_web_search=run["web"], max_iterations=run["max_steps"],
                             max_cost=run["max_cost"], quiet=True, on_progress=on_progress)
    except Exception as exc:  # show a readable message, not a traceback
        state.last_error = ui.error_text(exc)
    else:
        path = save_report(run["drug"], result.report, ui.REPORTS_DIR,
                           meta=run_meta(result, context=run["context"], web_search=run["web"]))
        state.last_report = str(path)
    state.running = None
    st.rerun()

if state.get("last_error"):
    st.error(state.last_error)
elif state.last_report and Path(state.last_report).exists():
    st.write("")
    ui.render_report(Path(state.last_report))
