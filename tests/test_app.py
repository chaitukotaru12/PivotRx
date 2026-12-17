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


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PIVOTRX_REPORTS", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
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
    for page in ("views/library.py", "views/methodology.py"):
        at.switch_page(page).run()
        assert not at.exception


def test_empty_drug_shows_error(env):
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    assert at.error and "drug name" in at.error[0].value
