"""Offline tests for the regulatory sources: openFDA approvals, approved labels and the
FDA/EMA news feeds. No network and no API key needed.

The payloads below are fixtures shaped like the real APIs, not verified records: the
application numbers, dates and announcement texts are invented for the test. The scenario
is the one these sources exist to cover, a CD19/CD20 CAR-T in second-line DLBCL, where the
deciding facts are a regulator's decision and a competitor's announcement rather than a
paper. Run: pytest -q
"""

import json

import pytest
import requests

from pivotrx import prompts, sources, tools


class FakeResp:
    def __init__(self, payload=None, content=b"", status_code=200):
        self._payload, self.content, self.status_code = payload, content, status_code
        self.text = ""

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)


DRUGSFDA = {"meta": {"results": {"total": 1}}, "results": [{
    "application_number": "BLA761309",
    "sponsor_name": "GENENTECH INC",
    "openfda": {"brand_name": ["COLUMVI"], "generic_name": ["GLOFITAMAB-GXBM"],
                "substance_name": ["GLOFITAMAB"], "application_number": ["BLA761309"],
                "pharm_class_moa": ["CD20-directed CD3 T-Cell Engager [MoA]"],
                "pharm_class_epc": ["Bispecific CD20-directed CD3 T-Cell Engager [EPC]"]},
    "products": [{"product_number": "001", "brand_name": "COLUMVI",
                  "dosage_form": "INJECTION, SOLUTION", "route": "INTRAVENOUS",
                  "marketing_status": "1", "reference_drug": "Yes",
                  "active_ingredients": [{"name": "GLOFITAMAB-GXBM", "strength": "2.5MG/2.5ML"}]},
                 {"product_number": "002", "brand_name": "COLUMVI",
                  "dosage_form": "INJECTION, SOLUTION", "route": "INTRAVENOUS",
                  "marketing_status": "2",
                  "active_ingredients": [{"name": "GLOFITAMAB-GXBM", "strength": "10MG/10ML"}]}],
    "submissions": [
        {"submission_type": "ORIG", "submission_number": "1", "submission_status": "AP",
         "submission_status_date": "20230615", "review_priority": "PRIORITY",
         "submission_class_code_description": "Type 1 - New Molecular Entity",
         "application_docs": [{"id": "1", "title": "Approval Letter",
                               "url": "https://www.accessdata.fda.gov/letter.pdf",
                               "date": "20230615", "type": "Letter"}]},
        {"submission_type": "SUPPL", "submission_number": "7", "submission_status": "AP",
         "submission_status_date": "20250218", "review_priority": "STANDARD",
         "submission_class_code_description": "Labeling",
         "submission_public_notes": "Safety labeling change."},
        {"submission_type": "SUPPL", "submission_number": "4", "submission_status": "AP",
         "submission_status_date": "20240902", "review_priority": "PRIORITY",
         "submission_class_code_description": "Efficacy-New Indication"},
    ]}]}

LABEL = {"meta": {"results": {"total": 1}}, "results": [{
    "effective_time": "20250218",
    "set_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
    "indications_and_usage": [
        "1 INDICATIONS AND USAGE COLUMVI is indicated for the treatment of adult patients "
        "with relapsed or refractory diffuse large B-cell lymphoma, not otherwise "
        "specified, after two or more lines of systemic therapy."],
    "boxed_warning": ["WARNING: CYTOKINE RELEASE SYNDROME"],
    "openfda": {"brand_name": ["COLUMVI"], "generic_name": ["GLOFITAMAB-GXBM"],
                "manufacturer_name": ["Genentech, Inc."],
                "application_number": ["BLA761309"],
                "pharm_class_moa": ["CD20-directed CD3 T-Cell Engager [MoA]"]}}]}

RSS_FEED = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
  <title>FDA Press Releases</title>
  <item>
    <title>FDA does not approve glofitamab for second-line diffuse large B-cell lymphoma</title>
    <link>https://www.fda.gov/news-events/press-announcements/example-one</link>
    <pubDate>Mon, 03 Nov 2026 10:00:00 EST</pubDate>
    <description>&lt;p&gt;The agency cited the number of US patients in the trial.&lt;/p&gt;</description>
  </item>
  <item>
    <title>FDA approves a new treatment for hypertension</title>
    <link>https://www.fda.gov/news-events/press-announcements/example-two</link>
    <pubDate>Tue, 11 Nov 2026 09:00:00 EST</pubDate>
    <description>Unrelated announcement.</description>
  </item>
</channel></rss>"""

ATOM_FEED = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>EMA news</title>
  <entry>
    <title>CHMP opinion on glofitamab</title>
    <link href="https://www.ema.europa.eu/en/news/example"/>
    <updated>2026-10-20T08:00:00Z</updated>
    <summary>Summary of opinion.</summary>
  </entry>
</feed>"""


@pytest.fixture(autouse=True)
def fresh_registry(monkeypatch):
    monkeypatch.setattr(sources, "REGISTRY", sources.CitationRegistry())
    monkeypatch.delenv("OPENFDA_API_KEY", raising=False)


