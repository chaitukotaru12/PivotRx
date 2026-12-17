"""Data-source clients: ClinicalTrials.gov, PubMed, Europe PMC and (optional) ScienceDirect.

Each function returns plain Python data. Everything the agent retrieves is recorded
in a CitationRegistry so the final report can be checked: an identifier (PMID,
NCT number or DOI) that was never retrieved is flagged instead of trusted.
"""

from __future__ import annotations

import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

import requests

USER_AGENT = "pivotrx/0.1"
TIMEOUT = 30

CTGOV_BASE = "https://clinicaltrials.gov/api/v2"
EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EUROPEPMC_BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
ELSEVIER_SEARCH = "https://api.elsevier.com/content/search/sciencedirect"


# --------------------------------------------------------------------------- #
# Citation registry
# --------------------------------------------------------------------------- #

DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s\"<>\)\]]+", re.IGNORECASE)
NCT_RE = re.compile(r"\bNCT\d{8}\b", re.IGNORECASE)
PMID_RE = re.compile(r"\bPMID[:\s]*?(\d{5,9})\b", re.IGNORECASE)


def _norm_doi(doi: str) -> str:
    return doi.strip().rstrip(".,;").lower()


@dataclass
class CitationRegistry:
    """Remembers every PMID, NCT number and DOI the tools actually returned."""

    pmids: dict[str, str] = field(default_factory=dict)
    ncts: dict[str, str] = field(default_factory=dict)
    dois: dict[str, str] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, *, pmid: str | None = None, nct: str | None = None,
            doi: str | None = None, title: str = "") -> None:
        with self._lock:
            if pmid:
                self.pmids[str(pmid)] = title
            if nct:
                self.ncts[nct.upper()] = title
            if doi:
                self.dois[_norm_doi(doi)] = title

    def clear(self) -> None:
        """Forget everything (called at the start of each run)."""
        with self._lock:
            self.pmids.clear()
            self.ncts.clear()
            self.dois.clear()

    def unverified(self, text: str) -> dict[str, list[str]]:
        """Identifiers that appear in `text` but were never retrieved."""
        bad_pmids = sorted({p for p in PMID_RE.findall(text) if p not in self.pmids})
        bad_ncts = sorted({n.upper() for n in NCT_RE.findall(text) if n.upper() not in self.ncts})
        bad_dois = sorted({_norm_doi(d) for d in DOI_RE.findall(text)
                           if _norm_doi(d) not in self.dois})
        return {"PMID": bad_pmids, "NCT": bad_ncts, "DOI": bad_dois}

    def summary(self) -> str:
        return (f"{len(self.ncts)} trials, {len(self.pmids)} PubMed records, "
                f"{len(self.dois)} DOIs retrieved")


REGISTRY = CitationRegistry()


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_last_ncbi_call = [0.0]
_ncbi_lock = threading.Lock()


def _get(url: str, params: dict | None = None, headers: dict | None = None,
         retries: int = 3) -> requests.Response:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = _session.get(url, params=params, headers=headers, timeout=TIMEOUT)
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:  # network errors
            last_exc = exc
            time.sleep(1.5 * (attempt + 1))
    if last_exc:
        raise last_exc
    resp.raise_for_status()
    return resp


def _ncbi_params(extra: dict) -> dict:
    """NCBI asks for tool/email and allows 3 req/s (10 with an API key)."""
    params = {"tool": "pivotrx", **extra}
    if os.getenv("NCBI_EMAIL"):
        params["email"] = os.environ["NCBI_EMAIL"]
    if os.getenv("NCBI_API_KEY"):
        params["api_key"] = os.environ["NCBI_API_KEY"]
    gap = 0.11 if os.getenv("NCBI_API_KEY") else 0.35
    with _ncbi_lock:
        wait = _last_ncbi_call[0] + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_ncbi_call[0] = time.monotonic()
    return params


