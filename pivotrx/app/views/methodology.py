"""Methodology: how PivotRx works, for users and for anyone evaluating the tool."""

import streamlit as st

from pivotrx.app import branding, ui

ui.page_title("About", "Methodology",
              f"How {branding.PRODUCT} builds each analysis and how to read the results.")

st.markdown("### Two modes")
left, right = st.columns(2, gap="medium")
with left.container(border=True, height="stretch"):
    st.markdown("**Failure analysis**")
    st.markdown("Starts from a drug that failed in the clinic and works out what failed, "
                "why, and what might have made it succeed.")
with right.container(border=True, height="stretch"):
    st.markdown("**Indication targeting**")
    st.markdown("Starts from an indication and assesses whether it is worth going after, "
                "on unmet need, tractability, competition and published probability of success.")

st.markdown("### How a failure analysis is built")
a, b, c = st.columns(3, gap="medium")
with a.container(border=True, height="stretch"):
    st.markdown("**1. Gather primary evidence**")
    st.markdown("An AI research agent (Anthropic's Claude) searches the trial registry, "
                "the biomedical literature, the FDA's approval record and the "
                "regulators' announcements. It decides what to search next from what "
                "it has found.")
with b.container(border=True, height="stretch"):
    st.markdown("**2. Weigh the explanations**")
    st.markdown("It reconstructs the programme and the trial data, then tests each "
                "plausible cause of failure (biology, dose, endpoint, population, "
                "design, execution) against the evidence.")
with c.container(border=True, height="stretch"):
    st.markdown("**3. Recommend and verify**")
    st.markdown("It sets out prioritised recommendations and open questions. Every "
                "identifier in the report is checked against what was actually retrieved.")

st.markdown("### The four targeting gates")
st.dataframe([
    {"Gate": "1. Unmet need",
     "What it answers": "What is approved already, and what it leaves untreated",
     "Evidence": "Trial registry, literature, Open Targets"},
    {"Gate": "2. Tractability",
     "What it answers": "Can the biology be drugged, and does human genetics support it",
     "Evidence": "Open Targets tractability buckets and genetic evidence"},
    {"Gate": "3. Competition",
     "What it answers": "Who else is in this indication, at what phase, on what mechanism",
     "Evidence": "Open Targets clinical candidates, trial registry"},
    {"Gate": "4. Probability of success",
     "What it answers": "The published phase-transition rate for this therapeutic area",
     "Evidence": "Wong, Siah & Lo (2019), Biostatistics 20(2):273-286"},
], hide_index=True, width="stretch")
st.markdown(
    "Gate 4 estimates nothing. It reports rates transcribed from the published paper "
    "(PMID 29394327) with the corrections from its corrigendum (PMID 30445524). Where the "
    "paper has no row for a therapeutic area, the report says so instead of interpolating one.")

st.markdown("### What targeting does not cover")
st.warning(
    "**No market size, price, patient count or payer view.** Commercial size and the payer "
    "environment sit in paid databases (Evaluate, Citeline, IQVIA, GlobalData) with no open "
    "API, so the agent refuses those figures outright rather than estimate them. Every "
    "targeting report ends with a section saying so. A plausible-looking market number with "
    "nothing behind it is worse than no number.", icon=":material/info:")

st.markdown("### Evidence standards")
st.markdown(
    "- **[Source]** marks what a registry record or paper says. **[Inference]** marks the "
    "agent's own reasoning. **[Regulator]** marks what an agency stated or decided, with "
    "its date, and **[Company]** marks what a sponsor announced, with its date.\n"
    "- Company statements and regulator announcements are never presented as "
    "peer-reviewed. An announcement reports a result; it does not establish one.\n"
    "- **Citation check:** any PMID, NCT number, DOI, gene id, disease term, ChEMBL id or "
    "FDA application number in the report that no search in that run returned is listed "
    "for manual verification.\n"
    "- Drugs@FDA holds approvals, not refusals, so finding nothing there is never treated "
    "as evidence that a drug was rejected, and the regulator feeds say how far back they "
    "reached so a miss is not read as nothing having happened.\n"
    "- An association score is a weight of evidence, not causality; a tractability bucket "
    "says a target can be reached, not that reaching it works.")

st.markdown("### Data sources")
st.dataframe([
    {"Source": "ClinicalTrials.gov (API v2)", "Covers": "Design, endpoints, status, posted results"},
    {"Source": "PubMed (NCBI E-utilities)", "Covers": "Peer-reviewed papers, abstracts, retractions"},
    {"Source": "Europe PMC", "Covers": "Open-access full text (discussion, limitations)"},
    {"Source": "Open Targets Platform", "Covers": "Associations, genetics, tractability, drugs in the indication"},
    {"Source": "openFDA (Drugs@FDA, labels)", "Covers": "US approval record and the approved label; approvals, not refusals"},
    {"Source": "FDA and EMA news feeds", "Covers": "Regulator announcements, EU opinions, withdrawn applications (recent items)"},
    {"Source": "ScienceDirect (optional)", "Covers": "Elsevier journal metadata, with an API key"},
    {"Source": "Web search (optional)", "Covers": "Press releases and regulatory news"},
], hide_index=True, width="stretch")

st.markdown("### How a report is saved")
st.markdown(
    "Every run is written three ways: **markdown** as the source of truth, a self-contained "
    "**HTML** page for reading and sending, and a **PDF** of that page where PDF support is "
    "installed. All three are on the download row under any report in the library.\n\n"
    "The HTML and the PDF open on a summary page: the bottom line, what the report cites, "
    "how its claims divide between sources and the agent's own reasoning, and a card for "
    "each gate or main section. **Every figure there is counted off the page.** There are "
    "no scores, ratings or confidence gauges, because the agent does not produce them and "
    "a number with nothing behind it is the one thing a reader should not trust.\n\n"
    "The PDF is drawn with the standard PDF fonts, which cover Latin-1 and no more, so a few "
    "symbols are swapped for ones those fonts can draw: a true minus sign becomes a hyphen and "
    "\u2264 becomes <=. Without the swap those characters come out as blank boxes, which would "
    "turn a negative result into a positive-looking one. The markdown and the HTML keep the "
    "originals."
)

st.markdown("### Levels and cost")
st.markdown(
    "- **Standard** uses Claude Sonnet 5.5 and suits most drugs. **Thorough** uses Claude "
    "Opus 5.5 for complex or contested failures, at about two to three times the cost.\n"
    "- Each run reuses the earlier part of its own conversation from Anthropic's prompt "
    "cache, which bills that part at a small fraction of the normal input price.\n"
    "- A spending cap protects every run. Near the cap the agent stops searching and writes "
    "its report; at the cap the run stops and keeps what it found as a partial report.\n"
    "- Costs shown are estimates from token usage at Anthropic's list prices. Your bill is "
    "what the Anthropic Console shows.")

st.markdown("### Limitations")
st.markdown(
    "- Very recent failures may have no publication yet; the analysis then relies on "
    "company statements.\n"
    "- Paywalled papers are read at abstract level.\n"
    "- Recommendations are reasoned hypotheses for expert review, not conclusions.\n"
    "- Published phase-transition rates are historical averages over a therapeutic area: a "
    "reference point for one programme, not a prediction about it.")