def route(monkeypatch, **by_fragment):
    """Answer sources._get from the first fixture whose key appears in the URL."""
    calls = []

    def fake_get(url, params=None, headers=None, retries=3, allow_status=()):
        calls.append((url, params))
        for fragment, resp in by_fragment.items():
            if fragment in url:
                return resp() if callable(resp) else resp
        raise AssertionError(f"unexpected URL: {url}")

    monkeypatch.setattr(sources, "_get", fake_get)
    return calls


# --------------------------------------------------------------------------- #
# openFDA: Drugs@FDA
# --------------------------------------------------------------------------- #

def test_approvals_give_the_application_products_and_history(monkeypatch):
    calls = route(monkeypatch, drugsfda=FakeResp(DRUGSFDA))
    res = sources.search_fda_approvals("glofitamab")

    app = res["applications"][0]
    assert app["application_number"] == "BLA761309"
    assert app["sponsor"] == "GENENTECH INC"
    assert app["mechanism_class"] == ["CD20-directed CD3 T-Cell Engager [MoA]"]
    # Marketing status codes are numbers in the API and useless to a reader as numbers.
    assert [p["marketing_status"] for p in app["products"]] == ["Prescription", "Discontinued"]
    assert app["products"][0]["active_ingredients"] == ["GLOFITAMAB-GXBM 2.5MG/2.5ML"]
    # Newest submission first, so the latest regulatory action is the one you read first.
    assert [s["status_date"] for s in app["submissions"]] == ["20250218", "20240902", "20230615"]
    first = app["submissions"][0]
    assert first["submission"] == "SUPPL-7" and first["class"] == "Labeling"
    assert app["submissions"][2]["documents"][0]["url"].endswith("letter.pdf")
    assert app["submissions"][2]["review_priority"] == "PRIORITY"
    # The query searches the names a person would actually type, not just one field.
    search = calls[0][1]["search"]
    for field in ("openfda.brand_name", "openfda.generic_name", "openfda.substance_name",
                  "sponsor_name"):
        assert f'{field}:"glofitamab"' in search
    assert " OR " in search


def test_approvals_say_what_the_dataset_does_not_hold(monkeypatch):
    route(monkeypatch, drugsfda=FakeResp(DRUGSFDA))
    scope = sources.search_fda_approvals("glofitamab")["scope"]
    # The whole point of the zamto-cel case: a refusal is not in Drugs@FDA, and silence
    # here must not be read as a rejection.
    assert "complete response letter" in scope
    assert "Finding nothing here is not evidence that a drug was rejected" in scope


def test_approvals_record_the_application_number_for_the_citation_check(monkeypatch):
    route(monkeypatch, drugsfda=FakeResp(DRUGSFDA))
    sources.search_fda_approvals("glofitamab")
    assert "BLA761309" in sources.REGISTRY.apps
    # However it is written, a retrieved application is recognised and an invented one is not.
    bad = sources.REGISTRY.unverified("Approved under BLA 761309, unlike NDA-123456.")
    assert bad["FDA application"] == ["NDA123456"]
    assert "1 FDA applications" in sources.REGISTRY.summary()


def test_no_match_is_an_answer_not_a_failure(monkeypatch):
    route(monkeypatch, drugsfda=FakeResp({"error": {"code": "NOT_FOUND"}}, status_code=404))
    res = sources.search_fda_approvals("a drug nobody has submitted")
    assert res["applications"] == [] and "scope" in res


def test_get_passes_an_allowed_status_back_instead_of_raising(monkeypatch):
    """The 404 handling above only works because _get is told to allow it."""
    monkeypatch.setattr(sources._session, "get",
                        lambda *a, **k: FakeResp({"error": "NOT_FOUND"}, status_code=404))
    assert sources._get("https://api.fda.gov/x", allow_status=(404,)).status_code == 404
    with pytest.raises(requests.HTTPError):
        sources._get("https://api.fda.gov/x", retries=1)


def test_approvals_need_a_query():
    assert "error" in sources.search_fda_approvals("   ")


# --------------------------------------------------------------------------- #
# openFDA: approved labels
# --------------------------------------------------------------------------- #

def test_label_gives_the_approved_indication_in_the_agencys_words(monkeypatch):
    route(monkeypatch, **{"label.json": FakeResp(LABEL)})
    label = sources.get_fda_label("Columvi")["labels"][0]
    assert "relapsed or refractory diffuse large B-cell lymphoma" in \
        label["indications_and_usage"]
    assert "after two or more lines of systemic therapy" in label["indications_and_usage"]
    assert label["boxed_warning"].startswith("WARNING: CYTOKINE RELEASE SYNDROME")
    assert label["application_numbers"] == ["BLA761309"]
    assert label["manufacturer"] == "Genentech, Inc."
    assert "BLA761309" in sources.REGISTRY.apps


def test_label_does_not_let_a_version_date_pass_for_an_approval_date(monkeypatch):
    route(monkeypatch, **{"label.json": FakeResp(LABEL)})
    res = sources.get_fda_label("Columvi")
    assert res["labels"][0]["label_version_date"] == "20250218"
    assert "not the approval" in res["note"] and "US only" in res["note"]


