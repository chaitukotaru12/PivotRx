"""Offline test of the Streamlit app with a fake agent. Skipped unless the app extra is
installed (pip install -e ".[app,dev]")."""

from pathlib import Path
from unittest import mock

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from pivotrx import agent  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "pivotrx" / "app" / "streamlit_app.py")


def fake_investigate(drug, *, on_progress=None, **kwargs):
    on_progress(agent.Progress("info", "starting"))
    on_progress(agent.Progress("tool", "x", tool="search_pubmed",
                               args={"query": f"{drug} phase 3"}, step=1))
    return agent.RunResult(report=f"# Report on {drug}\n\nCost was $4 million, not $5.",
                           tool_calls=1, unverified={}, stop_reason="end_turn")


def test_run_saves_and_shows_report(tmp_path, monkeypatch):
    monkeypatch.setenv("PIVOTRX_REPORTS", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    with mock.patch.object(agent, "investigate", side_effect=fake_investigate) as fake:
        at = AppTest.from_file(APP, default_timeout=30).run()
        assert not at.exception
        at.text_input[0].input("carbetocin")
        at.button[0].click().run()  # the form's Run button
        assert not at.exception
        assert fake.call_args.kwargs["effort"] == "high"
    saved = list(tmp_path.glob("carbetocin-*.md"))
    assert len(saved) == 1
    assert any("Report on carbetocin" in m.value for m in at.markdown)
    assert any("\\$4 million" in m.value for m in at.markdown)  # dollars not read as maths
    assert at.sidebar.button[0].label == saved[0].stem


def test_empty_drug_shows_error(tmp_path, monkeypatch):
    monkeypatch.setenv("PIVOTRX_REPORTS", str(tmp_path))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button[0].click().run()
    assert at.error and "drug name" in at.error[0].value