def _clip(text: str | None, limit: int) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


# --------------------------------------------------------------------------- #
# ClinicalTrials.gov (API v2)
# --------------------------------------------------------------------------- #

def _study_summary(study: dict) -> dict:
    ps = study.get("protocolSection", {})
    ident = ps.get("identificationModule", {})
    status = ps.get("statusModule", {})
    design = ps.get("designModule", {})
    sponsor = ps.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    arms = ps.get("armsInterventionsModule", {})
    conds = ps.get("conditionsModule", {})
    nct = ident.get("nctId", "")
    title = ident.get("briefTitle", "")
    REGISTRY.add(nct=nct, title=title)
    return {
        "nct_id": nct,
        "title": title,
        "acronym": ident.get("acronym"),
        "sponsor": sponsor.get("name"),
        "overall_status": status.get("overallStatus"),
        "why_stopped": status.get("whyStopped"),
        "phases": design.get("phases", []),
        "enrollment": design.get("enrollmentInfo", {}).get("count"),
        "start_date": status.get("startDateStruct", {}).get("date"),
        "primary_completion_date": status.get("primaryCompletionDateStruct", {}).get("date"),
        "completion_date": status.get("completionDateStruct", {}).get("date"),
        "last_update": status.get("lastUpdatePostDateStruct", {}).get("date"),
        "has_results": study.get("hasResults", False),
        "conditions": conds.get("conditions", []),
        "interventions": [i.get("name") for i in arms.get("interventions", [])],
    }


def search_trials(query: str = "", intervention: str = "", condition: str = "",
                  sponsor: str = "", statuses: str = "", phases: str = "",
                  max_results: int = 10) -> dict:
    params: dict[str, Any] = {"format": "json", "pageSize": max(1, min(max_results, 50)),
                              "countTotal": "true"}
    if query:
        params["query.term"] = query
    if intervention:
        params["query.intr"] = intervention
    if condition:
        params["query.cond"] = condition
    if sponsor:
        params["query.spons"] = sponsor
    if statuses:
        params["filter.overallStatus"] = ",".join(s.strip().upper() for s in statuses.split(",") if s.strip())
    if phases:
        wanted = [p.strip().upper().replace(" ", "") for p in phases.split(",") if p.strip()]
        params["filter.advanced"] = "AREA[Phase](" + " OR ".join(wanted) + ")"
    data = _get(f"{CTGOV_BASE}/studies", params=params).json()
    return {"total": data.get("totalCount"),
            "studies": [_study_summary(s) for s in data.get("studies", [])]}


def _outcome_results(results: dict, limit: int = 4) -> list[dict]:
    out = []
    for om in results.get("outcomeMeasuresModule", {}).get("outcomeMeasures", [])[:limit]:
        groups = {g.get("id"): g.get("title") for g in om.get("groups", [])}
        measurements = []
        for cls in om.get("classes", [])[:3]:
            for cat in cls.get("categories", [])[:3]:
                for m in cat.get("measurements", []):
                    measurements.append({
                        "group": groups.get(m.get("groupId"), m.get("groupId")),
                        "value": m.get("value"),
                        "spread": m.get("spread"),
                        "lower": m.get("lowerLimit"),
                        "upper": m.get("upperLimit"),
                    })
        analyses = [{
            "groups": [groups.get(g, g) for g in a.get("groupIds", [])],
            "p_value": a.get("pValue"),
            "method": a.get("statisticalMethod"),
            "param": a.get("paramType"),
            "estimate": a.get("paramValue"),
            "ci": [a.get("ciLowerLimit"), a.get("ciUpperLimit")],
        } for a in om.get("analyses", [])[:3]]
        out.append({"type": om.get("type"), "title": om.get("title"),
                    "time_frame": om.get("timeFrame"), "unit": om.get("unitOfMeasure"),
                    "param_type": om.get("paramType"),
                    "measurements": measurements[:12], "analyses": analyses})
    return out


