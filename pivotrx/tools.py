"""Tool definitions the agent can call. Each returns compact JSON text."""

from __future__ import annotations

import json
from typing import Any, Callable

import requests
from anthropic import beta_tool

from . import benchmarks, sources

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


# --------------------------------------------------------------------------- #
# Indication targeting: Open Targets and the published success-rate benchmarks
# --------------------------------------------------------------------------- #

@beta_tool
def search_opentargets(query: str, entity: str = "disease", max_results: int = 5) -> str:
    """Resolve a disease, target or drug name to its Open Targets identifier. Run this
    first in a targeting analysis: the other Open Targets tools need the identifier, not
    the name. Check the returned name and description really are what you meant.

    Args:
        query: The name to look up, e.g. "ulcerative colitis", "TYK2" or "upadacitinib".
        entity: "disease", "target" or "drug".
        max_results: Number of hits to return (1-25).
    """
    return _wrap(lambda: sources.search_opentargets(query, entity, max_results))


@beta_tool
def get_disease_profile(efo_id: str) -> str:
    """Open Targets' profile of a disease: preferred label, description, the therapeutic
    areas it belongs to, and how many narrower terms sit below it. Use the therapeutic
    areas to choose the therapeutic group for get_phase_success_rates.

    Args:
        efo_id: The disease identifier, e.g. "EFO_0000729" or "MONDO_0005101".
    """
    return _wrap(lambda: sources.get_disease_profile(efo_id))


@beta_tool
def get_disease_targets(efo_id: str, max_results: int = 25,
                        include_descendants: bool = True) -> str:
    """Targets associated with a disease, best-scoring first, each with its score broken
    down by evidence type. Read the genetic_association component for human genetic
    support, which is the evidence that most raises a programme's odds. Follow up with
    get_target_profile for tractability on any target you intend to discuss.

    Args:
        efo_id: The disease identifier, e.g. "EFO_0000729".
        max_results: Number of targets (1-100).
        include_descendants: Include evidence attached to narrower disease terms.
    """
    return _wrap(lambda: sources.get_disease_targets(efo_id, max_results, include_descendants))


@beta_tool
def get_target_profile(ensembl_id: str, max_diseases: int = 15) -> str:
    """One target in detail: tractability by modality (small molecule, antibody, PROTAC
    and so on), genetic constraint in human population data, and the diseases it is most
    strongly associated with. This is the tractability gate's primary evidence.

    Args:
        ensembl_id: The Ensembl gene identifier, e.g. "ENSG00000105397".
        max_diseases: Number of associated diseases (1-50).
    """
    return _wrap(lambda: sources.get_target_profile(ensembl_id, max_diseases))


@beta_tool
def get_disease_drugs(efo_id: str, max_results: int = 40) -> str:
    """Drugs and clinical candidates reported for a disease, most advanced first, with
    mechanism and target. Approved entries show what the indication is already treated
    with, which is the baseline unmet need is measured against; the rest are the
    competition. Confirm anything decision-critical against ClinicalTrials.gov.

    Args:
        efo_id: The disease identifier, e.g. "EFO_0000729".
        max_results: Number of unique drugs (1-200).
    """
    return _wrap(lambda: sources.get_disease_drugs(efo_id, max_results))


@beta_tool
def get_phase_success_rates(therapeutic_group: str = "overall", orphan: bool = False,
                            include_biomarker: bool = True) -> str:
    """Published phase-transition probabilities for a therapeutic group, from one
    peer-reviewed study of 406,038 trial records (2000-2015). Returns the rates with
    their standard errors, the citation, and the caveats that must be reported with them.
    These are historical base rates for a group, never a prediction for one programme.
    Never state a probability of success that this tool did not return.

    Args:
        therapeutic_group: One of oncology, metabolic, cardiovascular, cns, autoimmune,
            genitourinary, infectious, ophthalmology, vaccines, overall.
        orphan: Use the rare-disease table instead of the all-indications table.
        include_biomarker: Also return success rates with and without biomarker-based
            patient selection, which is relevant when the indication can be enriched.
    """
    return _wrap(lambda: benchmarks.phase_success_rates(therapeutic_group, orphan,
                                                        include_biomarker))


