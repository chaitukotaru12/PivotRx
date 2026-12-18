"""Turn a report's markdown into a styled HTML page, and that page into a PDF.

The HTML is one self-contained file: the styling is embedded, so it opens correctly
from a folder, an email attachment or a USB stick with nothing else alongside it.

The CSS is deliberately plain (no flexbox, no grid, no web fonts) because the same
markup is used for the PDF, and the PDF engine understands only a subset of CSS.
"""

from __future__ import annotations

import datetime as dt
import html as html_mod
import logging
import re
import unicodedata
from pathlib import Path

from .app import branding

# Evidence labels the prompts require. Styled so a reader can see at a glance how much
# of a report is sourced and how much is the agent's own reasoning.
LABELS = {
    "Source": branding.PRIMARY,
    "Inference": branding.ACCENT,
    "Regulator": "#6B4FA8",
    "Company": "#8A6D1F",
}
_LABEL_RE = re.compile(r"\[(" + "|".join(LABELS) + r")(:[^\]]*)?\]")

DISCLAIMER = ("This is a research aid, not medical, regulatory or investment advice. "
              "Check key facts against the cited sources before you rely on them.")


def _stylesheet() -> str:
    b = branding
    return f"""
@page {{ size: a4; margin: 1.8cm 1.6cm 2.2cm 1.6cm; }}
body {{ font-family: {b.FONT}; color: {b.TEXT}; font-size: 10.5pt; line-height: 1.5;
        background: {b.BACKGROUND}; margin: 0; padding: 0; }}
.wrap {{ max-width: 46em; margin: 0 auto; padding: 0 1.5em 3em 1.5em; }}
.band {{ background: {b.PRIMARY}; color: #FFFFFF; padding: 14px 18px; margin-bottom: 22px; }}
.product {{ font-size: 15pt; font-weight: bold; }}
.tagline {{ font-size: 9pt; color: #D7E6EB; }}
h1 {{ font-size: 17pt; color: {b.PRIMARY_DARK}; line-height: 1.3;
      margin: 0 0 14px 0; padding-bottom: 8px; border-bottom: 2px solid {b.PRIMARY}; }}
h2 {{ font-size: 13pt; color: {b.PRIMARY_DARK}; margin: 22px 0 8px 0; }}
h3 {{ font-size: 11pt; color: {b.TEXT}; margin: 16px 0 6px 0; }}
p, li {{ margin: 0 0 8px 0; }}
ul, ol {{ margin: 0 0 10px 0; padding-left: 20px; }}
a {{ color: {b.PRIMARY}; }}
blockquote {{ background: {b.PANEL}; border-left: 3px solid {b.PRIMARY};
              margin: 12px 0; padding: 9px 12px; color: {b.MUTED}; font-size: 9.5pt; }}
blockquote p {{ margin: 0 0 4px 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 10px 0 14px 0; font-size: 9pt; }}
th {{ background: {b.PANEL}; color: {b.PRIMARY_DARK}; text-align: left;
      border: 1px solid {b.BORDER}; padding: 6px 8px; }}
td {{ border: 1px solid {b.BORDER}; padding: 6px 8px; vertical-align: top; }}
code {{ font-family: Courier, monospace; font-size: 9pt; background: {b.PANEL}; padding: 1px 3px; }}
pre {{ background: {b.PANEL}; border: 1px solid {b.BORDER}; padding: 9px; font-size: 8.5pt; }}
.lbl {{ font-size: 8pt; }}
.meta {{ background: {b.PANEL}; border: 1px solid {b.BORDER}; padding: 10px 12px;
         margin: 0 0 20px 0; font-size: 9pt; color: {b.MUTED}; }}
.meta b {{ color: {b.TEXT}; }}
.foot {{ margin-top: 26px; padding-top: 10px; border-top: 1px solid {b.BORDER};
         font-size: 8.5pt; color: {b.MUTED}; }}
"""


def _label_spans(body: str) -> str:
    """Colour the [Source: ...] / [Inference] / [Regulator] / [Company] labels."""
    def repl(m: re.Match[str]) -> str:
        colour = LABELS[m.group(1)]
        return f'<span class="lbl" style="color: {colour}">{m.group(0)}</span>'
    return _LABEL_RE.sub(repl, body)


def _meta_block(meta: dict | None) -> str:
    """The run's own details, so a reader knows what produced the report."""
    if not meta:
        return ""
    rows, mode = [], meta.get("mode")
    if mode:
        rows.append(("Mode", "Indication targeting" if mode == "targeting" else "Failure analysis"))
    for key, name in (("subject", "Subject"), ("drug", "Subject"), ("target", "Target or mechanism"),
                      ("level", "Level"), ("model", "Model"), ("created", "Run")):
        value = meta.get(key)
        if value and not any(name == r[0] for r in rows):
            rows.append((name, str(value)))
    cost = meta.get("cost_usd") or meta.get("cost")
    if cost:
        try:
            rows.append(("Estimated cost", f"US${float(cost):.2f}"))
        except (TypeError, ValueError):
            rows.append(("Estimated cost", str(cost)))
    if not rows:
        return ""
    inner = "<br />".join(f"<b>{html_mod.escape(k)}:</b> {html_mod.escape(v)}" for k, v in rows)
    return f'<div class="meta">{inner}</div>'