def get_trial(nct_id: str) -> dict:
    nct_id = nct_id.strip().upper()
    study = _get(f"{CTGOV_BASE}/studies/{nct_id}", params={"format": "json"}).json()
    summary = _study_summary(study)
    ps = study.get("protocolSection", {})
    design = ps.get("designModule", {})
    info = design.get("designInfo", {})
    arms = ps.get("armsInterventionsModule", {})
    outcomes = ps.get("outcomesModule", {})
    elig = ps.get("eligibilityModule", {})
    refs = ps.get("referencesModule", {}).get("references", [])
    for r in refs:
        if r.get("pmid"):
            REGISTRY.add(pmid=r["pmid"], title=_clip(r.get("citation"), 200))
    detail = {
        **summary,
        "official_title": ps.get("identificationModule", {}).get("officialTitle"),
        "brief_summary": _clip(ps.get("descriptionModule", {}).get("briefSummary"), 1500),
        "design": {
            "allocation": info.get("allocation"),
            "model": info.get("interventionModel"),
            "masking": info.get("maskingInfo", {}).get("masking"),
            "primary_purpose": info.get("primaryPurpose"),
        },
        "arms": [{"label": a.get("label"), "type": a.get("type"),
                  "description": _clip(a.get("description"), 300)}
                 for a in arms.get("armGroups", [])],
        "interventions": [{"name": i.get("name"), "type": i.get("type"),
                           "description": _clip(i.get("description"), 300)}
                          for i in arms.get("interventions", [])],
        "primary_outcomes": [{"measure": o.get("measure"), "time_frame": o.get("timeFrame")}
                             for o in outcomes.get("primaryOutcomes", [])],
        "secondary_outcomes": [{"measure": o.get("measure"), "time_frame": o.get("timeFrame")}
                               for o in outcomes.get("secondaryOutcomes", [])[:10]],
        "eligibility": {
            "min_age": elig.get("minimumAge"), "max_age": elig.get("maximumAge"),
            "sex": elig.get("sex"),
            "criteria": _clip(elig.get("eligibilityCriteria"), 2500),
        },
        "linked_publications": [{"pmid": r.get("pmid"), "type": r.get("type"),
                                 "citation": _clip(r.get("citation"), 300)} for r in refs[:10]],
    }
    if study.get("hasResults"):
        res = study.get("resultsSection", {})
        flow = res.get("participantFlowModule", {})
        ae = res.get("adverseEventsModule", {})
        detail["results"] = {
            "outcomes": _outcome_results(res),
            "participant_flow_groups": [g.get("title") for g in flow.get("groups", [])],
            "adverse_event_groups": [{
                "group": g.get("title"),
                "serious_affected": g.get("seriousNumAffected"),
                "serious_at_risk": g.get("seriousNumAtRisk"),
                "deaths": g.get("deathsNumAffected"),
            } for g in ae.get("eventGroups", [])],
        }
    return detail


# --------------------------------------------------------------------------- #
# PubMed (NCBI E-utilities)
# --------------------------------------------------------------------------- #

