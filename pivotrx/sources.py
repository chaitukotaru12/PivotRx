"""Data-source clients: ClinicalTrials.gov, PubMed, Europe PMC, Open Targets,
openFDA, the FDA and EMA news feeds, and (optional) ScienceDirect.

Each function returns plain Python data. Everything the agent retrieves is recorded
in a CitationRegistry so the final report can be checked: an identifier (PMID,
NCT number, DOI, Ensembl gene, ontology term, ChEMBL id or FDA application number)
that was never retrieved is flagged instead of trusted.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from typing import Any

import requests

USER_AGENT = "pivotrx/0.1"
TIMEOUT = 30

CTGOV_BASE = "https://clinicaltrials.gov/api/v2"
EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EUROPEPMC_BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
ELSEVIER_SEARCH = "https://api.elsevier.com/content/search/sciencedirect"
OPENTARGETS_GRAPHQL = "https://api.platform.opentargets.org/api/v4/graphql"
OPENFDA_BASE = "https://api.fda.gov"

# Regulator news feeds. Addresses taken from the FDA's "Subscribe to Podcasts and News
# Feeds" page and the EMA's "RSS feeds" page. A feed carries only recent items, so each
# result says how far back the feed being searched actually reaches.
REG_FEEDS: dict[str, tuple[str, str]] = {
    "fda_press": ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds"
                  "/press-releases/rss.xml", "FDA press releases"),
    "fda_drugs": ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds"
                  "/drugs/rss.xml", "FDA, what's new in drugs"),
    "fda_biologics": ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds"
                      "/biologics/rss.xml",
                      "FDA, what's new in vaccines, blood and biologics"),
    "fda_safety": ("https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds"
                   "/medwatch/rss.xml", "FDA MedWatch safety alerts"),
    "ema_news": ("https://www.ema.europa.eu/en/news.xml", "EMA news and press releases"),
    "ema_medicines": ("https://www.ema.europa.eu/en/human-medicine-new.xml",
                      "EMA human medicines: EPARs and summaries of opinion"),
    "ema_withdrawn": ("https://www.ema.europa.eu/en/withdrawn-applications.xml",
                      "EMA withdrawn applications"),
}


# --------------------------------------------------------------------------- #
# Citation registry
# --------------------------------------------------------------------------- #

DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s\"<>\)\]]+", re.IGNORECASE)
NCT_RE = re.compile(r"\bNCT\d{8}\b", re.IGNORECASE)
PMID_RE = re.compile(r"\bPMID[:\s]*?(\d{5,9})\b", re.IGNORECASE)
# Open Targets identifiers: Ensembl genes, EFO-family disease terms and ChEMBL drugs.
GENE_RE = re.compile(r"\bENSG\d{11}\b", re.IGNORECASE)
TERM_RE = re.compile(r"\b(?:EFO|MONDO|HP|DOID|Orphanet|OTAR|NCIT|GO)[_:]\d+\b", re.IGNORECASE)
CHEMBL_RE = re.compile(r"\bCHEMBL\d+\b", re.IGNORECASE)
# FDA application numbers, as openFDA writes them (BLA125514) and as people write them
# (BLA 125514, NDA-021436).
FDAAPP_RE = re.compile(r"\b(?:NDA|ANDA|BLA)[-\s]?\d{6}\b", re.IGNORECASE)


def _norm_doi(doi: str) -> str:
    return doi.strip().rstrip(".,;").lower()


def _norm_app(app: str) -> str:
    """BLA 125514, BLA-125514 and BLA125514 are the same application."""
    return re.sub(r"[-\s]", "", app).strip().upper()


def _norm_term(term: str) -> str:
    """EFO_0000400 and EFO:0000400 are the same term."""
    return term.strip().replace(":", "_").upper()


@dataclass
class CitationRegistry:
    """Remembers every identifier the tools actually returned."""

    pmids: dict[str, str] = field(default_factory=dict)
    ncts: dict[str, str] = field(default_factory=dict)
    dois: dict[str, str] = field(default_factory=dict)
    genes: dict[str, str] = field(default_factory=dict)    # Ensembl gene ids
    terms: dict[str, str] = field(default_factory=dict)    # EFO/MONDO/HP disease terms
    drugs: dict[str, str] = field(default_factory=dict)    # ChEMBL ids
    apps: dict[str, str] = field(default_factory=dict)     # FDA application numbers
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, *, pmid: str | None = None, nct: str | None = None,
            doi: str | None = None, gene: str | None = None, term: str | None = None,
            drug: str | None = None, app: str | None = None, title: str = "") -> None:
        with self._lock:
            if pmid:
                self.pmids[str(pmid)] = title
            if nct:
                self.ncts[nct.upper()] = title
            if doi:
                self.dois[_norm_doi(doi)] = title
            if gene:
                self.genes[gene.strip().upper()] = title
            if term:
                self.terms[_norm_term(term)] = title
            if drug:
                self.drugs[drug.strip().upper()] = title
            if app:
                self.apps[_norm_app(app)] = title

    def clear(self) -> None:
        """Forget everything (called at the start of each run)."""
        with self._lock:
            for store in (self.pmids, self.ncts, self.dois,
                          self.genes, self.terms, self.drugs, self.apps):
                store.clear()

    def unverified(self, text: str) -> dict[str, list[str]]:
        """Identifiers that appear in `text` but were never retrieved."""
        return {
            "PMID": sorted({p for p in PMID_RE.findall(text) if p not in self.pmids}),
            "NCT": sorted({n.upper() for n in NCT_RE.findall(text)
                           if n.upper() not in self.ncts}),
            "DOI": sorted({_norm_doi(d) for d in DOI_RE.findall(text)
                           if _norm_doi(d) not in self.dois}),
            "gene": sorted({g.upper() for g in GENE_RE.findall(text)
                            if g.upper() not in self.genes}),
            "disease term": sorted({_norm_term(t) for t in TERM_RE.findall(text)
                                    if _norm_term(t) not in self.terms}),
            "ChEMBL": sorted({c.upper() for c in CHEMBL_RE.findall(text)
                              if c.upper() not in self.drugs}),
            "FDA application": sorted({_norm_app(a) for a in FDAAPP_RE.findall(text)
                                       if _norm_app(a) not in self.apps}),
        }

    def summary(self) -> str:
        parts = [f"{len(self.ncts)} trials", f"{len(self.pmids)} PubMed records",
                 f"{len(self.dois)} DOIs"]
        if self.genes:
            parts.append(f"{len(self.genes)} targets")
        if self.terms:
            parts.append(f"{len(self.terms)} disease terms")
        if self.drugs:
            parts.append(f"{len(self.drugs)} drugs")
        if self.apps:
            parts.append(f"{len(self.apps)} FDA applications")
        return ", ".join(parts) + " retrieved"


REGISTRY = CitationRegistry()


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT
_last_ncbi_call = [0.0]
_ncbi_lock = threading.Lock()


def _get(url: str, params: dict | None = None, headers: dict | None = None,
         retries: int = 3, allow_status: tuple[int, ...] = ()) -> requests.Response:
    """GET with retries. A status in allow_status is returned rather than raised, for
    APIs that answer a no-match search with an error code (openFDA answers 404)."""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = _session.get(url, params=params, headers=headers, timeout=TIMEOUT)
            if resp.status_code in allow_status:
                return resp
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


def _post(url: str, payload: dict, headers: dict | None = None,
          retries: int = 3) -> requests.Response:
    last_exc: Exception | None = None
    resp = None
    for attempt in range(retries):
        try:
            resp = _session.post(url, json=payload, headers=headers, timeout=TIMEOUT)
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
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
# Open Targets Platform (GraphQL, no API key)
#
# Used by the indication-targeting mode for genetic evidence, tractability and the
# drugs already in development. Field names here follow the Platform's published
# schema: association rows carry datatypeScores/datasourceScores of ScoredComponent
# (id, score), and the drugs on a disease come from drugAndClinicalCandidates, which
# replaced the older knownDrugs field and takes no pagination argument.
# --------------------------------------------------------------------------- #

def _graphql(query: str, variables: dict) -> dict:
    """Run one Open Targets query. GraphQL answers 200 with an `errors` list, so the
    errors are raised here rather than passed off as a result."""
    payload = {"query": query, "variables": variables}
    data = _post(OPENTARGETS_GRAPHQL, payload,
                 headers={"Accept": "application/json"}).json()
    if data.get("errors"):
        messages = "; ".join(_clip(e.get("message"), 200) for e in data["errors"][:3])
        raise ValueError(f"Open Targets rejected the query: {messages}")
    return data.get("data") or {}


SEARCH_QUERY = """
query Lookup($q: String!, $entities: [String!], $page: Pagination!) {
  search(queryString: $q, entityNames: $entities, page: $page) {
    total
    hits { id entity name description }
  }
}"""


def search_opentargets(query: str, entity: str = "disease", max_results: int = 5) -> dict:
    """Resolve a name to an Open Targets identifier: an EFO-family term for a disease,
    an Ensembl gene for a target, a ChEMBL id for a drug."""
    entity = (entity or "disease").strip().lower()
    if entity not in ("disease", "target", "drug"):
        return {"error": f"entity must be disease, target or drug, not {entity!r}"}
    data = _graphql(SEARCH_QUERY, {"q": query, "entities": [entity],
                                   "page": {"index": 0, "size": max(1, min(max_results, 25))}})
    result = data.get("search") or {}
    hits = []
    for hit in result.get("hits", []):
        ident, kind = hit.get("id", ""), hit.get("entity")
        if kind == "target":
            REGISTRY.add(gene=ident, title=hit.get("name", ""))
        elif kind == "drug":
            REGISTRY.add(drug=ident, title=hit.get("name", ""))
        else:
            REGISTRY.add(term=ident, title=hit.get("name", ""))
        hits.append({"id": ident, "entity": kind, "name": hit.get("name"),
                     "description": _clip(hit.get("description"), 400)})
    return {"total": result.get("total"), "hits": hits,
            "note": "Check the name and description match the indication you meant before "
                    "using an id: Open Targets search is fuzzy."}


DISEASE_QUERY = """
query DiseaseProfile($efoId: String!) {
  disease(efoId: $efoId) {
    id
    name
    description
    therapeuticAreas { id name }
    descendants
  }
}"""


def get_disease_profile(efo_id: str) -> dict:
    """One disease or phenotype: its preferred label, description, therapeutic areas and
    how many narrower terms sit below it in EFO."""
    efo_id = _norm_term(efo_id)
    disease = (_graphql(DISEASE_QUERY, {"efoId": efo_id}) or {}).get("disease")
    if not disease:
        return {"error": f"Open Targets has no disease {efo_id!r}",
                "note": "Resolve the name with search_opentargets first."}
    REGISTRY.add(term=disease.get("id"), title=disease.get("name", ""))
    areas = []
    for area in disease.get("therapeuticAreas") or []:
        REGISTRY.add(term=area.get("id"), title=area.get("name", ""))
        areas.append({"id": area.get("id"), "name": area.get("name")})
    descendants = disease.get("descendants") or []
    return {
        "id": disease.get("id"),
        "name": disease.get("name"),
        "description": _clip(disease.get("description"), 1500),
        "therapeutic_areas": areas,
        "narrower_terms": len(descendants),
        "narrower_term_sample": descendants[:15],
    }


DISEASE_TARGETS_QUERY = """
query DiseaseTargets($efoId: String!, $page: Pagination!, $indirect: Boolean!) {
  disease(efoId: $efoId) {
    id
    name
    associatedTargets(page: $page, enableIndirect: $indirect) {
      count
      rows {
        score
        target { id approvedSymbol approvedName biotype }
        datatypeScores { id score }
      }
    }
  }
}"""


def get_disease_targets(efo_id: str, max_results: int = 25,
                        include_descendants: bool = True) -> dict:
    """Targets associated with a disease, best-scoring first, with the score broken down
    by evidence type (genetic_association, known_drug, literature, animal_model and so on).
    The genetic_association component is the one that speaks to human genetic support."""
    efo_id = _norm_term(efo_id)
    data = _graphql(DISEASE_TARGETS_QUERY, {
        "efoId": efo_id,
        "page": {"index": 0, "size": max(1, min(max_results, 100))},
        "indirect": bool(include_descendants)})
    disease = data.get("disease")
    if not disease:
        return {"error": f"Open Targets has no disease {efo_id!r}"}
    REGISTRY.add(term=disease.get("id"), title=disease.get("name", ""))
    assoc = disease.get("associatedTargets") or {}
    rows = []
    for row in assoc.get("rows", []):
        target = row.get("target") or {}
        REGISTRY.add(gene=target.get("id"), title=target.get("approvedSymbol", ""))
        rows.append({
            "ensembl_id": target.get("id"),
            "symbol": target.get("approvedSymbol"),
            "name": target.get("approvedName"),
            "biotype": target.get("biotype"),
            "overall_score": row.get("score"),
            "evidence_scores": {s.get("id"): s.get("score")
                                for s in row.get("datatypeScores") or []},
        })
    return {
        "disease": {"id": disease.get("id"), "name": disease.get("name")},
        "total_associated_targets": assoc.get("count"),
        "includes_narrower_terms": bool(include_descendants),
        "targets": rows,
        "note": "Scores are Open Targets' own weighted aggregation of evidence, from 0 to 1. "
                "A high score means plenty of evidence of a link, not that modulating the "
                "target treats the disease, and not that a drug against it is tractable.",
    }


TARGET_QUERY = """
query TargetProfile($ensemblId: String!, $page: Pagination!) {
  target(ensemblId: $ensemblId) {
    id
    approvedSymbol
    approvedName
    biotype
    tractability { label modality value }
    geneticConstraint { constraintType score oe oeLower oeUpper }
    associatedDiseases(page: $page) {
      count
      rows {
        score
        disease { id name }
        datatypeScores { id score }
      }
    }
  }
}"""


def get_target_profile(ensembl_id: str, max_diseases: int = 15) -> dict:
    """One target: what modalities it looks tractable for, how constrained the gene is in
    human population data, and the diseases it is most strongly associated with."""
    ensembl_id = ensembl_id.strip().upper()
    data = _graphql(TARGET_QUERY, {"ensemblId": ensembl_id,
                                   "page": {"index": 0, "size": max(1, min(max_diseases, 50))}})
    target = data.get("target")
    if not target:
        return {"error": f"Open Targets has no target {ensembl_id!r}",
                "note": "Resolve the gene symbol with search_opentargets(entity='target')."}
    REGISTRY.add(gene=target.get("id"), title=target.get("approvedSymbol", ""))
    # Tractability is a flat list of (modality, label, true/false); group it so the
    # report can say what is tractable for a small molecule versus an antibody.
    tractability: dict[str, dict[str, list[str]]] = {}
    for item in target.get("tractability") or []:
        modality = item.get("modality") or "unknown"
        bucket = tractability.setdefault(modality, {"supported": [], "not_supported": []})
        key = "supported" if item.get("value") else "not_supported"
        bucket[key].append(item.get("label"))
    assoc = target.get("associatedDiseases") or {}
    diseases = []
    for row in assoc.get("rows", []):
        disease = row.get("disease") or {}
        REGISTRY.add(term=disease.get("id"), title=disease.get("name", ""))
        diseases.append({
            "id": disease.get("id"), "name": disease.get("name"),
            "overall_score": row.get("score"),
            "evidence_scores": {s.get("id"): s.get("score")
                                for s in row.get("datatypeScores") or []},
        })
    return {
        "ensembl_id": target.get("id"),
        "symbol": target.get("approvedSymbol"),
        "name": target.get("approvedName"),
        "biotype": target.get("biotype"),
        "tractability": tractability,
        "genetic_constraint": [
            {"type": c.get("constraintType"), "score": c.get("score"), "observed_expected": c.get("oe"),
             "oe_lower": c.get("oeLower"), "oe_upper": c.get("oeUpper")}
            for c in target.get("geneticConstraint") or []],
        "total_associated_diseases": assoc.get("count"),
        "top_associated_diseases": diseases,
        "note": "Tractability buckets say whether a modality looks feasible from structure, "
                "ligand and location evidence. They do not say a drug will work. A "
                "constrained gene (low observed/expected for loss of function) suggests "
                "the target matters, and can also warn of on-target toxicity.",
    }


DISEASE_DRUGS_QUERY = """
query DiseaseDrugs($efoId: String!) {
  disease(efoId: $efoId) {
    id
    name
    drugAndClinicalCandidates {
      count
      rows {
        maxClinicalStage
        drug {
          id
          name
          drugType
          maximumClinicalStage
          mechanismsOfAction { rows { mechanismOfAction actionType targets { id approvedSymbol } } }
        }
      }
    }
  }
}"""

_STAGE_ORDER = {"approved": 0, "phase iv": 1, "phase iii": 2, "phase ii": 3,
                "phase i": 4, "preclinical": 5}


def _stage_rank(stage: str | None) -> int:
    return _STAGE_ORDER.get((stage or "").strip().lower(), 9)


def get_disease_drugs(efo_id: str, max_results: int = 40) -> dict:
    """Drugs and clinical candidates reported for a disease, most advanced first, with
    mechanism and target. Approved entries are the standard of care the indication already
    has; the rest are the competition. The Platform returns the whole list at once, so it
    is sorted and clipped here."""
    efo_id = _norm_term(efo_id)
    disease = (_graphql(DISEASE_DRUGS_QUERY, {"efoId": efo_id}) or {}).get("disease")
    if not disease:
        return {"error": f"Open Targets has no disease {efo_id!r}"}
    REGISTRY.add(term=disease.get("id"), title=disease.get("name", ""))
    block = disease.get("drugAndClinicalCandidates") or {}
    all_rows = block.get("rows") or []
    rows, seen = [], set()
    for row in sorted(all_rows, key=lambda r: _stage_rank(r.get("maxClinicalStage"))):
        drug = row.get("drug") or {}
        drug_id = drug.get("id")
        if not drug_id or drug_id in seen:
            continue
        seen.add(drug_id)
        REGISTRY.add(drug=drug_id, title=drug.get("name", ""))
        mechanisms, targets = [], []
        for mech in ((drug.get("mechanismsOfAction") or {}).get("rows") or [])[:3]:
            mechanisms.append(mech.get("mechanismOfAction"))
            for tgt in (mech.get("targets") or [])[:4]:
                REGISTRY.add(gene=tgt.get("id"), title=tgt.get("approvedSymbol", ""))
                if tgt.get("approvedSymbol") not in targets:
                    targets.append(tgt.get("approvedSymbol"))
        rows.append({
            "chembl_id": drug_id,
            "name": drug.get("name"),
            "drug_type": drug.get("drugType"),
            "stage_in_this_indication": row.get("maxClinicalStage"),
            "highest_stage_anywhere": drug.get("maximumClinicalStage"),
            "mechanisms": [m for m in mechanisms if m],
            "targets": targets,
        })
        if len(rows) >= max(1, min(max_results, 200)):
            break
    by_stage: dict[str, int] = {}
    for row in all_rows:
        stage = row.get("maxClinicalStage") or "Unknown"
        by_stage[stage] = by_stage.get(stage, 0) + 1
    return {
        "disease": {"id": disease.get("id"), "name": disease.get("name")},
        "total_drug_indication_records": block.get("count"),
        "records_by_stage": by_stage,
        "unique_drugs_shown": len(rows),
        "drugs": rows,
        "note": "Stages come from trial records and regulatory data. 'Approved' here means "
                "approved somewhere for this indication, not in a particular country, and "
                "a stage can be stale. Confirm anything decision-critical in "
                "ClinicalTrials.gov or the label.",
    }


# --------------------------------------------------------------------------- #
# openFDA: Drugs@FDA approvals and approved labels
#
# No key needed. OPENFDA_API_KEY raises the rate limit if you have one. Field paths
# below follow openFDA's published field reference for each endpoint.
# --------------------------------------------------------------------------- #

MARKETING_STATUS = {"1": "Prescription", "2": "Discontinued",
                    "3": "None (tentative approval)", "4": "Over-the-counter"}

# What Drugs@FDA does not hold. Said in every answer, because its silence is easy to
# misread as "not approved" when it often means "not in this dataset".
DRUGSFDA_SCOPE = ("Drugs@FDA holds applications and their approvals. It does not hold "
                  "complete response letters, refuse-to-file letters, advisory committee "
                  "outcomes, withdrawals before approval, or anything about a drug that "
                  "has never been submitted. Finding nothing here is not evidence that a "
                  "drug was rejected. For a decision of that kind, search the regulator "
                  "news feeds and the web, and label it as a regulator statement.")


def _openfda_params(extra: dict) -> dict:
    params = dict(extra)
    if os.getenv("OPENFDA_API_KEY"):
        params["api_key"] = os.environ["OPENFDA_API_KEY"]
    return params


def _openfda(path: str, search: str, limit: int) -> dict:
    """Query an openFDA endpoint. A search that matches nothing comes back as 404 with a
    NOT_FOUND error, which is an answer, not a failure."""
    resp = _get(f"{OPENFDA_BASE}{path}",
                params=_openfda_params({"search": search, "limit": limit}),
                allow_status=(404,))
    if resp.status_code == 404:
        return {"results": []}
    return resp.json()


def _or_search(value: str, fields: list[str]) -> str:
    """openFDA search syntax: field:"value" joined by OR."""
    safe = value.replace('"', " ").strip()
    return " OR ".join(f'{f}:"{safe}"' for f in fields)


def search_fda_approvals(query: str, max_results: int = 5) -> dict:
    """Drugs@FDA applications matching a drug name, ingredient or sponsor: the products,
    the approval history and links to the FDA's own letters and reviews."""
    if not query.strip():
        return {"error": "Give a drug name, active ingredient or sponsor."}
    data = _openfda("/drug/drugsfda.json",
                    _or_search(query, ["openfda.brand_name", "openfda.generic_name",
                                       "openfda.substance_name", "products.brand_name",
                                       "sponsor_name"]),
                    max(1, min(max_results, 20)))
    applications = []
    for rec in data.get("results", []):
        app_no = rec.get("application_number", "")
        of = rec.get("openfda", {})
        REGISTRY.add(app=app_no, title=", ".join(of.get("brand_name", [])[:2]))
        products = [{
            "brand_name": p.get("brand_name"),
            "dosage_form": p.get("dosage_form"),
            "route": p.get("route"),
            "marketing_status": MARKETING_STATUS.get(str(p.get("marketing_status")),
                                                     p.get("marketing_status")),
            "active_ingredients": [f"{a.get('name')} {a.get('strength')}".strip()
                                   for a in p.get("active_ingredients", [])],
        } for p in rec.get("products", [])[:6]]
        subs = sorted(rec.get("submissions", []),
                      key=lambda s: str(s.get("submission_status_date") or ""),
                      reverse=True)
        submissions = [{
            "submission": f"{s.get('submission_type')}-{s.get('submission_number')}",
            "status": s.get("submission_status"),
            "status_date": s.get("submission_status_date"),
            "class": s.get("submission_class_code_description"),
            "review_priority": s.get("review_priority"),
            "notes": _clip(s.get("submission_public_notes"), 300),
            "documents": [{"title": _clip(d.get("title"), 160), "url": d.get("url")}
                          for d in (s.get("application_docs") or [])[:3]],
        } for s in subs[:10]]
        applications.append({
            "application_number": app_no,
            "sponsor": rec.get("sponsor_name"),
            "brand_names": of.get("brand_name", [])[:5],
            "generic_names": of.get("generic_name", [])[:5],
            "mechanism_class": of.get("pharm_class_moa", [])[:4],
            "establishment_class": of.get("pharm_class_epc", [])[:4],
            "products": products,
            "submissions": submissions,
            "submission_count": len(rec.get("submissions", [])),
        })
    return {"total": data.get("meta", {}).get("results", {}).get("total", len(applications)),
            "applications": applications,
            "source": "openFDA Drugs@FDA (api.fda.gov/drug/drugsfda.json)",
            "scope": DRUGSFDA_SCOPE}


