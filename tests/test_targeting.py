"""Offline tests for the indication-targeting mode: the Open Targets parsers, the
published success-rate table and the agent loop. No network and no API key needed.

Open Targets responses here are fixtures shaped like the Platform's published GraphQL
schema. The test indication is ulcerative colitis (EFO_0000729), which maps to the
Autoimmune/Inflammation therapeutic group. Run: pytest -q
"""

import json
from types import SimpleNamespace

import pytest

from pivotrx import benchmarks, sources, tools

UC = "EFO_0000729"
TYK2 = "ENSG00000105397"


class FakeResp:
    def __init__(self, payload):
        self._payload, self.status_code, self.text = payload, 200, ""

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


SEARCH_HITS = {"data": {"search": {"total": 2, "hits": [
    {"id": UC, "entity": "disease", "name": "ulcerative colitis",
     "description": "A chronic inflammatory bowel disease of the colonic mucosa."},
    {"id": "EFO_0003767", "entity": "disease", "name": "inflammatory bowel disease",
     "description": "A group of chronic inflammatory conditions of the gut."}]}}}

DISEASE_PROFILE = {"data": {"disease": {
    "id": UC, "name": "ulcerative colitis",
    "description": "A chronic inflammatory bowel disease of the colonic mucosa.",
    "therapeuticAreas": [{"id": "EFO_0000540", "name": "immune system disease"},
                         {"id": "EFO_0010282", "name": "gastrointestinal disease"}],
    "descendants": ["EFO_1001506", "EFO_1001507"]}}}

DISEASE_TARGETS = {"data": {"disease": {
    "id": UC, "name": "ulcerative colitis",
    "associatedTargets": {"count": 2412, "rows": [
        {"score": 0.81,
         "target": {"id": TYK2, "approvedSymbol": "TYK2",
                    "approvedName": "tyrosine kinase 2", "biotype": "protein_coding"},
         "datatypeScores": [{"id": "genetic_association", "score": 0.74},
                            {"id": "known_drug", "score": 0.52},
                            {"id": "literature", "score": 0.31}]},
        {"score": 0.66,
         "target": {"id": "ENSG00000232810", "approvedSymbol": "TNF",
                    "approvedName": "tumor necrosis factor", "biotype": "protein_coding"},
         "datatypeScores": [{"id": "known_drug", "score": 0.91},
                            {"id": "genetic_association", "score": 0.12}]}]}}}}

TARGET_PROFILE = {"data": {"target": {
    "id": TYK2, "approvedSymbol": "TYK2", "approvedName": "tyrosine kinase 2",
    "biotype": "protein_coding",
    "tractability": [{"label": "Approved Drug", "modality": "SM", "value": True},
                     {"label": "Predicted Tractable - High confidence", "modality": "SM",
                      "value": True},
                     {"label": "Approved Drug", "modality": "AB", "value": False},
                     {"label": "UniProt loc high conf", "modality": "AB", "value": False}],
    "geneticConstraint": [{"constraintType": "lof", "score": 0.42, "oe": 0.31,
                           "oeLower": 0.21, "oeUpper": 0.47}],
    "associatedDiseases": {"count": 311, "rows": [
        {"score": 0.81, "disease": {"id": UC, "name": "ulcerative colitis"},
         "datatypeScores": [{"id": "genetic_association", "score": 0.74}]}]}}}}

DISEASE_DRUGS = {"data": {"disease": {
    "id": UC, "name": "ulcerative colitis",
    "drugAndClinicalCandidates": {"count": 4, "rows": [
        {"maxClinicalStage": "Phase II",
         "drug": {"id": "CHEMBL4594298", "name": "ZASOCITINIB", "drugType": "Small molecule",
                  "maximumClinicalStage": "Phase III",
                  "mechanismsOfAction": {"rows": [
                      {"mechanismOfAction": "Tyrosine-protein kinase TYK2 inhibitor",
                       "actionType": "INHIBITOR",
                       "targets": [{"id": TYK2, "approvedSymbol": "TYK2"}]}]}}},
        {"maxClinicalStage": "Approved",
         "drug": {"id": "CHEMBL1201580", "name": "INFLIXIMAB", "drugType": "Antibody",
                  "maximumClinicalStage": "Approved",
                  "mechanismsOfAction": {"rows": [
                      {"mechanismOfAction": "Tumor necrosis factor inhibitor",
                       "actionType": "INHIBITOR",
                       "targets": [{"id": "ENSG00000232810", "approvedSymbol": "TNF"}]}]}}},
        {"maxClinicalStage": "Phase III",
         "drug": {"id": "CHEMBL4297516", "name": "OBEFAZIMOD", "drugType": "Small molecule",
                  "maximumClinicalStage": "Phase III", "mechanismsOfAction": {"rows": []}}},
        # The same drug can appear twice; the client keeps the most advanced record only.
        {"maxClinicalStage": "Phase I",
         "drug": {"id": "CHEMBL4594298", "name": "ZASOCITINIB", "drugType": "Small molecule",
                  "maximumClinicalStage": "Phase III", "mechanismsOfAction": {"rows": []}}}]}}}}