def search_pubmed(query: str, max_results: int = 15, min_year: int | None = None,
                  max_year: int | None = None) -> dict:
    params = {"db": "pubmed", "term": query, "retmode": "json",
              "retmax": max(1, min(max_results, 50)), "sort": "relevance"}
    if min_year or max_year:
        params.update({"datetype": "pdat", "mindate": str(min_year or 1900),
                       "maxdate": str(max_year or 3000)})
    found = _get(f"{EUTILS_BASE}/esearch.fcgi", params=_ncbi_params(params)).json()
    ids = found.get("esearchresult", {}).get("idlist", [])
    total = found.get("esearchresult", {}).get("count")
    if not ids:
        return {"total": total, "articles": []}
    summ = _get(f"{EUTILS_BASE}/esummary.fcgi",
                params=_ncbi_params({"db": "pubmed", "id": ",".join(ids), "retmode": "json"})).json()
    result = summ.get("result", {})
    articles = []
    for pmid in ids:
        rec = result.get(pmid, {})
        doi = next((a.get("value") for a in rec.get("articleids", [])
                    if a.get("idtype") == "doi"), None)
        pubtypes = rec.get("pubtype", [])
        REGISTRY.add(pmid=pmid, doi=doi, title=rec.get("title", ""))
        articles.append({
            "pmid": pmid,
            "title": rec.get("title"),
            "journal": rec.get("fulljournalname") or rec.get("source"),
            "pub_date": rec.get("pubdate"),
            "first_authors": [a.get("name") for a in rec.get("authors", [])[:3]],
            "doi": doi,
            "publication_types": pubtypes,
            "retracted": any("retract" in p.lower() for p in pubtypes),
        })
    return {"total": total, "articles": articles}


def _text(el: ET.Element | None) -> str:
    return "".join(el.itertext()).strip() if el is not None else ""


def fetch_pubmed_abstracts(pmids: list[str]) -> list[dict]:
    pmids = [p.strip() for p in pmids if p.strip()][:20]
    if not pmids:
        return []
    xml = _get(f"{EUTILS_BASE}/efetch.fcgi",
               params=_ncbi_params({"db": "pubmed", "id": ",".join(pmids),
                                    "retmode": "xml"})).text
    root = ET.fromstring(xml)
    out = []
    for art in root.iter("PubmedArticle"):
        pmid = _text(art.find(".//MedlineCitation/PMID"))
        title = _text(art.find(".//ArticleTitle"))
        parts = []
        for ab in art.findall(".//Abstract/AbstractText"):
            label = ab.get("Label")
            parts.append(f"{label}: {_text(ab)}" if label else _text(ab))
        doi = None
        for aid in art.findall(".//PubmedData/ArticleIdList/ArticleId"):
            if aid.get("IdType") == "doi":
                doi = _text(aid)
        pmc = next((_text(a) for a in art.findall(".//PubmedData/ArticleIdList/ArticleId")
                    if a.get("IdType") == "pmc"), None)
        pubtypes = [_text(p) for p in art.findall(".//PublicationTypeList/PublicationType")]
        year = _text(art.find(".//JournalIssue/PubDate/Year")) or _text(
            art.find(".//JournalIssue/PubDate/MedlineDate"))
        authors = []
        for a in art.findall(".//AuthorList/Author")[:3]:
            last, init = _text(a.find("LastName")), _text(a.find("Initials"))
            if last:
                authors.append(f"{last} {init}".strip())
        REGISTRY.add(pmid=pmid, doi=doi, title=title)
        out.append({
            "pmid": pmid, "pmcid": pmc, "doi": doi, "title": title,
            "journal": _text(art.find(".//Journal/Title")), "year": year,
            "first_authors": authors, "publication_types": pubtypes,
            "retracted": any("retract" in p.lower() for p in pubtypes),
            "abstract": _clip(" ".join(parts), 4000),
        })
    return out


# --------------------------------------------------------------------------- #
# Europe PMC (open-access full text)
# --------------------------------------------------------------------------- #

def search_europe_pmc(query: str, max_results: int = 15, open_access_only: bool = False,
                      include_preprints: bool = False) -> dict:
    q = query
    if open_access_only:
        q += " AND OPEN_ACCESS:y"
    if not include_preprints:
        q += " NOT SRC:PPR"
    data = _get(f"{EUROPEPMC_BASE}/search",
                params={"query": q, "format": "json", "resultType": "core",
                        "pageSize": max(1, min(max_results, 50))}).json()
    items = []
    for r in data.get("resultList", {}).get("result", []):
        REGISTRY.add(pmid=r.get("pmid"), doi=r.get("doi"), title=r.get("title", ""))
        items.append({
            "pmid": r.get("pmid"), "pmcid": r.get("pmcid"), "doi": r.get("doi"),
            "title": r.get("title"), "journal": r.get("journalTitle"),
            "year": r.get("pubYear"), "source": r.get("source"),
            "open_access": r.get("isOpenAccess") == "Y",
            "cited_by": r.get("citedByCount"),
            "is_preprint": r.get("source") == "PPR",
            "abstract": _clip(r.get("abstractText"), 1500),
        })
    return {"total": data.get("hitCount"), "articles": items}


