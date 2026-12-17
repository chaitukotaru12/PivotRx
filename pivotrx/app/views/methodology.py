"""Methodology: how PivotRx works, for users and for anyone evaluating the tool."""

import streamlit as st

from pivotrx.app import branding, ui

ui.page_title("About", "Methodology",
              f"How {branding.PRODUCT} builds each analysis and how to read the results.")

a, b, c = st.columns(3, gap="medium")
with a.container(border=True, height="stretch"):
    st.markdown("**1. Gather primary evidence**")
    st.markdown("An AI research agent (Anthropic's Claude) searches the trial registry, "
                "the biomedical literature and, optionally, company and regulatory news. "
                "It decides what to search next from what it has found.")
with b.container(border=True, height="stretch"):
    st.markdown("**2. Weigh the explanations**")
    st.markdown("It reconstructs the programme and the trial data, then tests each "
                "plausible cause of failure (biology, dose, endpoint, population, "
                "design, execution) against the evidence.")
with c.container(border=True, height="stretch"):
    st.markdown("**3. Recommend and verify**")
    st.markdown("It sets out prioritised recommendations and open questions. Every "
                "identifier in the report is checked against what was actually retrieved.")

st.markdown("### Evidence standards")
st.markdown(
    "- **[Source]** marks what a registry record, paper or announcement says. "
    "**[Inference]** marks the agent's own reasoning.\n"
    "- Company statements and news are labelled as such, never presented as peer-reviewed.\n"
    "- **Citation check:** any PMID, NCT number or DOI in the report that no search in that "
    "run returned is listed for manual verification.")

st.markdown("### Data sources")
st.dataframe([
    {"Source": "ClinicalTrials.gov (API v2)", "Covers": "Design, endpoints, status, posted results"},
    {"Source": "PubMed (NCBI E-utilities)", "Covers": "Peer-reviewed papers, abstracts, retractions"},
    {"Source": "Europe PMC", "Covers": "Open-access full text (discussion, limitations)"},
    {"Source": "ScienceDirect (optional)", "Covers": "Elsevier journal metadata, with an API key"},
    {"Source": "Web search (optional)", "Covers": "Press releases and regulatory news"},
], hide_index=True, width="stretch")

st.markdown("### Limitations")
st.markdown(
    "- Very recent failures may have no publication yet; the analysis then relies on "
    "company statements.\n"
    "- Paywalled papers are read at abstract level.\n"
    "- Recommendations are reasoned hypotheses for expert review, not conclusions.")
