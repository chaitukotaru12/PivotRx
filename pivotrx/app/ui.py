"""Shared building blocks for the PivotRx app pages: styling, header, footer, report view.
New pages go in views/ and are listed in streamlit_app.py."""

from __future__ import annotations

import base64
import datetime as dt
import html
import os
from pathlib import Path

import streamlit as st

from pivotrx import __version__
from pivotrx.agent import Progress
from pivotrx.costs import LEVELS
from pivotrx.app import branding as b
from pivotrx.reports import load_meta

ASSETS = Path(__file__).resolve().parents[2] / "assets"
LOGO = ASSETS / "pivotrx.png"
REPORTS_DIR = Path(os.getenv("PIVOTRX_REPORTS") or Path.cwd() / "reports")

LEVEL_LABELS = {key: lv["label"] for key, lv in LEVELS.items()}
EFFORTS = {"": "Level default", "low": "Low", "medium": "Medium", "high": "High",
           "xhigh": "Extra high", "max": "Maximum"}
CAPS = [None, 1.0, 2.0, 3.0, 5.0, 10.0, 0.0]   # None: the level's default; 0: no cap


def cap_label(cap: float | None) -> str:
    if cap is None:
        return "Automatic (" + ", ".join(f"{lv['label']} ${lv['max_cost']:.2f}"
                                         for lv in LEVELS.values()) + ")"
    return "No cap" if cap == 0 else f"${cap:.2f}"


def level_label(meta: dict) -> str:
    """How a saved report's level reads, including reports made before levels existed."""
    if meta.get("level") in LEVEL_LABELS:
        return LEVEL_LABELS[meta["level"]]
    return meta.get("model") or "-"


def money(value) -> str:
    return "-" if value is None else f"${value:.2f}"


MODE_LABELS = {"failure": "Failure analysis", "targeting": "Indication targeting"}

TOOL_LABELS = {
    "search_clinical_trials": "ClinicalTrials.gov search",
    "get_clinical_trial": "Trial record review",
    "search_pubmed": "PubMed search",
    "get_pubmed_abstracts": "Abstract review",
    "search_europe_pmc": "Europe PMC search",
    "get_full_text_sections": "Full-text review",
    "search_sciencedirect": "ScienceDirect search",
    "web_search": "News and press search",
    "search_opentargets": "Open Targets lookup",
    "get_disease_profile": "Disease profile",
    "get_disease_targets": "Target association review",
    "get_target_profile": "Tractability review",
    "get_disease_drugs": "Competitor review",
    "get_phase_success_rates": "Success-rate benchmark",
    "search_fda_approvals": "FDA approval record",
    "get_fda_label": "Approved label review",
    "search_regulatory_news": "Regulator news search",
}
ARG_KEYS = ["query", "nct_id", "pmids", "pmcid", "intervention", "condition", "sponsor",
            "efo_id", "ensembl_id", "therapeutic_group", "name"]


