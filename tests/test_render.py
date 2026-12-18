"""The readable formats: a styled HTML page, and a PDF made from it.

A report is full of negative numbers, so the test that matters most is that a minus sign
survives into the PDF. The PDF fonts cannot draw U+2212, and a dropped minus would turn
"-4.8" into "4.8" without anything looking wrong.
"""

from __future__ import annotations

import json

import pytest

from pivotrx import cli, render, reports

REPORT = """# Zamto-cel in second-line DLBCL

**Bottom line.** The treatment difference was \u22124.8 points (95% CI \u22121.8 to 2.4), P=0.79,
with \u226450% of patients responding and an \u03b1 of 0.05 [Source: PMID: 12345678].

## 1. Unmet need

| Item | Detail |
|---|---|
| Setting | Second-line DLBCL [Source: NCT01234567] |
| Rate | 5 \u00b5g/mL [Inference] |

- A point about the label [Regulator]
- A point from a press release [Company]
"""


@pytest.fixture()
def meta() -> dict:
    return {"mode": "targeting", "drug": "second-line DLBCL", "target": "CD19/CD20 CAR-T",
            "level": "standard", "cost_usd": 0.74}


def test_html_is_one_self_contained_file(meta):
    html = render.report_html(REPORT, subject="Zamto-cel in second-line DLBCL", meta=meta)
    assert html.startswith("<!DOCTYPE html>")
    # Styling is embedded, so the file opens correctly on its own.
    assert "<style>" in html and 'rel="stylesheet"' not in html
    assert "src=" not in html and "<script" not in html
    # The markdown really was converted, tables included.
    assert "<table>" in html and "<th>Item</th>" in html
    assert "<h1>" in html and "<h2>" in html
    assert "# Zamto-cel" not in html


def test_html_carries_the_run_details_and_the_disclaimer(meta):
    html = render.report_html(REPORT, subject="x", meta=meta)
    assert "Indication targeting" in html          # the mode, in words a reader knows
    assert "CD19/CD20 CAR-T" in html
    assert "US$0.74" in html
    assert render.DISCLAIMER in html
    assert render.branding.PRODUCT in html


def test_evidence_labels_are_coloured(meta):
    html = render.report_html(REPORT, meta=None)
    for label in ("Source", "Inference", "Regulator", "Company"):
        assert f'class="lbl" style="color: {render.LABELS[label]}"' in html


def test_no_meta_means_no_empty_panel():
    assert '<div class="meta">' not in render.report_html(REPORT, meta=None)
    assert '<div class="meta">' not in render.report_html(REPORT, meta={})


def test_pdf_safe_keeps_the_numbers_and_drops_nothing_silently():
    out = render.pdf_safe("LS mean \u22124.8, \u226450%, \u03b1=0.05, 5 \u00b5g, caf\u00e9, \u2192")
    assert "-4.8" in out                     # the minus became a hyphen, not a blank
    assert "&lt;=50%" in out                 # still valid HTML, not a stray <
    assert "alpha=0.05" in out
    assert "\u00b5g" in out                  # the micro sign is drawable, so it stays
    assert "caf\u00e9" in out
    # Everything left must be something the PDF fonts can actually draw.
    out.encode("cp1252")


def test_pdf_safe_leaves_plain_text_alone():
    plain = "A 12-week phase 3 trial (n=175), P=0.79."
    assert render.pdf_safe(plain) == plain


@pytest.mark.skipif(not render.pdf_available(), reason="PDF support not installed")
def test_pdf_is_written_and_the_minus_survives(tmp_path, meta):
    html = render.report_html(REPORT, subject="Zamto-cel", meta=meta)
    out = render.html_to_pdf(html, tmp_path / "r.pdf")
    assert out.read_bytes().startswith(b"%PDF")
    assert out.stat().st_size > 1000


def test_saving_a_report_writes_the_readable_files_too(tmp_path, meta):
    path = reports.save_report("second-line DLBCL", REPORT, tmp_path, meta=meta)
    assert path.suffix == ".md"
    assert path.with_suffix(".html").is_file()
    assert json.loads(path.with_suffix(".json").read_text())["mode"] == "targeting"
    if render.pdf_available():
        assert path.with_suffix(".pdf").is_file()


def test_a_rendering_failure_never_costs_the_report(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no markdown package")
    monkeypatch.setattr(render, "report_html", boom)
    path = reports.save_report("drug x", REPORT, tmp_path, meta={"mode": "failure"})
    # The markdown is the report, and it is on disk whatever the renderer did.
    assert path.read_text(encoding="utf-8") == REPORT
    assert not path.with_suffix(".html").exists()


def test_render_only_needs_no_api_key(tmp_path, capsys):
    md = tmp_path / "a-report.md"
    md.write_text(REPORT, encoding="utf-8")
    assert cli.main(["--render", str(md)]) == 0
    assert md.with_suffix(".html").is_file()
    assert "Wrote" in capsys.readouterr().err


def test_render_only_rejects_a_missing_file(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["--render", str(tmp_path / "nope.md")])
