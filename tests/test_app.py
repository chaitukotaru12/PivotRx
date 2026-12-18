"""Offline tests of the Streamlit app with a fake agent. Skipped unless the app extra is
installed (pip install -e ".[app,dev]")."""

from pathlib import Path
from unittest import mock

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from pivotrx import agent  # noqa: E402
from pivotrx.costs import Usage  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "pivotrx" / "app" / "streamlit_app.py")


def fake_investigate(drug, *, on_progress=None, **kwargs):
    on_progress(agent.Progress("info", "starting"))
    on_progress(agent.Progress("tool", "x", tool="search_pubmed",
                               args={"query": f"{drug} phase 3"}, step=1, cost=0.1))
    on_progress(agent.Progress("cost", "so far", step=1, cost=0.42))
    usage = Usage(input_tokens=1000, cache_read_tokens=9000, cost=0.42, requests=3)
    return agent.RunResult(report=f"# Report on {drug}\n\nCost was $4 million, not $5.",
                           tool_calls=1, unverified={"PMID": ["1"]}, stop_reason="end_turn",
                           trials=2, papers=5, usage=usage, model="claude-sonnet-5-5",
                           effort="medium", level="standard")


def fake_target(indication, *, target="", on_progress=None, **kwargs):
    on_progress(agent.Progress("tool", "x", tool="get_disease_targets",
                               args={"efo_id": "EFO_0000729"}, step=1, cost=0.1))
    usage = Usage(input_tokens=1000, cache_read_tokens=9000, cost=0.33, requests=3)
    subject = f"{indication} ({target})" if target else indication
    return agent.RunResult(report=f"# Targeting {subject}\n\n## 7. Scope and boundaries\n"
                                  "No market size or payer view is given.",
                           tool_calls=1, unverified={"gene": []}, stop_reason="end_turn",
                           trials=0, papers=3, usage=usage, model="claude-sonnet-5-5",
                           effort="medium", level="standard", mode="targeting")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PIVOTRX_REPORTS", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    # ui.REPORTS_DIR is read from the environment when the module is first imported, which in
    # a test run is during the first test, so point it at this test's folder as well.
    from pivotrx.app import ui
    monkeypatch.setattr(ui, "REPORTS_DIR", tmp_path)
    return tmp_path


def run_analysis(drug: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.text_input[0].input(drug)
    at.button[0].click().run()  # the form's Run analysis button
    assert not at.exception
    return at


def test_run_saves_and_shows_report(env):
    with mock.patch.object(agent, "investigate", side_effect=fake_investigate) as fake:
        at = run_analysis("carbetocin")
        kwargs = fake.call_args.kwargs
        assert kwargs["level"] == "standard"
        assert kwargs["effort"] is None and kwargs["max_cost"] is None
        assert kwargs["max_iterations"] == agent.DEFAULT_MAX_STEPS
    saved = list(env.glob("carbetocin-*.md"))
    assert len(saved) == 1 and saved[0].with_suffix(".json").exists()
    assert any("Report on carbetocin" in m.value for m in at.markdown)
    assert any("\\$4 million" in m.value for m in at.markdown)  # dollars not read as maths
    assert [m.value for m in at.metric] == ["1", "2", "5", "1", "$0.42"]
    meta = __import__("json").loads(saved[0].with_suffix(".json").read_text())
    assert meta["level"] == "standard" and meta["cost"] == 0.42 and not meta["partial"]


def test_library_lists_reports(env):
    with mock.patch.object(agent, "investigate", side_effect=fake_investigate):
        at = run_analysis("carbetocin")
    at.switch_page("views/library.py").run()
    assert not at.exception
    assert "carbetocin" in at.selectbox[-1].options[0]
    assert any("Report on carbetocin" in m.value for m in at.markdown)


def test_other_pages_load(env):
    at = AppTest.from_file(APP, default_timeout=30).run()
    for page in ("views/library.py", "views/methodology.py", "views/targeting.py"):
        at.switch_page(page).run()
        assert not at.exception


def test_targeting_page_runs_and_saves(env):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at = at.switch_page("views/targeting.py").run()
    assert not at.exception
    # The page states the boundary before anything is run.
    assert any("Not covered" in m.value for m in at.markdown)
    with mock.patch.object(agent, "target_indication", side_effect=fake_target) as fake:
        at.text_input[0].input("ulcerative colitis")
        at.text_input[1].input("TYK2")
        at.button[0].click().run()
        assert not at.exception
        kwargs = fake.call_args.kwargs
        assert kwargs["target"] == "TYK2" and kwargs["level"] == "standard"
    saved = list(env.glob("ulcerative-colitis*.md"))
    assert len(saved) == 1
    meta = __import__("json").loads(saved[0].with_suffix(".json").read_text())
    assert meta["mode"] == "targeting" and meta["target"] == "TYK2"
    assert any("Targeting ulcerative colitis (TYK2)" in m.value for m in at.markdown)


def test_empty_indication_shows_error(env):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at = at.switch_page("views/targeting.py").run()
    at.button[0].click().run()
    assert at.error and "indication" in at.error[0].value


def test_empty_drug_shows_error(env):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    assert at.error and "drug name" in at.error[0].value


def test_library_renders_formats_for_an_older_report(env, tmp_path):
    """A report saved before the HTML and PDF existed still gets them, so nobody has to
    go to a command line for a report that is already on disk."""
    from pivotrx.app import ui

    md = tmp_path / "older-report-2026-01-01.md"
    md.write_text("# Older report\n\nA finding [Source: PMID: 1].\n", encoding="utf-8")
    assert not md.with_suffix(".html").exists()

    at = AppTest.from_file(APP, default_timeout=30).run()
    at.switch_page("views/library.py").run()
    ui.render_report(md)

    assert md.with_suffix(".html").is_file()