def fake_post(url, payload, headers=None, retries=3):
    assert "opentargets" in url
    query = payload["query"]
    if "search(" in query:
        return FakeResp(SEARCH_HITS)
    if "associatedTargets" in query:
        return FakeResp(DISEASE_TARGETS)
    if "drugAndClinicalCandidates" in query:
        return FakeResp(DISEASE_DRUGS)
    if "tractability" in query:
        return FakeResp(TARGET_PROFILE)
    if "therapeuticAreas" in query:
        return FakeResp(DISEASE_PROFILE)
    raise AssertionError(f"unexpected query: {query[:80]}")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(sources, "_post", fake_post)
    monkeypatch.setattr(sources, "REGISTRY", sources.CitationRegistry())
    monkeypatch.delenv("ELSEVIER_API_KEY", raising=False)


# --------------------------------------------------------------------------- #
# Open Targets parsers
# --------------------------------------------------------------------------- #

def test_search_resolves_an_indication_and_records_the_term():
    found = sources.search_opentargets("ulcerative colitis")
    assert found["hits"][0]["id"] == UC
    assert UC in sources.REGISTRY.terms
    assert "fuzzy" in found["note"]


def test_search_rejects_an_unknown_entity():
    assert "error" in sources.search_opentargets("TYK2", entity="protein")


def test_disease_profile_gives_therapeutic_areas():
    profile = sources.get_disease_profile("efo:0000729")  # normalised to EFO_0000729
    assert profile["id"] == UC
    assert [a["name"] for a in profile["therapeutic_areas"]] == [
        "immune system disease", "gastrointestinal disease"]
    assert profile["narrower_terms"] == 2
    assert "EFO_0000540" in sources.REGISTRY.terms


def test_disease_targets_break_the_score_down_by_evidence_type():
    res = sources.get_disease_targets(UC)
    first = res["targets"][0]
    assert first["symbol"] == "TYK2" and first["overall_score"] == 0.81
    # The genetic component is the one the tractability gate leans on.
    assert first["evidence_scores"]["genetic_association"] == 0.74
    # TNF has drug evidence but little genetic support: the report must be able to say so.
    assert res["targets"][1]["evidence_scores"]["genetic_association"] == 0.12
    assert res["total_associated_targets"] == 2412
    assert TYK2 in sources.REGISTRY.genes


def test_target_profile_groups_tractability_by_modality():
    profile = sources.get_target_profile(TYK2)
    assert profile["tractability"]["SM"]["supported"] == [
        "Approved Drug", "Predicted Tractable - High confidence"]
    assert profile["tractability"]["AB"]["supported"] == []
    assert profile["tractability"]["AB"]["not_supported"]
    assert profile["genetic_constraint"][0]["observed_expected"] == 0.31
    assert profile["top_associated_diseases"][0]["id"] == UC


def test_disease_drugs_sort_by_stage_and_drop_duplicates():
    res = sources.get_disease_drugs(UC)
    stages = [d["stage_in_this_indication"] for d in res["drugs"]]
    assert stages == ["Approved", "Phase III", "Phase II"]  # most advanced first
    assert res["unique_drugs_shown"] == 3  # the repeated ZASOCITINIB record is dropped
    approved = res["drugs"][0]
    assert approved["name"] == "INFLIXIMAB" and approved["targets"] == ["TNF"]
    # The kept record for a duplicated drug is the most advanced one.
    tyk2_drug = [d for d in res["drugs"] if d["name"] == "ZASOCITINIB"][0]
    assert tyk2_drug["stage_in_this_indication"] == "Phase II"
    assert tyk2_drug["mechanisms"] == ["Tyrosine-protein kinase TYK2 inhibitor"]
    assert res["records_by_stage"] == {"Phase II": 1, "Approved": 1, "Phase III": 1,
                                       "Phase I": 1}
    assert "CHEMBL1201580" in sources.REGISTRY.drugs


