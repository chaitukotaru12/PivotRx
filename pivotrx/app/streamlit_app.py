"""PivotRx in the browser. Start it with `pivotrx-app` (or PivotRx.bat on Windows)."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

# Load .env from the folder the app was started in, then from the PivotRx folder.
try:
    from dotenv import load_dotenv
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass

from pivotrx import __version__  # noqa: E402  (imported after .env is loaded)
from pivotrx.agent import DEFAULT_MODEL, Progress, investigate  # noqa: E402
from pivotrx.reports import list_reports, save_report  # noqa: E402

REPORTS_DIR = Path(os.getenv("PIVOTRX_REPORTS") or Path.cwd() / "reports")
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
TOOL_LABELS = {
    "search_clinical_trials": "ClinicalTrials.gov search",
    "get_clinical_trial": "Reading trial record",
    "search_pubmed": "PubMed search",
    "get_pubmed_abstracts": "Reading PubMed abstracts",
    "search_europe_pmc": "Europe PMC search",
    "get_full_text_sections": "Reading full text",
    "search_sciencedirect": "ScienceDirect search",
    "web_search": "Web search",
}
ARG_KEYS = ["query", "nct_id", "pmids", "pmcid", "intervention", "condition", "sponsor"]

ICON = Path(__file__).resolve().parents[2] / "assets" / "pivotrx.png"
st.set_page_config(page_title="PivotRx", page_icon=str(ICON) if ICON.exists() else "💊",
                   layout="wide")
state = st.session_state
state.setdefault("running", None)   # parameters of the run in progress
state.setdefault("view", None)      # path of the report on screen


def describe(event: Progress) -> str:
    """A readable line for one search, e.g. '3. PubMed search: carbetocin Prader-Willi'."""
    label = TOOL_LABELS.get(event.tool or "", event.tool or "Step")
    detail = next((str(event.args[k]) for k in ARG_KEYS if event.args.get(k)), "")
    detail = detail if len(detail) <= 120 else detail[:117] + "..."
    return f"**{event.step}.** {label}" + (f": {detail}" if detail else "")


def show_markdown(text: str) -> None:
    # Streamlit reads $...$ as maths; reports mention dollar amounts, so escape them.
    st.markdown(text.replace("$", "\\$"))


def error_text(exc: Exception) -> str:
    name = type(exc).__name__
    if "Authentication" in name or "api_key" in str(exc).lower():
        return ("Could not sign in to the Claude API. Put your key after ANTHROPIC_API_KEY= in "
                "the .env file in the PivotRx folder (see .env.example), then restart the app.")
    if "RateLimit" in name:
        return "The Claude API says you've hit a rate limit. Wait a minute and try again."
    if "Connection" in name:
        return "Could not reach the internet or the Claude API. Check your connection and try again."
    return f"{name}: {exc}"


running = state.running is not None

# ---- Sidebar: settings check and past reports -------------------------------------------
with st.sidebar:
    st.header("Past reports")
    if not os.getenv("ANTHROPIC_API_KEY"):
        st.warning("No ANTHROPIC_API_KEY found. Add it to the .env file in the PivotRx folder "
                   "and restart the app. If you signed in with `ant auth login`, ignore this.")
    reports = list_reports(REPORTS_DIR)
    if not reports:
        st.caption("Reports you run will be listed here.")
    for path in reports[:40]:
        if st.button(path.stem, key=f"open-{path.name}", width="stretch",
                     disabled=running, type="primary" if state.view == str(path) else "secondary"):
            state.view = str(path)
            st.rerun()
    st.caption(f"Saved in {REPORTS_DIR}")
    st.caption(f"PivotRx {__version__}")

# ---- Main: the research form ------------------------------------------------------------
st.title("PivotRx")
st.caption("Why did a drug fail in clinical trials, and what might have made it succeed? "
           "PivotRx searches ClinicalTrials.gov, PubMed, Europe PMC and the web, then writes a "
           "cited report. A run takes a few minutes and uses Claude API credit.")

with st.form("research"):
    drug = st.text_input("Drug name or code", placeholder="e.g. carbetocin ACP-101")
    context = st.text_area("Extra context (optional)", height=80,
                           placeholder="e.g. Acadia, phase 3 COMPASS PWS, September 2025")
    col1, col2 = st.columns([3, 2])
    effort = col1.select_slider("How hard Claude thinks", options=EFFORTS, value="high",
                                help="Lower is faster and cheaper.")
    web = col2.toggle("Web search (press releases, news)", value=True)
    with st.expander("Advanced"):
        max_steps = st.number_input("Maximum search rounds", min_value=5, max_value=100,
                                    value=40, step=5, help="Caps how much one run can spend.")
        model = st.text_input("Claude model", value=os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL)
    submitted = st.form_submit_button("Run research", type="primary", disabled=running)

if submitted:
    if not drug.strip():
        st.error("Type a drug name or code first.")
    else:
        # Start the run on a fresh pass so the sidebar buttons are switched off while it works.
        state.running = dict(drug=drug.strip(), context=context.strip(), effort=effort,
                             web=web, max_steps=int(max_steps), model=model.strip() or DEFAULT_MODEL)
        st.rerun()

if running:
    run = state.running
    st.info("Keep this tab open until the report appears.")
    status = st.status(f"Researching {run['drug']} ...", expanded=True)

    def on_progress(event: Progress) -> None:
        if event.kind == "tool":
            status.write(describe(event))
            status.update(label=f"Researching {run['drug']} ... {event.step} searches so far")
        else:
            status.caption(event.text)

    try:
        result = investigate(run["drug"], context=run["context"], model=run["model"],
                             effort=run["effort"], use_web_search=run["web"],
                             max_iterations=run["max_steps"], quiet=True,
                             on_progress=on_progress)
    except Exception as exc:  # show a readable message, not a traceback
        status.update(label="The run stopped", state="error", expanded=True)
        st.error(error_text(exc))
        state.running = None
    else:
        path = save_report(run["drug"], result.report, REPORTS_DIR)
        status.update(label=f"Done: {result.tool_calls} searches", state="complete",
                      expanded=False)
        state.running = None
        state.view = str(path)
        st.rerun()

# ---- The report on screen ---------------------------------------------------------------
if state.view and not running:
    path = Path(state.view)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        st.divider()
        head, button = st.columns([4, 1])
        head.subheader(path.stem)
        button.download_button("Download .md", data=text, file_name=path.name,
                               mime="text/markdown", width="stretch")
        show_markdown(text)
    else:
        state.view = None