def report_html(report: str, *, subject: str = "", meta: dict | None = None) -> str:
    """A complete, self-contained HTML document for one report."""
    try:
        import markdown
    except ImportError as exc:                                    # pragma: no cover
        raise RuntimeError(
            "Rendering a report as HTML needs the 'markdown' package. "
            "Install it with: pip install markdown"
        ) from exc

    body = markdown.markdown(report, extensions=["tables", "sane_lists"])
    body = _label_spans(body)
    title = subject or branding.PRODUCT
    company = f" &middot; {html_mod.escape(branding.COMPANY)}" if branding.COMPANY else ""
    contact = f" &middot; {html_mod.escape(branding.CONTACT)}" if branding.CONTACT else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{html_mod.escape(title)}</title>
<style>{_stylesheet()}</style>
</head>
<body>
<div class="band">
  <div class="product">{html_mod.escape(branding.PRODUCT)}</div>
  <div class="tagline">{html_mod.escape(branding.TAGLINE)}</div>
</div>
<div class="wrap">
{_meta_block(meta)}
{body}
<div class="foot">
  {html_mod.escape(DISCLAIMER)}<br />
  Generated by {html_mod.escape(branding.PRODUCT)} on
  {dt.date.today().strftime("%d %B %Y")}{company}{contact}
</div>
</div>
</body>
</html>
"""


# The PDF engine draws with the standard PDF fonts, which cover Latin-1 and no more.
# A clinical report is full of characters outside it, above all the true minus sign in
# "-15.6", which would come out as a blank box and quietly turn a negative result into a
# positive-looking one. So these are swapped for characters the engine can draw. The HTML
# keeps the originals: a browser has the glyphs.
PDF_SWAPS = {
    "\u2212": "-",    # minus sign
    "\u2013": "-",    # en dash
    "\u2014": "--",   # em dash
    "\u2018": "\'", "\u2019": "\'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...",  # ellipsis
    "\u2264": "&lt;=", "\u2265": "&gt;=",
    "\u2260": "!=", "\u2248": "~",
    "\u00d7": "x",    # multiplication sign
    "\u2192": "-&gt;", "\u2190": "&lt;-",
    "\u03bc": "\u00b5",  # Greek mu to the micro sign, which Latin-1 has
    "\u03b1": "alpha", "\u03b2": "beta", "\u03b3": "gamma", "\u03b4": "delta",
    "\u03ba": "kappa", "\u03bb": "lambda", "\u03c3": "sigma", "\u03c7": "chi",
    "\u2191": "up", "\u2193": "down", "\u2020": "+", "\u2022": "-",
}


def pdf_safe(html: str) -> str:
    """Replace characters the PDF fonts cannot draw, so no figure is lost to a blank box."""
    for bad, good in PDF_SWAPS.items():
        html = html.replace(bad, good)
    out = []
    for ch in html:
        try:
            ch.encode("cp1252")
        except UnicodeEncodeError:
            # Strip accents and the like down to plain letters; drop what has no equivalent
            # rather than leave a box the reader would have to guess at.
            ch = "".join(c for c in unicodedata.normalize("NFKD", ch)
                         if not unicodedata.combining(c) and _drawable(c))
        out.append(ch)
    return "".join(out)


def _drawable(ch: str) -> bool:
    try:
        ch.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


def html_to_pdf(html: str, path: str | Path) -> Path:
    """Write the HTML out as a PDF. Needs the optional 'pdf' extra."""
    try:
        from xhtml2pdf import pisa
    except ImportError as exc:
        raise RuntimeError(
            "Saving a report as PDF needs the optional PDF support. "
            'Install it with: pip install -e ".[pdf]"'
        ) from exc

    # The engine logs about CSS it does not implement (border-collapse and the like).
    # That is cosmetic and not something a user can act on, so it stays out of the console.
    logging.getLogger("xhtml2pdf").setLevel(logging.ERROR)
    logging.getLogger("xhtml2pdf.context").setLevel(logging.ERROR)

    html = pdf_safe(html)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as fh:
        status = pisa.CreatePDF(html, dest=fh, encoding="utf-8")
    if status.err:
        out.unlink(missing_ok=True)
        raise RuntimeError(f"The PDF engine reported {status.err} error(s) for this report.")
    return out


def pdf_available() -> bool:
    """Whether this install can write PDFs, so callers can offer the option honestly."""
    try:
        import xhtml2pdf  # noqa: F401
    except ImportError:
        return False
    return True
