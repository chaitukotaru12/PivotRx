"""Offline tests: every source parser runs against sample API responses shaped like the
real ones, so no network or API key is needed. Run: pytest -q"""

import json
from types import SimpleNamespace

import pytest

from pivotrx import sources, tools


class FakeResp:
    def __init__(self, payload=None, text=None):
        self._payload, self.text, self.status_code = payload, text or "", 200

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


STUDY = {
    "protocolSection": {
        "identificationModule": {"nctId": "NCT06173531", "briefTitle": "Carbetocin Nasal Spray in PWS",
                                 "acronym": "COMPASS PWS", "officialTitle": "A Phase 3 ..."},
        "statusModule": {"overallStatus": "COMPLETED", "whyStopped": None,
                         "startDateStruct": {"date": "2023-12"},
                         "primaryCompletionDateStruct": {"date": "2025-08"},
                         "completionDateStruct": {"date": "2025-09"},
                         "lastUpdatePostDateStruct": {"date": "2026-01-10"}},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": "ACADIA Pharmaceuticals Inc."}},
        "designModule": {"phases": ["PHASE3"], "enrollmentInfo": {"count": 175},
                         "designInfo": {"allocation": "RANDOMIZED", "interventionModel": "PARALLEL",
                                        "maskingInfo": {"masking": "QUADRUPLE"},
                                        "primaryPurpose": "TREATMENT"}},
        "conditionsModule": {"conditions": ["Prader-Willi Syndrome"]},
        "armsInterventionsModule": {
            "armGroups": [{"label": "Carbetocin 3.2 mg TID", "type": "EXPERIMENTAL"},
                          {"label": "Placebo", "type": "PLACEBO_COMPARATOR"}],
            "interventions": [{"name": "Carbetocin nasal spray", "type": "DRUG"}]},
        "outcomesModule": {"primaryOutcomes": [{"measure": "Change in HQ-CT", "timeFrame": "Week 12"}]},
        "eligibilityModule": {"minimumAge": "5 Years", "maximumAge": "30 Years",
                              "eligibilityCriteria": "Inclusion: genetically confirmed PWS"},
        "referencesModule": {"references": [{"pmid": "42486751", "type": "RESULT",
                                             "citation": "Roof E et al. Clin Ther 2026"}]},
    },
    "hasResults": True,
    "resultsSection": {
        "outcomeMeasuresModule": {"outcomeMeasures": [{
            "type": "PRIMARY", "title": "Change in HQ-CT", "timeFrame": "Week 12",
            "unitOfMeasure": "score", "paramType": "LEAST_SQUARES_MEAN",
            "groups": [{"id": "OG000", "title": "Carbetocin"}, {"id": "OG001", "title": "Placebo"}],
            "classes": [{"categories": [{"measurements": [
                {"groupId": "OG000", "value": "-4.8", "spread": "0.8"},
                {"groupId": "OG001", "value": "-5.1", "spread": "0.8"}]}]}],
            "analyses": [{"groupIds": ["OG000", "OG001"], "pValue": "0.79",
                          "statisticalMethod": "MMRM", "paramValue": "0.3",
                          "ciLowerLimit": "-1.8", "ciUpperLimit": "2.4"}]}]},
        "adverseEventsModule": {"eventGroups": [{"title": "Carbetocin", "seriousNumAffected": 1,
                                                 "seriousNumAtRisk": 85}]},
    },
}

EFETCH_XML = """<?xml version="1.0"?>
<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>36633570</PMID><Article>
<Journal><JournalIssue><PubDate><Year>2023</Year></PubDate></JournalIssue>
<Title>The Journal of clinical endocrinology and metabolism</Title></Journal>
<ArticleTitle>Intranasal Carbetocin Reduces Hyperphagia ... CARE-PWS Phase 3 Trial</ArticleTitle>
<Abstract><AbstractText Label="DESIGN">Randomized, placebo-controlled.</AbstractText>
<AbstractText Label="RESULTS">3.2 mg nominally improved HQ-CT.</AbstractText></Abstract>
<AuthorList><Author><LastName>Roof</LastName><Initials>E</Initials></Author></AuthorList>
<PublicationTypeList><PublicationType>Randomized Controlled Trial</PublicationType></PublicationTypeList>
</Article></MedlineCitation><PubmedData><ArticleIdList>
<ArticleId IdType="doi">10.1210/clinem/dgad015</ArticleId><ArticleId IdType="pmc">PMC10271230</ArticleId>
</ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>"""