def _logo_tag(size: int) -> str:
    if not LOGO.exists():
        return ""
    data = base64.b64encode(LOGO.read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" width="{size}" height="{size}" alt="">'


def inject_css() -> None:
    st.markdown(f"""<style>
    .block-container {{ padding-top: 2.2rem; max-width: 1240px; }}
    footer {{ visibility: hidden; }}
    h1, h2, h3 {{ letter-spacing: -0.01em; }}
    .prx-header {{ display: flex; align-items: center; gap: 16px; padding: 18px 24px;
        border-radius: 12px; margin-bottom: 1.6rem;
        background: linear-gradient(100deg, {b.PRIMARY} 0%, {b.PRIMARY_DARK} 100%); }}
    .prx-header img {{ border-radius: 10px; }}
    .prx-title {{ color: #fff; font-size: 1.55rem; font-weight: 700; margin: 0; line-height: 1.2; }}
    .prx-tag {{ color: rgba(255,255,255,.82); font-size: .92rem; margin: 2px 0 0; }}
    .prx-badge {{ margin-left: auto; color: #fff; font-size: .75rem; padding: 4px 12px;
        border: 1px solid rgba(255,255,255,.45); border-radius: 999px; white-space: nowrap; }}
    .prx-eyebrow {{ color: {b.ACCENT}; font-size: .78rem; font-weight: 700;
        letter-spacing: .08em; text-transform: uppercase; margin: 0 0 .2rem; }}
    .prx-footer {{ display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap;
        margin-top: 3rem; padding-top: 1rem; border-top: 1px solid {b.BORDER};
        color: {b.MUTED}; font-size: .8rem; }}
    div[data-testid="stMetric"] {{ background: {b.PANEL}; border: 1px solid {b.BORDER};
        border-radius: 10px; padding: 12px 16px; }}
    div[data-testid="stMetricLabel"] p {{ color: {b.MUTED}; font-size: .8rem; }}
    </style>""", unsafe_allow_html=True)


def header() -> None:
    st.markdown(
        f'<div class="prx-header">{_logo_tag(44)}<div>'
        f'<p class="prx-title">{html.escape(b.PRODUCT)}</p>'
        f'<p class="prx-tag">{html.escape(b.TAGLINE)}</p></div>'
        f'<span class="prx-badge">v{__version__}</span></div>', unsafe_allow_html=True)


def page_title(eyebrow: str, title: str, intro: str = "") -> None:
    st.markdown(f'<p class="prx-eyebrow">{html.escape(eyebrow)}</p>', unsafe_allow_html=True)
    st.markdown(f"## {title}")
    if intro:
        st.caption(intro)


def footer() -> None:
    left = f"{b.PRODUCT} {__version__}"
    if b.COMPANY:
        left += f" · {b.COMPANY}"
    if b.CONTACT:
        left += f" · {b.CONTACT}"
    st.markdown(
        f'<div class="prx-footer"><span>{html.escape(left)}</span>'
        '<span>AI-assisted research aid. Not medical, regulatory or investment advice. '
        'Verify key facts against the cited sources.</span></div>', unsafe_allow_html=True)


def describe(event: Progress) -> str:
    """A readable line for one search, e.g. '3. PubMed search: carbetocin Prader-Willi'."""
    label = TOOL_LABELS.get(event.tool or "", event.tool or "Step")
    detail = next((str(event.args[k]) for k in ARG_KEYS if event.args.get(k)), "")
    detail = detail if len(detail) <= 120 else detail[:117] + "..."
    return f"**{event.step}.** {label}" + (f": {detail}" if detail else "")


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


def report_title(path: Path, meta: dict) -> str:
    return meta.get("drug") or path.stem


def report_date(path: Path, meta: dict) -> str:
    try:
        when = dt.datetime.fromisoformat(meta["created"])
    except (KeyError, ValueError):
        when = dt.datetime.fromtimestamp(path.stat().st_mtime)
    return when.strftime("%d %b %Y, %H:%M")


def render_report(path: Path) -> None:
    """The report with its details, download button and key figures."""
    text = path.read_text(encoding="utf-8")
    meta = load_meta(path)
    with st.container(border=True):
        left, right = st.columns([3, 1], vertical_alignment="center")
        with left:
            st.markdown('<p class="prx-eyebrow">Analysis report</p>', unsafe_allow_html=True)
            st.subheader(report_title(path, meta))
            details = [report_date(path, meta)]
            if meta.get("mode") in MODE_LABELS:
                details.append(MODE_LABELS[meta["mode"]])
            if meta.get("level"):
                details.append(f"{level_label(meta)} level")
            if "web_search" in meta:
                details.append("News search on" if meta["web_search"] else "News search off")
            if meta.get("model"):
                details.append(f"{meta['model']}, effort {meta.get('effort', '-')}")
            st.caption(" · ".join(details))
            if meta.get("target"):
                st.caption(f"Target or mechanism: {meta['target']}")
            if meta.get("context"):
                st.caption(f"Context: {meta['context']}")
        # The PDF is the one to share, so it leads when it exists. Reports saved before
        # these formats existed have neither file, so make them now rather than ask the
        # reader to go to a command line for a report that is already on disk.
        pdf, html = path.with_suffix(".pdf"), path.with_suffix(".html")
        if not html.exists():
            from pivotrx.reports import write_renderings
            write_renderings(path, text, subject=meta.get("drug") or path.stem,
                             meta=meta or None)
        if pdf.exists():
            right.download_button("Download PDF", data=pdf.read_bytes(), file_name=pdf.name,
                                  mime="application/pdf", type="primary", width="stretch",
                                  key=f"download-pdf-{path.name}")
        if html.exists():
            right.download_button("Download web page", data=html.read_text(encoding="utf-8"),
                                  file_name=html.name, mime="text/html", width="stretch",
                                  key=f"download-html-{path.name}")
        right.download_button("Download markdown", data=text, file_name=path.name,
                              mime="text/markdown",
                              type="primary" if not pdf.exists() else "secondary",
                              width="stretch", key=f"download-{path.name}")
        if meta.get("partial"):
            st.warning("This run stopped at its spending cap or search-round limit before the "
                       "report was finished, so the report is partial. Run it again with a "
                       "higher cap for a complete analysis.")
        if "searches" in meta:
            cols = st.columns(5)
            cols[0].metric("Searches run", meta.get("searches", 0))
            cols[1].metric("Trial records", meta.get("trials", 0))
            cols[2].metric("PubMed records", meta.get("papers", 0))
            cols[3].metric("Citations to verify", meta.get("unverified", 0),
                           help="Identifiers in the report that no search in this run returned.")
            cols[4].metric("Estimated cost", money(meta.get("cost")),
                           help="Estimated from token usage at Anthropic's list prices. "
                                "Your bill is what the Anthropic Console shows.")
        st.divider()
        # Streamlit reads $...$ as maths; reports mention dollar amounts, so escape them.
        st.markdown(text.replace("$", "\\$"))
