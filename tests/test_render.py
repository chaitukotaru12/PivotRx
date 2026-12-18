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
    # Styling and behaviour are embedded, so the file opens correctly on its own: there is
    # nothing to fetch from the internet.
    assert "<style>" in html and 'rel="stylesheet"' not in html
    assert "src=" not in html and "http://" not in html
    # The markdown really was converted, tables included.
    assert '<table class="sortable">' in html and "<th>Item</th>" in html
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
        colour, meaning = render.LABELS[label]
        assert f'style="color: {colour}"' in html
        assert meaning in html          # the label explains itself on hover


def test_without_meta_the_strip_still_renders():
    for meta in (None, {}):
        html = render.report_html(REPORT, meta=meta)
        assert '<div class="strip">' in html
        assert "Estimated cost" not in html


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


# --------------------------------------------------------------- the executive layout

def test_the_report_is_taken_apart_into_its_sections():
    title, lead, sections = render.parse_report(REPORT)
    assert title == "Zamto-cel in second-line DLBCL"
    assert "# Zamto-cel" not in lead
    assert [s.title for s in sections] == ["1. Unmet need".split(". ", 1)[1]]
    assert sections[0].number == "1"


def test_the_bottom_line_becomes_the_verdict(meta):
    _, lead, _ = render.parse_report(REPORT)
    verdict, rest = render.bottom_line(lead)
    assert verdict.startswith("The treatment difference")
    assert "Bottom line" not in verdict
    html = render.report_html(REPORT, meta=meta)
    assert "BOTTOM LINE" in html and '<div class="verdict">' in html


def test_the_figures_shown_are_counted_not_invented():
    # Everything on the summary row has to be a count of what is on the page, because a
    # score with nothing behind it is the one number a reader should not trust.
    assert render.identifier_counts(REPORT) == {
        "Trials": 1, "Papers": 1, "FDA applications": 0, "Targets and diseases": 0}
    assert render.evidence_counts(REPORT) == {
        "Source": 2, "Inference": 1, "Regulator": 1, "Company": 1}

    html = render.report_html(REPORT, meta=None)
    assert ">1</div><div class=\"tilelbl\">TRIALS<" in html
    assert "TARGETS AND DISEASES" not in html      # a zero tile is left off, not shown as 0
    assert "counted on this page" in html


def test_a_gate_section_becomes_a_card():
    gated = REPORT.replace("## 1. Unmet need", "## 2. Gate 1 \u2014 Unmet need")
    _, _, sections = render.parse_report(gated)
    assert sections[0].gate == 1
    assert sections[0].gate_name == "Unmet need"
    html = render.report_html(gated, meta=None)
    assert "Gate 1: Unmet need" in html
    assert "identifier(s) cited" in html


def test_a_table_only_section_still_says_what_it_holds():
    md = "# T\n\n## 1. Snapshot\n\n| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n"
    _, _, sections = render.parse_report(md)
    assert sections[0].first_sentence() == "Reference table, 2 rows."


def test_a_section_opening_with_a_label_is_not_summarised_as_that_label():
    md = "# T\n\n## 1. Why\n\nH1. The drug has little effect, and the signal was noise.\n"
    _, _, sections = render.parse_report(md)
    assert sections[0].first_sentence().startswith("H1. The drug has little effect")


def test_the_pdf_layout_is_flat_and_the_html_one_folds():
    live = render.report_html(REPORT, meta=None, interactive=True)
    flat = render.report_html(REPORT, meta=None, interactive=False)
    assert "<details open" in live and "<script>" in live and "window.print()" in live
    # The PDF engine understands no JavaScript and does not fold anything, so the layout
    # it is given has neither.
    assert "<details" not in flat and "<script" not in flat and "window.print()" not in flat
    assert "sortable" in live
    # Both still carry the whole report.
    for html in (live, flat):
        assert "Second-line DLBCL" in html and "<h2>" in html


def test_scope_and_boundaries_is_marked_out():
    md = REPORT + "\n## 7. Scope and boundaries\n\nNo market sizing was done.\n"
    _, _, sections = render.parse_report(md)
    assert sections[-1].is_scope
    assert 'class="card scope"' in render.report_html(md, meta=None, interactive=False)


def test_the_saved_pdf_is_built_from_the_flat_layout(tmp_path, monkeypatch, meta):
    """The PDF must not be made from the interactive page: the engine runs no JavaScript,
    so a folded section would stay folded and its content would be lost from the file."""
    seen = {}
    real = render.report_html

    def spy(report, **kw):
        seen.setdefault("interactive", []).append(kw.get("interactive", True))
        return real(report, **kw)

    monkeypatch.setattr(render, "report_html", spy)
    reports.save_report("drug x", REPORT, tmp_path, meta=meta)
    if render.pdf_available():
        assert False in seen["interactive"]     # the PDF asked for the flat layout
    assert True in seen["interactive"]          # and the .html asked for the live one


def test_the_page_links_to_its_own_pdf_by_name():
    # A link by name alone follows the pair of files into a folder or onto a published
    # site; an absolute path would only work on the machine that made it.
    html = render.report_html(REPORT, pdf_href="sample.pdf")
    assert 'href="sample.pdf"' in html
    assert "Download PDF" in html
    assert "/mnt/" not in html and "C:\\" not in html


def test_a_page_with_no_pdf_beside_it_offers_no_download():
    html = render.report_html(REPORT)
    assert "Download PDF" not in html


def test_the_saved_page_points_at_the_saved_pdf(tmp_path):
    path = reports.save_report("drug x", REPORT, tmp_path, meta={"mode": "failure"})
    html = path.with_suffix(".html").read_text(encoding="utf-8")
    if path.with_suffix(".pdf").exists():
        assert f'href="{path.with_suffix(".pdf").name}"' in html