FULLTEXT_XML = """<article><front><article-meta>
<article-id pub-id-type="pmid">41482637</article-id><article-id pub-id-type="doi">10.1210/clinem/dgaf661</article-id>
<title-group><article-title>DCCR randomized withdrawal</article-title></title-group></article-meta></front>
<body><sec><title>Methods</title><p>Methods text.</p></sec>
<sec><title>Discussion</title><p>Placebo arm worsened after withdrawal.</p></sec></body></article>"""


def fake_get(url, params=None, headers=None, retries=3):
    if url.endswith("/studies"):
        return FakeResp({"totalCount": 1, "studies": [STUDY]})
    if "/studies/NCT" in url:
        return FakeResp(STUDY)
    if url.endswith("esearch.fcgi"):
        return FakeResp({"esearchresult": {"count": "2", "idlist": ["42486751", "36633570"]}})
    if url.endswith("esummary.fcgi"):
        return FakeResp({"result": {
            "42486751": {"title": "COMPASS PWS results", "fulljournalname": "Clinical therapeutics",
                         "pubdate": "2026 Jul 22", "authors": [{"name": "Roof E"}],
                         "articleids": [{"idtype": "doi", "value": "10.1016/j.clinthera.2026.06.019"}],
                         "pubtype": ["Journal Article"]},
            "36633570": {"title": "CARE-PWS", "source": "J Clin Endocrinol Metab",
                         "articleids": [], "pubtype": ["Retracted Publication"]}}})
    if url.endswith("efetch.fcgi"):
        return FakeResp(text=EFETCH_XML)
    if url.endswith("/search") and "ebi.ac.uk" in url:
        return FakeResp({"hitCount": 1, "resultList": {"result": [{
            "pmid": "41482637", "pmcid": "PMC13183442", "doi": "10.1210/clinem/dgaf661",
            "title": "DCCR withdrawal", "journalTitle": "JCEM", "pubYear": "2026",
            "source": "MED", "isOpenAccess": "Y", "citedByCount": 3, "abstractText": "..."}]}})
    if url.endswith("fullTextXML"):
        return FakeResp(text=FULLTEXT_XML)
    if "elsevier" in url:
        return FakeResp({"search-results": {"opensearch:totalResults": "1", "entry": [{
            "dc:title": "Hyperphagia review", "prism:doi": "10.1016/j.example.2025.01.001",
            "prism:publicationName": "Example Journal", "prism:coverDate": "2025-01-01"}]}})
    raise AssertionError(f"unexpected URL {url}")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(sources, "_get", fake_get)
    monkeypatch.setattr(sources, "REGISTRY", sources.CitationRegistry())
    monkeypatch.delenv("ELSEVIER_API_KEY", raising=False)


def test_trial_search_and_detail():
    found = sources.search_trials(intervention="carbetocin", phases="PHASE3")
    assert found["studies"][0]["nct_id"] == "NCT06173531"
    detail = sources.get_trial("nct06173531")
    out = detail["results"]["outcomes"][0]
    assert out["analyses"][0]["p_value"] == "0.79"
    assert {m["group"] for m in out["measurements"]} == {"Carbetocin", "Placebo"}
    assert "42486751" in sources.REGISTRY.pmids


def test_pubmed_search_flags_retractions_and_abstracts():
    res = sources.search_pubmed("carbetocin Prader-Willi", min_year=2020)
    assert res["articles"][0]["doi"] == "10.1016/j.clinthera.2026.06.019"
    assert res["articles"][1]["retracted"] is True
    abs_ = sources.fetch_pubmed_abstracts(["36633570"])[0]
    assert abs_["pmcid"] == "PMC10271230" and "RESULTS:" in abs_["abstract"]