SECTION_HINTS = ("discussion", "limitation", "result", "conclusion", "safety", "method")


def get_europe_pmc_fulltext(pmcid: str, sections: str = "discussion,limitations,results",
                            max_chars: int = 12000) -> dict:
    pmcid = pmcid.strip().upper()
    if not pmcid.startswith("PMC"):
        pmcid = "PMC" + pmcid
    xml = _get(f"{EUROPEPMC_BASE}/{pmcid}/fullTextXML").text
    root = ET.fromstring(xml)
    wanted = [s.strip().lower() for s in sections.split(",") if s.strip()] or list(SECTION_HINTS)
    title = _text(root.find(".//article-meta//article-title"))
    doi = next((_text(a) for a in root.findall(".//article-meta/article-id")
                if a.get("pub-id-type") == "doi"), None)
    pmid = next((_text(a) for a in root.findall(".//article-meta/article-id")
                 if a.get("pub-id-type") == "pmid"), None)
    REGISTRY.add(pmid=pmid, doi=doi, title=title)
    found, used = [], 0
    for sec in root.iter("sec"):
        sec_title = _text(sec.find("title"))
        if not any(w in sec_title.lower() for w in wanted):
            continue
        body = " ".join(_text(p) for p in sec.findall(".//p"))
        chunk = _clip(body, max_chars - used)
        if not chunk:
            continue
        found.append({"section": sec_title, "text": chunk})
        used += len(chunk)
        if used >= max_chars:
            break
    return {"pmcid": pmcid, "pmid": pmid, "doi": doi, "title": title, "sections": found}


# --------------------------------------------------------------------------- #
# ScienceDirect (Elsevier) — optional, needs ELSEVIER_API_KEY
# --------------------------------------------------------------------------- #

def sciencedirect_available() -> bool:
    return bool(os.getenv("ELSEVIER_API_KEY"))


def search_sciencedirect(query: str, max_results: int = 10) -> dict:
    key = os.getenv("ELSEVIER_API_KEY")
    if not key:
        return {"error": "ScienceDirect search needs ELSEVIER_API_KEY (free key from "
                         "https://dev.elsevier.com). Use PubMed / Europe PMC instead."}
    headers = {"X-ELS-APIKey": key, "Accept": "application/json"}
    if os.getenv("ELSEVIER_INSTTOKEN"):
        headers["X-ELS-Insttoken"] = os.environ["ELSEVIER_INSTTOKEN"]
    data = _get(ELSEVIER_SEARCH, params={"query": query, "count": max(1, min(max_results, 25))},
                headers=headers).json()
    entries = data.get("search-results", {}).get("entry", [])
    items = []
    for e in entries:
        if "error" in e:
            continue
        doi = e.get("prism:doi")
        REGISTRY.add(doi=doi, title=e.get("dc:title", ""))
        items.append({
            "title": e.get("dc:title"), "doi": doi,
            "journal": e.get("prism:publicationName"),
            "date": e.get("prism:coverDate"),
            "first_author": e.get("dc:creator"),
            "open_access": e.get("openaccess") in (True, "1", "true"),
            "note": "ScienceDirect search returns metadata only. Look the DOI up in "
                    "PubMed or Europe PMC for the abstract.",
        })
    return {"total": data.get("search-results", {}).get("opensearch:totalResults"),
            "articles": items}