def test_graphql_errors_are_raised_not_passed_off_as_data(monkeypatch):
    monkeypatch.setattr(sources, "_post", lambda *a, **k: FakeResp(
        {"errors": [{"message": "Cannot query field 'knownDrugs' on type 'Disease'"}]}))
    with pytest.raises(ValueError, match="knownDrugs"):
        sources.get_disease_profile(UC)
    # Through the tool wrapper the same failure comes back as a readable error instead.
    assert "knownDrugs" in json.loads(tools.get_disease_profile.call({"efo_id": UC}))["detail"]


def test_open_targets_identifiers_are_checked_like_citations():
    sources.get_disease_targets(UC)
    text = (f"{UC} is driven partly by {TYK2} (TYK2). Compare ENSG00000111640 and "
            "MONDO_0005101, and the drug CHEMBL25.")
    bad = sources.REGISTRY.unverified(text)
    assert bad["gene"] == ["ENSG00000111640"]
    assert bad["disease term"] == ["MONDO_0005101"]
    assert bad["ChEMBL"] == ["CHEMBL25"]


# --------------------------------------------------------------------------- #
# Published success-rate benchmark
# --------------------------------------------------------------------------- #

def test_benchmark_returns_published_rates_with_citation_and_caveats():
    res = benchmarks.phase_success_rates("autoimmune")
    rates = res["rates_pct"]
    assert rates["therapeutic_group"] == "Autoimmune/Inflammation"
    assert rates["phase_1_to_2_pct"] == 69.8
    assert rates["phase_2_to_3_pct"] == 45.7      # the corrigendum's corrected column
    assert rates["phase_3_to_approval_pct"] == 63.7
    assert rates["phase_1_to_approval_pct"] == 15.1
    assert rates["development_paths"]["phase_1"] == 5086
    assert "PMID 29394327" in res["citation"] and "30445524" in res["citation"]
    assert res["caveats"] and res["basis"]
    assert res["biomarker_comparison"]["group"] == "All therapeutic groups"


def test_benchmark_oncology_biomarker_comparison():
    res = benchmarks.phase_success_rates("oncology")
    bio = res["biomarker_comparison"]
    assert bio["group"] == "Oncology"
    assert bio["with_biomarker"]["phase_1_to_approval_pct"] == 10.7
    assert bio["no_biomarker"]["phase_1_to_approval_pct"] == 1.6
    assert "not comparable" in res["biomarker_note"]


def test_benchmark_orphan_table_differs_and_warns():
    res = benchmarks.phase_success_rates("cns", orphan=True)
    assert res["rates_pct"]["phase_1_to_approval_pct"] == 5.0
    assert benchmarks.phase_success_rates("cns")["rates_pct"]["phase_1_to_approval_pct"] == 15.0
    assert "small" in res["orphan_note"]


def test_benchmark_refuses_to_invent_a_rate():
    res = benchmarks.phase_success_rates("respiratory")
    assert "error" in res
    assert "autoimmune" in res["available_groups"]
    assert "Do not estimate" in res["note"]
    # Ophthalmology has no orphan row in the paper, so the orphan table must not fake one.
    orphan = benchmarks.phase_success_rates("ophthalmology", orphan=True)
    assert "error" in orphan


def test_benchmark_omits_the_rows_the_paper_garbled():
    # Table 2's "All without oncology" row reports the same figure for Phase 2 to 3 and
    # Phase 2 to approval, which cannot both hold, so it is deliberately not shipped.
    assert "non_oncology" not in benchmarks.ALL_INDICATIONS
    assert "non_oncology" in benchmarks.ORPHAN  # the orphan table's equivalent row is sound


def test_group_hint_is_a_hint_and_admits_when_it_does_not_know():
    assert benchmarks.suggest_group("ulcerative colitis", "immune system disease") == "autoimmune"
    assert benchmarks.suggest_group("metastatic breast carcinoma") == "oncology"
    assert benchmarks.suggest_group("age-related macular degeneration") == "ophthalmology"
    assert benchmarks.suggest_group("") is None
    assert benchmarks.suggest_group("an indication nobody has named") is None