def get_fda_label(name: str, max_results: int = 2) -> dict:
    """The approved US label for a drug: what it is approved to treat, and its boxed
    warning. This is what 'already approved' means for an unmet-need assessment."""
    if not name.strip():
        return {"error": "Give a brand name or generic name."}
    data = _openfda("/drug/label.json",
                    _or_search(name, ["openfda.brand_name", "openfda.generic_name",
                                      "openfda.substance_name"]),
                    max(1, min(max_results, 5)))
    labels = []
    for rec in data.get("results", []):
        of = rec.get("openfda", {})
        for app_no in of.get("application_number", [])[:2]:
            REGISTRY.add(app=app_no, title=", ".join(of.get("brand_name", [])[:1]))
        labels.append({
            "brand_names": of.get("brand_name", [])[:3],
            "generic_names": of.get("generic_name", [])[:3],
            "manufacturer": (of.get("manufacturer_name") or [None])[0],
            "application_numbers": of.get("application_number", [])[:3],
            "mechanism_class": of.get("pharm_class_moa", [])[:4],
            "label_version_date": rec.get("effective_time"),
            "indications_and_usage": _clip(" ".join(rec.get("indications_and_usage", [])),
                                           3000),
            "boxed_warning": _clip(" ".join(rec.get("boxed_warning", [])), 1200),
            "set_id": rec.get("set_id"),
        })
    return {"total": data.get("meta", {}).get("results", {}).get("total", len(labels)),
            "labels": labels,
            "source": "openFDA drug labels (api.fda.gov/drug/label.json)",
            "note": "The label is the current US prescribing information, not the approval "
                    "history, and label_version_date is the version date, not the approval "
                    "date. An EU indication can differ; this endpoint is US only."}