@beta_tool
def search_fda_approvals(query: str, max_results: int = 5) -> str:
    """Search Drugs@FDA (openFDA) for the US regulatory record of a drug, ingredient or
    sponsor: application number, products, marketing status, the approval history with
    dates and review priority, and links to the FDA's own letters and reviews.

    Use it to establish what is actually approved and when, rather than inferring approval
    from a press release. It holds approvals only: a complete response letter, a rejection,
    an advisory committee outcome or a withdrawal before approval is not in this dataset,
    so finding nothing here does not mean a drug was refused.

    Args:
        query: Brand name, generic name, active ingredient or sponsor, e.g. "glofitamab"
            or "Genentech".
        max_results: Number of applications to return (1-20).
    """
    return _wrap(lambda: sources.search_fda_approvals(query, max_results))


@beta_tool
def get_fda_label(name: str, max_results: int = 2) -> str:
    """Get the current approved US label for a drug (openFDA): what it is approved to
    treat, in the FDA's own words, plus any boxed warning, the mechanism class and the
    application number.

    This is the hard evidence for what existing treatment already covers, which is where
    an unmet-need claim has to start.

    Args:
        name: Brand or generic name, e.g. "Columvi" or "glofitamab".
        max_results: Number of label documents to return (1-5).
    """
    return _wrap(lambda: sources.get_fda_label(name, max_results))


@beta_tool
def search_regulatory_news(query: str, feeds: str = "", max_results: int = 10) -> str:
    """Search the FDA's and EMA's own news feeds for announcements about a drug, sponsor
    or mechanism: approvals, safety alerts, EU opinions and withdrawn applications.

    These are regulator statements, to be labelled as such with their date, not
    peer-reviewed evidence. The feeds carry only recent items, and the answer says how far
    back each one reached, so no match here is not evidence that nothing happened. For an
    older decision, use web search.

    Args:
        query: Drug name, sponsor or mechanism. Words of 3 letters or more are matched
            against each item's title and summary.
        feeds: Optional comma-separated feeds to search. Any of: fda_press, fda_drugs,
            fda_biologics, fda_safety, ema_news, ema_medicines, ema_withdrawn. Empty
            searches all of them.
        max_results: Number of matching announcements to return (1-25).
    """
    chosen = [f.strip() for f in feeds.split(",") if f.strip()] or None
    return _wrap(lambda: sources.search_regulatory_news(query, chosen, max_results))


# Regulatory evidence belongs in both modes: in failure analysis it says what the agency
# did and when, and in targeting it says what is already approved for the indication.
REGULATORY_TOOLS = [search_fda_approvals, get_fda_label, search_regulatory_news]

FAILURE_TOOLS = [search_clinical_trials, get_clinical_trial, search_pubmed,
                 get_pubmed_abstracts, search_europe_pmc, get_full_text_sections,
                 *REGULATORY_TOOLS]
TARGETING_TOOLS = [search_opentargets, get_disease_profile, get_disease_targets,
                   get_target_profile, get_disease_drugs, get_phase_success_rates,
                   search_clinical_trials, get_clinical_trial, search_pubmed,
                   get_pubmed_abstracts, search_europe_pmc, get_full_text_sections,
                   *REGULATORY_TOOLS]

# Web searches one run may make. Regulatory decisions and competitor announcements are
# often only in news, and the older ones are past the end of the regulators' feeds, so
# this is the budget for reaching them.
WEB_SEARCH_USES = 14


def build_tools(use_web_search: bool = True, mode: str = "failure") -> list:
    """The tools one run can call. mode is "failure" (why a drug failed) or
    "targeting" (where to develop), which adds the Open Targets and benchmark tools."""
    tools: list = list(TARGETING_TOOLS if mode == "targeting" else FAILURE_TOOLS)
    if sources.sciencedirect_available():
        tools.append(search_sciencedirect)
    if use_web_search:
        # Anthropic-hosted web search: press releases, regulatory news and competitor
        # announcements, which usually explain a failure months before any paper does.
        tools.append({"type": "web_search_20260318", "name": "web_search",
                      "max_uses": WEB_SEARCH_USES})
    return tools
