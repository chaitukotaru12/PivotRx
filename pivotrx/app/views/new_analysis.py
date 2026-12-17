"""New analysis: the request form, live progress and the finished report."""

import os
from pathlib import Path

import streamlit as st

from pivotrx.agent import DEFAULT_MODEL, Progress, investigate
from pivotrx.app import branding, ui
from pivotrx.reports import save_report

state = st.session_state
running = state.running is not None

ui.page_title("Research", "New analysis", branding.DESCRIPTION)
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
        effort = c1.select_slider("Analysis depth", options=list(ui.DEPTHS), value="high",
                                  format_func=ui.DEPTHS.get,
                                  help="Deeper analysis takes longer and uses more API credit.")
        c2.write("")
        web = c2.toggle("Include news and press releases", value=True)
        with st.expander("Advanced settings"):
            max_steps = st.number_input("Maximum search rounds", min_value=5, max_value=100,
                                        value=40, step=5, help="Caps what one analysis can spend.")
            model = st.text_input("Claude model",
                                  value=os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL)
        submitted = st.form_submit_button("Run analysis", type="primary", disabled=running,
                                          width="stretch")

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
        st.caption("An analysis takes a few minutes and uses Claude API credit.")

if submitted:
    if not drug.strip():
        st.error("Enter a drug name or code first.")
    else:
        # Start on a fresh pass so the page menu is hidden while the analysis runs.
        state.running = dict(drug=drug.strip(), context=context.strip(), effort=effort,
                             web=web, max_steps=int(max_steps),
                             model=model.strip() or DEFAULT_MODEL)
        state.last_error = None
        st.rerun()

if running:
    run = state.running
    st.info("Analysis in progress. Keep this tab open until the report appears.")
    status = st.status(f"Analysing {run['drug']} ...", expanded=True)

    def on_progress(event: Progress) -> None:
        if event.kind == "tool":
            status.write(ui.describe(event))
            status.update(label=f"Analysing {run['drug']} ... {event.step} searches so far")
        else:
            status.caption(event.text)

    try:
        result = investigate(run["drug"], context=run["context"], model=run["model"],
                             effort=run["effort"], use_web_search=run["web"],
                             max_iterations=run["max_steps"], quiet=True,
                             on_progress=on_progress)
    except Exception as exc:  # show a readable message, not a traceback
        state.last_error = ui.error_text(exc)
    else:
        path = save_report(run["drug"], result.report, ui.REPORTS_DIR, meta={
            "context": run["context"], "model": run["model"], "effort": run["effort"],
            "web_search": run["web"], "searches": result.tool_calls,
            "trials": result.trials, "papers": result.papers,
            "unverified": sum(len(v) for v in result.unverified.values())})
        state.last_report = str(path)
    state.running = None
    st.rerun()

if state.get("last_error"):
    st.error(state.last_error)
elif state.last_report and Path(state.last_report).exists():
    st.write("")
    ui.render_report(Path(state.last_report))