def test_europe_pmc_and_fulltext():
    res = sources.search_europe_pmc("DCCR Prader-Willi")
    assert res["articles"][0]["open_access"] is True
    ft = sources.get_europe_pmc_fulltext("13183442", "discussion")
    assert ft["sections"] == [{"section": "Discussion", "text": "Placebo arm worsened after withdrawal."}]


def test_sciencedirect_needs_key(monkeypatch):
    assert "error" in sources.search_sciencedirect("x")
    monkeypatch.setenv("ELSEVIER_API_KEY", "test")
    assert sources.search_sciencedirect("x")["articles"][0]["doi"].startswith("10.1016/")


def test_citation_check():
    sources.search_pubmed("carbetocin")
    sources.get_trial("NCT06173531")
    text = "See PMID: 42486751, NCT06173531, doi:10.1016/j.clinthera.2026.06.019. Also PMID: 99999999 and NCT00000001."
    bad = sources.REGISTRY.unverified(text)
    # Only the two made-up identifiers are flagged; every other kind comes back empty.
    assert {k: v for k, v in bad.items() if v} == {"PMID": ["99999999"],
                                                   "NCT": ["NCT00000001"]}
    assert set(bad) == {"PMID", "NCT", "DOI", "gene", "disease term", "ChEMBL",
                        "FDA application"}


def test_tool_schemas_and_wrapping():
    built = tools.build_tools(use_web_search=True)
    names = [getattr(t, "name", None) or t["name"] for t in built]
    assert "search_sciencedirect" not in names and "web_search" in names
    assert "get_disease_targets" not in names  # failure mode doesn't get the targeting tools
    schema = tools.search_clinical_trials.to_dict()
    assert schema["name"] == "search_clinical_trials" and "intervention" in schema["input_schema"]["properties"]
    assert json.loads(tools.get_clinical_trial.call({"nct_id": "NCT06173531"}))["nct_id"] == "NCT06173531"


def test_agent_loop_with_fake_client(monkeypatch):
    from pivotrx import agent

    tool_msg = SimpleNamespace(stop_reason="tool_use", content=[
        SimpleNamespace(type="tool_use", name="get_clinical_trial", input={"nct_id": "NCT06173531"})])
    final_msg = SimpleNamespace(stop_reason="end_turn", content=[
        SimpleNamespace(type="text", text="# Report\nNCT06173531 failed (PMID: 12345678).")])
    captured = {}

    class FakeMessages:
        def tool_runner(self, **kw):
            captured.update(kw)
            sources.get_trial("NCT06173531")  # simulate the tool running
            return iter([tool_msg, final_msg])

    fake = SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: fake)
    res = agent.investigate("carbetocin", quiet=True)
    assert captured["model"] == "claude-sonnet-5-5"  # Standard is the default level
    assert captured["output_config"] == {"effort": "medium"}
    assert captured["thinking"] == {"type": "adaptive"}
    assert captured["cache_control"] == {"type": "ephemeral"}
    assert captured["fallbacks"] == "default"
    assert res.tool_calls == 1 and not res.partial
    assert res.unverified["PMID"] == ["12345678"] and "Citation check" in res.report

    res = agent.investigate("carbetocin", level="thorough", quiet=True)
    assert captured["model"] == "claude-opus-5-5" and captured["output_config"] == {"effort": "high"}


def _usage(inp=0, out=0, write=0, read=0, searches=0):
    return SimpleNamespace(input_tokens=inp, output_tokens=out, cache_creation_input_tokens=write,
                           cache_read_input_tokens=read, cache_creation=None,
                           server_tool_use=SimpleNamespace(web_search_requests=searches))