def test_label_needs_a_name():
    assert "error" in sources.get_fda_label("")


# --------------------------------------------------------------------------- #
# Regulator news feeds
# --------------------------------------------------------------------------- #

def test_news_finds_a_decision_that_is_not_in_the_approvals_dataset(monkeypatch):
    route(monkeypatch, **{"press-releases": FakeResp(content=RSS_FEED),
                          "news.xml": FakeResp(content=ATOM_FEED)})
    res = sources.search_regulatory_news("glofitamab", feeds=["fda_press", "ema_news"])

    titles = [m["title"] for m in res["matches"]]
    assert any("does not approve glofitamab" in t for t in titles)
    assert not any("hypertension" in t for t in titles)   # non-matching items stay out
    hit = res["matches"][0]
    assert hit["feed"] == "FDA press releases"
    assert hit["link"].startswith("https://www.fda.gov/news-events/")
    assert "cited the number of US patients" in hit["summary"]  # HTML tags stripped
    # Atom entries parse too, so the EMA feeds are usable alongside the FDA's.
    assert any(m["feed"].startswith("EMA") for m in res["matches"])
    assert res["match_count"] == 2


def test_news_ranks_by_how_many_terms_matched(monkeypatch):
    route(monkeypatch, **{"press-releases": FakeResp(content=RSS_FEED)})
    res = sources.search_regulatory_news("glofitamab lymphoma", feeds=["fda_press"])
    assert res["matches"][0]["terms_matched"] == 2
    # Short words are dropped rather than matching half the feed.
    assert sources.search_regulatory_news("of a", feeds=["fda_press"]).get("error")


def test_news_reports_its_own_reach_and_never_claims_nothing_happened(monkeypatch):
    route(monkeypatch, **{"press-releases": FakeResp(content=RSS_FEED)})
    res = sources.search_regulatory_news("glofitamab", feeds=["fda_press"])
    assert res["feed_window"] == ["FDA press releases: back to 2026-11-03"]
    assert "no match here is not evidence that nothing happened" in res["note"]
    assert "regulator statement" in res["note"]


def test_one_broken_feed_does_not_sink_the_search(monkeypatch):
    def boom():
        raise requests.ConnectionError("feed down")

    route(monkeypatch, **{"press-releases": boom, "news.xml": FakeResp(content=ATOM_FEED)})
    res = sources.search_regulatory_news("glofitamab", feeds=["fda_press", "ema_news"])
    assert res["match_count"] == 1
    assert res["feeds_failed"] == ["FDA press releases: ConnectionError"]
    assert res["feeds_searched"] == ["EMA news and press releases (1 items)"]


def test_unknown_feed_lists_the_real_ones():
    res = sources.search_regulatory_news("glofitamab", feeds=["fda_twitter"])
    assert "error" in res and "ema_withdrawn" in res["feeds_available"]


def test_every_feed_address_is_a_regulator_address():
    for key, (url, label) in sources.REG_FEEDS.items():
        assert url.startswith("https://www.fda.gov/") or \
            url.startswith("https://www.ema.europa.eu/"), key
        assert label


# --------------------------------------------------------------------------- #
# Wiring: tools and prompts
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("mode", ["failure", "targeting"])
def test_both_modes_get_the_regulatory_tools(mode):
    names = [getattr(t, "name", None) or t["name"]
             for t in tools.build_tools(use_web_search=True, mode=mode)]
    for expected in ("search_fda_approvals", "get_fda_label", "search_regulatory_news"):
        assert expected in names
    web = [t for t in tools.build_tools(use_web_search=True, mode=mode)
           if isinstance(t, dict) and t["name"] == "web_search"][0]
    assert web["max_uses"] == tools.WEB_SEARCH_USES >= 8


def test_regulatory_tool_schemas_and_wrapping(monkeypatch):
    route(monkeypatch, drugsfda=FakeResp(DRUGSFDA))
    payload = json.loads(tools.search_fda_approvals.call({"query": "glofitamab"}))
    assert payload["applications"][0]["application_number"] == "BLA761309"
    schema = tools.search_regulatory_news.to_dict()
    assert "feeds" in schema["input_schema"]["properties"]
    # The feeds argument is a comma-separated string on the tool, a list in the source.
    route(monkeypatch, **{"press-releases": FakeResp(content=RSS_FEED)})
    out = json.loads(tools.search_regulatory_news.call(
        {"query": "glofitamab", "feeds": "fda_press"}))
    assert out["feeds_searched"] == ["FDA press releases (2 items)"]


@pytest.mark.parametrize("prompt", [prompts.SYSTEM_PROMPT, prompts.TARGETING_SYSTEM_PROMPT])
def test_both_prompts_require_news_claims_to_be_labelled(prompt):
    assert "[Regulator]" in prompt and "[Company]" in prompt
    assert "complete response letter" in prompt
    assert "head-to-head" in prompt
    assert "not evidence of rejection" in prompt
    # An approved label that omits the setting is itself evidence, and a designation is not
    # an approval. Both gaps came from the benchmark report, so both stay asserted.
    assert "not in that text" in prompt
    assert "Designations are not approvals" in prompt
