"""Tool definitions the agent can call. Each returns compact JSON text."""

from __future__ import annotations

import json
from typing import Any, Callable

import requests
from anthropic import beta_tool

from . import sources

MAX_TOOL_CHARS = 30000

# Set by the agent when a run nears its spending cap: tools then return this note
# instead of searching, so the model writes its report with what it already has.
_wrap_up_note: str | None = None


def set_wrap_up(note: str | None) -> None:
    global _wrap_up_note
    _wrap_up_note = note


def _wrap(fn: Callable[[], Any]) -> str:
    if _wrap_up_note:
        return json.dumps({"stopped": _wrap_up_note})
    try:
        text = json.dumps(fn(), ensure_ascii=False, default=str)
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "?"
        return json.dumps({"error": f"HTTP {code} from source", "detail": str(exc)[:300]})
    except requests.RequestException as exc:
        return json.dumps({"error": "Network problem reaching source", "detail": str(exc)[:300]})
    except Exception as exc:  # parsing problems etc. — let the model recover
        return json.dumps({"error": type(exc).__name__, "detail": str(exc)[:300]})
    if len(text) > MAX_TOOL_CHARS:
        text = text[:MAX_TOOL_CHARS] + ' … [truncated: ask for fewer results]"'
    return text


@beta_tool
def search_clinical_trials(query: str = "", intervention: str = "", condition: str = "",
                           sponsor: str = "", statuses: str = "", phases: str = "",
                           max_results: int = 10) -> str:
    """Search ClinicalTrials.gov (API v2) for registered studies.

    Returns NCT number, title, sponsor, status, why_stopped (the sponsor's stated reason
    for termination/suspension/withdrawal), phases, enrollment, key dates, whether
    results are posted, conditions and interventions.

    Args:
        query: Free-text search across all fields, e.g. a drug code or trial acronym.
        intervention: Drug or intervention name, e.g. "carbetocin" or "ACP-101".
        condition: Disease or condition, e.g. "Prader-Willi Syndrome".
        sponsor: Lead sponsor or collaborator name.
        statuses: Comma-separated overall statuses, e.g. "TERMINATED,COMPLETED,SUSPENDED,WITHDRAWN,ACTIVE_NOT_RECRUITING".
        phases: Comma-separated phases, e.g. "PHASE2,PHASE3".
        max_results: Number of studies to return (1-50).
    """
    return _wrap(lambda: sources.search_trials(query, intervention, condition, sponsor,
                                               statuses, phases, max_results))


@beta_tool
def get_clinical_trial(nct_id: str) -> str:
    """Get one ClinicalTrials.gov record in detail: design, arms and doses, eligibility,
    primary/secondary outcomes, why it stopped, linked publications (PMIDs), and posted
    results (outcome values, p-values, adverse-event counts) when available.

    Args:
        nct_id: The NCT number, e.g. "NCT06173531".
    """
    return _wrap(lambda: sources.get_trial(nct_id))


@beta_tool
def search_pubmed(query: str, max_results: int = 15, min_year: int = 0,
                  max_year: int = 0) -> str:
    """Search PubMed (peer-reviewed biomedical literature) and return titles, journals,
    dates, first authors, DOIs, publication types and a retraction flag. Supports
    PubMed syntax, e.g. 'carbetocin[tiab] AND "Prader-Willi Syndrome"[mh]' or
    'Randomized Controlled Trial[pt]'.

    Args:
        query: PubMed query string.
        max_results: Number of records (1-50).
        min_year: Earliest publication year, or 0 for no limit.
        max_year: Latest publication year, or 0 for no limit.
    """
    return _wrap(lambda: sources.search_pubmed(query, max_results, min_year or None,
                                               max_year or None))


@beta_tool
def get_pubmed_abstracts(pmids: str) -> str:
    """Fetch full abstracts and metadata for up to 20 PubMed IDs. Read the abstract
    before citing a paper for a specific finding.

    Args:
        pmids: Comma-separated PubMed IDs, e.g. "42486751,36633570".
    """
    return _wrap(lambda: sources.fetch_pubmed_abstracts(pmids.split(",")))


@beta_tool
def search_europe_pmc(query: str, max_results: int = 15, open_access_only: bool = False,
                      include_preprints: bool = False) -> str:
    """Search Europe PMC, which covers PubMed plus open-access full text (PMCID).
    Preprints are excluded unless include_preprints is true; if you use one, label it
    as not peer reviewed.

    Args:
        query: Europe PMC query, e.g. 'carbetocin AND "Prader-Willi"'.
        max_results: Number of records (1-50).
        open_access_only: Only return papers whose full text is open access.
        include_preprints: Include preprints (not peer reviewed).
    """
    return _wrap(lambda: sources.search_europe_pmc(query, max_results, open_access_only,
                                                   include_preprints))


@beta_tool
def get_full_text_sections(pmcid: str, sections: str = "discussion,limitations,results") -> str:
    """Read sections of an open-access paper's full text from Europe PMC (for example the
    Discussion and Limitations, where authors explain a negative result).

    Args:
        pmcid: The PMC ID, e.g. "PMC13183442".
        sections: Comma-separated words matched against section titles.
    """
    return _wrap(lambda: sources.get_europe_pmc_fulltext(pmcid, sections))


@beta_tool
def search_sciencedirect(query: str, max_results: int = 10) -> str:
    """Search Elsevier's ScienceDirect for journal articles (metadata and DOI). Look up
    the DOI in PubMed or Europe PMC to read the abstract before citing it.

    Args:
        query: Search terms, e.g. "carbetocin Prader-Willi hyperphagia".
        max_results: Number of records (1-25).
    """
    return _wrap(lambda: sources.search_sciencedirect(query, max_results))


def build_tools(use_web_search: bool = True) -> list:
    tools: list = [search_clinical_trials, get_clinical_trial, search_pubmed,
                   get_pubmed_abstracts, search_europe_pmc, get_full_text_sections]
    if sources.sciencedirect_available():
        tools.append(search_sciencedirect)
    if use_web_search:
        # Anthropic-hosted web search: used for press releases and regulatory news,
        # which usually explain a failure months before any paper does.
        tools.append({"type": "web_search_20260318", "name": "web_search", "max_uses": 8})
    return tools
