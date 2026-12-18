"""PivotRx in the browser. Start it with `pivotrx-app` (or PivotRx.bat on Windows).

To add a capability, add a page file in views/ and list it in PAGES below."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

# Load .env from the folder the app was started in, then from the PivotRx folder.
try:
    from dotenv import load_dotenv
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass

from pivotrx.app import branding, ui  # noqa: E402  (imported after .env is loaded)

VIEWS = Path(__file__).with_name("views")
PAGES = [
    st.Page(VIEWS / "new_analysis.py", title="Failure analysis", icon=":material/science:",
            default=True),
    st.Page(VIEWS / "targeting.py", title="Indication targeting",
            icon=":material/my_location:"),
    st.Page(VIEWS / "library.py", title="Report library", icon=":material/folder_open:"),
    st.Page(VIEWS / "methodology.py", title="Methodology", icon=":material/fact_check:"),
]

st.set_page_config(page_title=f"{branding.PRODUCT} | {branding.TAGLINE}",
                   page_icon=str(ui.LOGO) if ui.LOGO.exists() else "💊",
                   layout="wide", initial_sidebar_state="collapsed")
st.session_state.setdefault("running", None)      # settings of the analysis in progress
st.session_state.setdefault("last_report", None)  # path of the newest report from this page

ui.inject_css()
# Hide the page menu while an analysis runs, so a click can't interrupt it.
page = st.navigation(PAGES, position="hidden" if st.session_state.running else "top")
ui.header()
page.run()
ui.footer()
