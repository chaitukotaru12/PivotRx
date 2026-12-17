"""Report library: every saved analysis, searchable."""

import streamlit as st

from pivotrx.app import ui
from pivotrx.reports import list_reports, load_meta

ui.page_title("Archive", "Report library", "Every analysis run on this computer.")

reports = [(p, load_meta(p)) for p in list_reports(ui.REPORTS_DIR)]
if not reports:
    st.info("No reports yet. Run your first analysis to see it here.")
    st.page_link("views/new_analysis.py", label="Start a new analysis", icon=":material/science:")
    st.stop()

query = st.text_input("Search reports", placeholder="Filter by drug or context")
if query:
    q = query.lower()
    reports = [(p, m) for p, m in reports
               if q in ui.report_title(p, m).lower() or q in (m.get("context") or "").lower()]

if not reports:
    st.caption("No reports match that search.")
    st.stop()

st.dataframe(
    [{"Drug": ui.report_title(p, m), "Date": ui.report_date(p, m),
      "Level": ui.level_label(m), "Est. cost": ui.money(m.get("cost")),
      "Searches": m.get("searches"), "Trials": m.get("trials"), "Papers": m.get("papers")}
     for p, m in reports],
    hide_index=True, width="stretch")

choice = st.selectbox("Open report", options=range(len(reports)),
                      format_func=lambda i: f"{ui.report_title(*reports[i])}  ·  "
                                            f"{ui.report_date(*reports[i])}")
ui.render_report(reports[choice][0])
st.caption(f"Reports are saved in {ui.REPORTS_DIR}")