def test_cost_estimate():
    from pivotrx.costs import Usage

    u = Usage()
    # Sonnet 5.5: $2 in, $10 out, $2.50 cache write, $0.10 cache read per million; $0.01/search.
    cost = u.add(_usage(inp=1_000_000, out=100_000, write=1_000_000, read=10_000_000,
                        searches=3), "claude-sonnet-5-5")
    assert cost == pytest.approx(2 + 1 + 2.5 + 1 + 0.03)
    u.add(_usage(out=1_000_000), "claude-opus-5-5")
    assert u.cost == pytest.approx(6.53 + 20)
    assert u.cached_share == pytest.approx(10 / 12)
    assert u.requests == 2 and u.web_searches == 3


def test_spending_cap_wraps_up_then_stops(monkeypatch):
    from pivotrx import agent

    def tool_msg(n):
        return SimpleNamespace(stop_reason="tool_use", model="claude-sonnet-5-5",
                               usage=_usage(out=40_000), content=[  # $0.40 each
            SimpleNamespace(type="text", text=f"Note {n}: the trial missed its endpoint."),
            SimpleNamespace(type="tool_use", name="search_pubmed", input={"query": f"q{n}"})])

    seen_notes = []

    class FakeMessages:
        def tool_runner(self, **kw):
            def gen():
                for n in range(10):
                    yield tool_msg(n)
                    seen_notes.append(json.loads(tools.search_pubmed.call({"query": "x"})))
            return gen()

    fake = SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: fake)
    events = []
    res = agent.investigate("carbetocin", max_cost=1.0, quiet=True, on_progress=events.append)
    # $0.40, $0.80 (past 75% of $1: tools stop searching), $1.20 (cap: run stops).
    assert res.partial and res.cost == pytest.approx(1.2)
    assert "stopped" in seen_notes[1] and "stopped" not in seen_notes[0]
    assert "partial analysis" in res.report and "Note 2" in res.report
    assert "spending cap of $1.00" in res.report and "estimated cost $1.20" in res.report
    assert any(e.kind == "cost" for e in events)
    assert tools._wrap_up_note is None  # reset for the next run


def test_prompt_cache_prefix_is_stable(monkeypatch):
    """Two consecutive requests of a real run carry the cache marker, and the second extends
    the first without changing it, or cache reads would stay at zero."""
    httpx = pytest.importorskip("httpx2")  # the HTTP library anthropic 2.x uses
    from pivotrx import agent

    bodies = []
    replies = [
        {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
         "stop_reason": "tool_use", "stop_sequence": None,
         "content": [{"type": "tool_use", "id": "toolu_1", "name": "get_clinical_trial",
                      "input": {"nct_id": "NCT06173531"}}],
         "usage": {"input_tokens": 10, "output_tokens": 5, "cache_creation_input_tokens": 3000,
                   "cache_read_input_tokens": 0}},
        {"id": "msg_2", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
         "stop_reason": "end_turn", "stop_sequence": None,
         "content": [{"type": "text", "text": "# Report\nNCT06173531 stopped early."}],
         "usage": {"input_tokens": 10, "output_tokens": 50, "cache_creation_input_tokens": 900,
                   "cache_read_input_tokens": 3000}},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=replies[len(bodies) - 1])

    real = agent.anthropic.Anthropic
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: real(
        api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler))))
    res = agent.investigate("carbetocin", use_web_search=False, quiet=True)
    assert len(bodies) == 2
    first, second = bodies
    # The top-level marker caches the conversation up to each request's last block.
    assert first["cache_control"] == {"type": "ephemeral"} == second["cache_control"]
    if "thread" in second:  # the SDK's runner continues a server-side thread
        assert second["thread"] == {"type": "continue", "previous_message_id": "msg_1"}
        assert "system" not in second and "tools" not in second
    else:  # without a thread, the whole conversation is re-sent unchanged
        assert first["tools"] == second["tools"] and first["system"] == second["system"]
        assert second["messages"][: len(first["messages"])] == first["messages"]
    assert res.usage.cache_read_tokens == 3000 and not res.partial