# --------------------------------------------------------------------------- #
# Regulator news feeds (FDA and EMA)
# --------------------------------------------------------------------------- #

_TAG_RE = re.compile(r"<[^>]+>")
_EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)


def _feed_date(value: str) -> dt.datetime | None:
    """A feed date as a comparable datetime. RSS uses RFC 822 ("Tue, 16 Dec 2026 14:05:00
    EST"), Atom uses ISO 8601. Returns None rather than guessing."""
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed is None:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def _feed_items(url: str) -> list[dict]:
    """Items from an RSS 2.0 or Atom feed, oldest-to-newest order not guaranteed."""
    root = ET.fromstring(_get(url).content)
    atom = "{http://www.w3.org/2005/Atom}"
    items = []
    for item in root.iter("item"):
        items.append({
            "title": _clip(_TAG_RE.sub(" ", (item.findtext("title") or "")), 300),
            "link": (item.findtext("link") or "").strip(),
            "date": (item.findtext("pubDate") or "").strip(),
            "summary": _clip(_TAG_RE.sub(" ", (item.findtext("description") or "")), 600),
        })
    for entry in root.iter(f"{atom}entry"):
        link_el = entry.find(f"{atom}link")
        items.append({
            "title": _clip(_TAG_RE.sub(" ", (entry.findtext(f"{atom}title") or "")), 300),
            "link": (link_el.get("href") if link_el is not None else "") or "",
            "date": (entry.findtext(f"{atom}updated")
                     or entry.findtext(f"{atom}published") or "").strip(),
            "summary": _clip(_TAG_RE.sub(" ", (entry.findtext(f"{atom}summary") or "")), 600),
        })
    return items