def test_benchmark_tool_reports_rates_as_json():
    payload = json.loads(tools.get_phase_success_rates.call({"therapeutic_group": "oncology"}))
    assert payload["rates_pct"]["phase_1_to_approval_pct"] == 3.4
    assert payload["durations"]["median_years_in_clinic"]["oncology"] == 13.1


# --------------------------------------------------------------------------- #
# Tools and the agent loop
# --------------------------------------------------------------------------- #

def test_targeting_mode_gets_both_tool_sets():
    names = [getattr(t, "name", None) or t["name"]
             for t in tools.build_tools(use_web_search=False, mode="targeting")]
    for expected in ("search_opentargets", "get_disease_profile", "get_disease_targets",
                     "get_target_profile", "get_disease_drugs", "get_phase_success_rates",
                     "search_clinical_trials", "search_pubmed"):
        assert expected in names
    assert "web_search" not in names


def test_targeting_tool_schemas_are_well_formed():
    schema = tools.get_disease_targets.to_dict()
    assert schema["name"] == "get_disease_targets"
    props = schema["input_schema"]["properties"]
    assert "efo_id" in props and "include_descendants" in props
    assert json.loads(tools.search_opentargets.call(
        {"query": "ulcerative colitis"}))["hits"][0]["id"] == UC


def test_targeting_run_uses_the_targeting_prompt_and_records_the_mode(monkeypatch):
    from pivotrx import agent

    tool_msg = SimpleNamespace(stop_reason="tool_use", content=[
        SimpleNamespace(type="tool_use", name="get_disease_targets", input={"efo_id": UC})])
    final_msg = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(
        type="text", text=f"# Report\n[Source] {TYK2} is associated with {UC}.")])
    captured = {}

    class FakeMessages:
        def tool_runner(self, **kw):
            captured.update(kw)
            sources.get_disease_targets(UC)  # simulate the tool running
            return iter([tool_msg, final_msg])

    fake = SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: fake)
    res = agent.target_indication("ulcerative colitis", target="TYK2", quiet=True)

    assert res.mode == "targeting"
    assert captured["model"] == "claude-sonnet-5-5"       # same default level
    assert captured["cache_control"] == {"type": "ephemeral"}  # same prompt caching
    system = captured["system"]
    assert "four gates" in system and "Unmet need" in system
    assert "never give a market size" in system.lower()
    first = captured["messages"][0]["content"]
    assert "ulcerative colitis" in first and "TYK2" in first
    # The identifiers the fake tool returned are not flagged, and the footer counts them.
    assert not any(res.unverified.values())
    assert "2 targets, 1 disease terms retrieved" in res.report


def test_targeting_run_keeps_the_spending_cap(monkeypatch):
    from pivotrx import agent

    def msg(n):
        usage = SimpleNamespace(input_tokens=0, output_tokens=40_000,
                                cache_creation_input_tokens=0, cache_read_input_tokens=0,
                                cache_creation=None,
                                server_tool_use=SimpleNamespace(web_search_requests=0))
        return SimpleNamespace(stop_reason="tool_use", model="claude-sonnet-5-5", usage=usage,
                               content=[SimpleNamespace(type="text", text=f"Note {n}."),
                                        SimpleNamespace(type="tool_use",
                                                        name="get_disease_targets",
                                                        input={"efo_id": UC})])

    class FakeMessages:
        def tool_runner(self, **kw):
            return iter([msg(n) for n in range(10)])

    fake = SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: fake)
    res = agent.target_indication("ulcerative colitis", max_cost=1.0, quiet=True)
    assert res.partial and res.cost == pytest.approx(1.2)
    assert "spending cap of $1.00" in res.report
    assert tools._wrap_up_note is None


def test_cli_rejects_both_a_drug_and_an_indication():
    from pivotrx import cli

    with pytest.raises(SystemExit):
        cli.main(["carbetocin", "--indication", "ulcerative colitis"])
    with pytest.raises(SystemExit):
        cli.main([])
    with pytest.raises(SystemExit):
        cli.main(["carbetocin", "--target", "TYK2"])