def search_regulatory_news(query: str, feeds: list[str] | None = None,
                           max_results: int = 10) -> dict:
    """Search the FDA and EMA news feeds for a drug, sponsor or mechanism.

    These feeds carry only recent items, so a miss means 'not in the current feed', never
    'it did not happen'. Each answer says how far back the feeds searched actually reach.
    """
    terms = [t.lower() for t in re.split(r"[\s,]+", query.strip()) if len(t) > 2]
    if not terms:
        return {"error": "Give a drug name, sponsor or mechanism of at least 3 letters."}
    chosen = [f for f in (feeds or list(REG_FEEDS)) if f in REG_FEEDS]
    if not chosen:
        return {"error": f"Unknown feed. Choose from: {', '.join(REG_FEEDS)}.",
                "feeds_available": {k: v[1] for k, v in REG_FEEDS.items()}}

    hits, searched, failed, oldest = [], [], [], []
    for key in chosen:
        url, label = REG_FEEDS[key]
        try:
            items = _feed_items(url)
        except (requests.RequestException, ET.ParseError) as exc:
            failed.append(f"{label}: {type(exc).__name__}")
            continue
        searched.append(f"{label} ({len(items)} items)")
        parsed = [d for d in (_feed_date(i["date"]) for i in items) if d]
        if parsed:
            oldest.append(f"{label}: back to {min(parsed).date().isoformat()}")
        for item in items:
            haystack = f"{item['title']} {item['summary']}".lower()
            matched = [t for t in terms if t in haystack]
            if matched:
                hits.append({**item, "feed": label, "terms_matched": len(matched)})

    # Most terms matched first; among equals, the most recent announcement first.
    hits.sort(key=lambda h: (-h["terms_matched"],
                             -(_feed_date(h["date"]) or _EPOCH).timestamp()))
    return {
        "matches": hits[: max(1, min(max_results, 25))],
        "match_count": len(hits),
        "feeds_searched": searched,
        "feeds_failed": failed,
        "feed_window": oldest,
        "note": "These are regulator announcements. Label anything taken from them as a "
                "regulator statement, with the date, and not as peer-reviewed evidence. "
                "The feeds hold only recent items: no match here is not evidence that "
                "nothing happened. For an older decision, use web search.",
    }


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
