"""Turn a report's markdown into a styled report, as an HTML page and as a PDF.

The markdown the agent writes is one long document. Read straight through it is a wall of
text, so it is taken apart here and laid out: the verdict first, then what the evidence
base actually consists of, then the sections as cards, with the sources at the back.

Two rules govern this module.

Nothing is invented. Every figure shown comes from counting what is in the report. There
are no scores, ratings or gauges, because the agent does not produce them and a number
with nothing behind it would be the one thing a reader should not trust.

One structure, two outputs. The HTML is interactive (sections fold, tables sort). The PDF
is the same layout, flattened, because the PDF engine understands only a subset of CSS and
no JavaScript at all.
"""

from __future__ import annotations

import datetime as dt
import html as html_mod
import logging
import re
import unicodedata
from pathlib import Path

from .app import branding

# Evidence labels the prompts require, with what each one means to a reader.
LABELS = {
    "Source": (branding.PRIMARY, "Stated by a paper, registry or database"),
    "Inference": (branding.ACCENT, "The agent's own reasoning, not a cited claim"),
    "Regulator": ("#6B4FA8", "Stated by a regulator, such as the FDA or the EMA"),
    "Company": ("#8A6D1F", "Stated by the sponsor, usually in a press release"),
}
_LABEL_RE = re.compile(r"\[(" + "|".join(LABELS) + r")(:[^\]]*)?\]")

# What the report cites, counted off the page. Each pattern matches an identifier the
# evidence rules require the agent to write out in full.
IDENTIFIERS = {
    "Trials": re.compile(r"\bNCT\d{8}\b"),
    "Papers": re.compile(r"\bPMID:?\s*\d{6,8}\b", re.IGNORECASE),
    "FDA applications": re.compile(r"\b(?:NDA|ANDA|BLA)[-\s]?\d{6}\b", re.IGNORECASE),
    "Targets and diseases": re.compile(r"\b(?:ENSG\d{11}|EFO_\d{7}|MONDO_\d{7})\b"),
}

SECTION_RE = re.compile(r"^##\s+(.*)$", re.MULTILINE)
GATE_RE = re.compile(r"Gate\s*(\d)\s*[-\u2014\u2013:]+\s*(.+)", re.IGNORECASE)

DISCLAIMER = ("This is a research aid, not medical, regulatory or investment advice. "
              "Check key facts against the cited sources before you rely on them.")


# --------------------------------------------------------------------------- parsing

class Section:
    """One '## ' section of the report."""

    def __init__(self, heading: str, body: str) -> None:
        self.heading = heading.strip()
        self.body = body.strip()
        self.number, self.title = self._split_number(self.heading)
        gate = GATE_RE.search(self.title)
        self.gate = int(gate.group(1)) if gate else None
        self.gate_name = gate.group(2).strip() if gate else ""

    @staticmethod
    def _split_number(heading: str) -> tuple[str, str]:
        m = re.match(r"^(\d+)\.\s*(.*)$", heading)
        return (m.group(1), m.group(2)) if m else ("", heading)

    @property
    def anchor(self) -> str:
        return "s-" + re.sub(r"[^a-z0-9]+", "-", self.heading.lower()).strip("-")[:40]

    @property
    def is_sources(self) -> bool:
        return self.title.lower().startswith("sources")

    @property
    def is_scope(self) -> bool:
        low = self.title.lower()
        return low.startswith(("scope and boundaries", "what this analysis does not"))

    def first_sentence(self, limit: int = 240) -> str:
        """The section's opening claim, for its card on the summary page."""
        text = _plain(self.body)
        if not text:
            # A section that is nothing but a table still has to say what it holds.
            rows = [ln for ln in self.body.splitlines()
                    if ln.strip().startswith("|") and not set(ln.strip()) <= set("|- ")]
            return f"Reference table, {max(len(rows) - 1, 0)} rows." if rows else ""
        # Keep taking sentences until there is something worth reading: a section can open
        # with a label such as "H1." that tells a reader nothing on its own.
        out = ""
        for part in re.split(r"(?<=[.!?])\s+", text):
            out = f"{out} {part}".strip()
            if len(out) >= 60 or len(out) >= limit:
                break
        return out if len(out) <= limit else out[:limit].rsplit(" ", 1)[0] + "..."


def _plain(markdown_text: str) -> str:
    """Markdown stripped back to readable prose, for a one-line summary."""
    text = re.sub(r"^\s*\|.*$", "", markdown_text, flags=re.MULTILINE)   # drop tables
    text = re.sub(r"^\s*[#>*\-]+\s*", "", text, flags=re.MULTILINE)      # drop markers
    text = _LABEL_RE.sub("", text)                                       # drop labels
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)                 # links to text
    text = re.sub(r"[*_`]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_report(report: str) -> tuple[str, str, list[Section]]:
    """Split a report into its title, its opening text and its '## ' sections."""
    title = ""
    m = re.match(r"^#\s+(.*)$", report.strip(), re.MULTILINE)
    if m and report.strip().startswith("#"):
        title = m.group(1).strip()
        report = report.strip()[m.end():]
    heads = list(SECTION_RE.finditer(report))
    lead = report[:heads[0].start()] if heads else report
    sections = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(report)
        sections.append(Section(h.group(1), report[h.end():end]))
    return title, lead.strip(), sections


def evidence_counts(report: str) -> dict[str, int]:
    """How many claims carry each evidence label. Counted, never estimated."""
    counts = {name: 0 for name in LABELS}
    for m in _LABEL_RE.finditer(report):
        counts[m.group(1)] += 1
    return counts


def identifier_counts(report: str) -> dict[str, int]:
    """How many distinct trials, papers and the like the report cites."""
    return {name: len({m.group(0).upper().replace(" ", "")
                       for m in pat.finditer(report)})
            for name, pat in IDENTIFIERS.items()}


def bottom_line(lead: str) -> tuple[str, str]:
    """The '**Bottom line.**' paragraph, split from any note above it."""
    for para in lead.split("\n\n"):
        if re.match(r"^\s*\*\*Bottom line", para, re.IGNORECASE):
            rest = lead.replace(para, "").strip()
            return re.sub(r"^\s*\*\*Bottom line\.?\*\*\s*", "", para.strip()), rest
    return "", lead


# --------------------------------------------------------------------------- styling

def _stylesheet() -> str:
    b = branding
    return f"""
@page {{ size: a4; margin: 1.5cm 1.4cm 1.8cm 1.4cm; }}
body {{ font-family: {b.FONT}; color: {b.TEXT}; font-size: 10pt; line-height: 1.5;
        background: {b.BACKGROUND}; margin: 0; padding: 0; }}
.wrap {{ max-width: 52em; margin: 0 auto; padding: 0 1.4em 3em 1.4em; }}
.band {{ background: {b.PRIMARY}; color: #FFFFFF; padding: 13px 18px; }}
.product {{ font-size: 15pt; font-weight: bold; }}
.tagline {{ font-size: 8.5pt; color: #CFE2E8; }}
h1 {{ font-size: 16pt; color: {b.PRIMARY_DARK}; line-height: 1.3; margin: 18px 0 4px 0; }}
h2 {{ font-size: 12pt; color: {b.PRIMARY_DARK}; margin: 0; }}
h3 {{ font-size: 10.5pt; color: {b.TEXT}; margin: 14px 0 5px 0; }}
p, li {{ margin: 0 0 7px 0; }}
ul, ol {{ margin: 0 0 9px 0; padding-left: 19px; }}
a {{ color: {b.PRIMARY}; text-decoration: none; }}
.kicker {{ font-size: 8pt; color: {b.MUTED}; letter-spacing: 1px; margin: 0 0 3px 0; }}
.strip {{ color: {b.MUTED}; font-size: 8.5pt; margin: 0 0 16px 0;
          padding-bottom: 10px; border-bottom: 2px solid {b.PRIMARY}; }}
.verdict {{ background: {b.PANEL}; border-left: 4px solid {b.PRIMARY};
            padding: 13px 16px; margin: 0 0 16px 0; font-size: 10.5pt; }}
.verdict .kicker {{ color: {b.PRIMARY_DARK}; font-weight: bold; }}
.tiles {{ width: 100%; border-collapse: collapse; margin: 0 0 16px 0; }}
.tiles td {{ width: 25%; background: {b.PANEL}; border: 3px solid #FFFFFF;
             padding: 9px 11px; text-align: center; }}
.tilenum {{ font-size: 17pt; font-weight: bold; color: {b.PRIMARY_DARK}; }}
.tilelbl {{ font-size: 7.5pt; color: {b.MUTED}; }}
.mixbar {{ width: 100%; border-collapse: collapse; margin: 0 0 5px 0; }}
.mixbar td {{ height: 13px; font-size: 1pt; padding: 0; }}
.mixkey {{ font-size: 8pt; color: {b.MUTED}; margin: 0 0 16px 0; }}
.cards {{ width: 100%; border-collapse: collapse; margin: 0 0 8px 0; }}
.cards td {{ width: 50%; vertical-align: top; border: 4px solid #FFFFFF;
             background: {b.PANEL}; padding: 10px 12px; }}
.gatename {{ font-size: 10pt; font-weight: bold; color: {b.PRIMARY_DARK}; margin: 0 0 4px 0; }}
.gatetake {{ font-size: 8.5pt; color: {b.TEXT}; margin: 0 0 6px 0; }}
.gatecite {{ font-size: 7.5pt; color: {b.MUTED}; }}
.card {{ border: 1px solid {b.BORDER}; border-top: 3px solid {b.PRIMARY};
         margin: 0 0 14px 0; padding: 12px 15px; }}
.card .num {{ color: {b.PRIMARY}; font-weight: bold; }}
.scope {{ border-top-color: {b.ACCENT}; background: #FFF9F4; }}
summary {{ cursor: pointer; }}
summary::-webkit-details-marker {{ color: {b.PRIMARY}; }}
blockquote {{ background: {b.PANEL}; border-left: 3px solid {b.BORDER};
              margin: 10px 0; padding: 8px 11px; color: {b.MUTED}; font-size: 9pt; }}
blockquote p {{ margin: 0 0 3px 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 9px 0 12px 0; font-size: 8.5pt; }}
th {{ background: {b.PRIMARY}; color: #FFFFFF; text-align: left;
      border: 1px solid {b.PRIMARY}; padding: 6px 8px; font-weight: bold; }}
td {{ border: 1px solid {b.BORDER}; padding: 5px 8px; vertical-align: top; }}
code {{ font-family: Courier, monospace; font-size: 8.5pt; background: {b.PANEL}; padding: 1px 3px; }}
.lbl {{ font-size: 7.5pt; }}
.toc {{ font-size: 8.5pt; margin: 0 0 16px 0; }}
.toc a {{ color: {b.PRIMARY}; }}
.foot {{ margin-top: 22px; padding-top: 9px; border-top: 1px solid {b.BORDER};
         font-size: 8pt; color: {b.MUTED}; }}
.noprint {{ margin: 0 0 14px 0; }}
.btn {{ background: {b.PRIMARY}; color: #FFFFFF; border: 0; padding: 7px 13px;
        font-size: 9pt; cursor: pointer; }}
.btnlink {{ display: inline-block; text-decoration: none; margin-right: 6px; }}
@media print {{ .noprint {{ display: none; }} }}
"""

SORT_JS = """
document.querySelectorAll('table.sortable th').forEach(function (th) {
  th.title = 'Click to sort';
  th.addEventListener('click', function () {
    var table = th.closest('table'), body = table.tBodies[0];
    var i = Array.prototype.indexOf.call(th.parentNode.children, th);
    var up = table.getAttribute('data-dir') !== 'up';
    table.setAttribute('data-dir', up ? 'up' : 'down');
    var rows = Array.prototype.slice.call(body.rows);
    rows.sort(function (a, b) {
      var x = (a.cells[i] || {}).innerText || '', y = (b.cells[i] || {}).innerText || '';
      var nx = parseFloat(x.replace(/[^0-9.\\-]/g, '')), ny = parseFloat(y.replace(/[^0-9.\\-]/g, ''));
      if (!isNaN(nx) && !isNaN(ny)) { return up ? nx - ny : ny - nx; }
      return up ? x.localeCompare(y) : y.localeCompare(x);
    });
    rows.forEach(function (r) { body.appendChild(r); });
  });
});
"""


# ------------------------------------------------------------------------ components

def _md(text: str) -> str:
    """Markdown to HTML, with the evidence labels coloured and tables made sortable."""
    try:
        import markdown
    except ImportError as exc:                                        # pragma: no cover
        raise RuntimeError("Rendering a report needs the 'markdown' package. "
                           "Install it with: pip install markdown") from exc
    out = markdown.markdown(text, extensions=["tables", "sane_lists"])
    out = out.replace("<table>", '<table class="sortable">')

    def label(m: re.Match[str]) -> str:
        colour, meaning = LABELS[m.group(1)]
        return (f'<span class="lbl" style="color: {colour}" title="{meaning}">'
                f"{m.group(0)}</span>")
    return _LABEL_RE.sub(label, out)


def _esc(text: str) -> str:
    return html_mod.escape(str(text))


def _meta_strip(meta: dict | None) -> str:
    """One line of run details, rather than a panel that pushes the verdict down."""
    bits = []
    if meta:
        mode = meta.get("mode")
        if mode:
            bits.append("Indication targeting" if mode == "targeting" else "Failure analysis")
        if meta.get("target"):
            bits.append(f"Target or mechanism: {meta['target']}")
        if meta.get("level"):
            bits.append(f"{meta['level'].title()} level")
        cost = meta.get("cost_usd") or meta.get("cost")
        if cost:
            try:
                bits.append(f"Estimated cost US${float(cost):.2f}")
            except (TypeError, ValueError):
                pass
    bits.append(dt.date.today().strftime("%d %B %Y"))
    return f'<div class="strip">{_esc(" &middot; ".join(bits))}</div>'.replace(
        "&amp;middot;", "&middot;")


def _verdict(text: str) -> str:
    if not text:
        return ""
    return (f'<div class="verdict"><div class="kicker">BOTTOM LINE</div>{_md(text)}</div>')


def _tiles(report: str) -> str:
    """What the report cites, counted. Four tiles, so the row stays even."""
    counts = {k: v for k, v in identifier_counts(report).items() if v}
    ev = evidence_counts(report)
    sourced = ev["Source"] + ev["Regulator"] + ev["Company"]
    if sourced:
        counts["Cited claims"] = sourced
    if not counts:
        return ""
    width = 100 // len(counts)
    cells = "".join(
        f'<td style="width: {width}%"><div class="tilenum">{n}</div>'
        f'<div class="tilelbl">{_esc(name.upper())}</div></td>'
        for name, n in counts.items())
    return f'<table class="tiles"><tr>{cells}</tr></table>'


def _evidence_mix(report: str) -> str:
    """A bar showing how much of the report is cited and how much is the agent's own
    reasoning. This is a count of the labels on the page, not a quality score."""
    counts = evidence_counts(report)
    total = sum(counts.values())
    if not total:
        return ""
    cells, key = [], []
    for name, n in counts.items():
        if not n:
            continue
        colour = LABELS[name][0]
        cells.append(f'<td style="width: {n * 100 // total}%; background: {colour}">&nbsp;</td>')
        key.append(f'<span style="color: {colour}">&#9632;</span> {n} {_esc(name.lower())}')
    return (f'<table class="mixbar"><tr>{"".join(cells)}</tr></table>'
            f'<div class="mixkey">{" &nbsp; ".join(key)} '
            f"&nbsp; (claims by where they come from, counted on this page)</div>")


def _cards(sections: list[Section]) -> str:
    """The gates, or the main sections, two to a row with their opening claim."""
    picks = [s for s in sections if s.gate] or [
        s for s in sections if not s.is_sources and not s.is_scope and s.number][:4]
    if not picks:
        return ""
    rows, pair = [], []
    for s in picks:
        cites = sum(len(set(p.findall(s.body))) for p in IDENTIFIERS.values())
        name = f"Gate {s.gate}: {s.gate_name}" if s.gate else s.title
        pair.append(
            f'<td><div class="gatename">{_esc(name)}</div>'
            f'<div class="gatetake">{_esc(s.first_sentence())}</div>'
            f'<div class="gatecite">{cites} identifier(s) cited &middot; '
            f'<a href="#{s.anchor}">read the detail</a></div></td>')
        if len(pair) == 2:
            rows.append(f"<tr>{''.join(pair)}</tr>")
            pair = []
    if pair:
        pair.append("<td>&nbsp;</td>")
        rows.append(f"<tr>{''.join(pair)}</tr>")
    return f'<table class="cards">{"".join(rows)}</table>'


def _contents(sections: list[Section]) -> str:
    links = " &nbsp;|&nbsp; ".join(
        f'<a href="#{s.anchor}">{_esc(s.number + ". " + s.title if s.number else s.title)}</a>'
        for s in sections)
    return f'<div class="toc">{links}</div>' if links else ""


def _sections(sections: list[Section], interactive: bool) -> str:
    """Each section as a card. In the HTML they fold; in the PDF they are plain blocks."""
    out = []
    for s in sections:
        klass = "card scope" if s.is_scope else "card"
        num = f'<span class="num">{_esc(s.number)}.</span> ' if s.number else ""
        head = f"{num}{_esc(s.title)}"
        # Everything is open on arrival: folding is for putting things away, not hiding them.
        if interactive:
            out.append(f'<details open class="{klass}" id="{s.anchor}">'
                       f"<summary><h2>{head}</h2></summary>{_md(s.body)}</details>")
        else:
            out.append(f'<div class="{klass}" id="{s.anchor}">'
                       f"<h2>{head}</h2>{_md(s.body)}</div>")
    return "".join(out)


# ---------------------------------------------------------------------------- output

def report_html(report: str, *, subject: str = "", meta: dict | None = None,
                interactive: bool = True, pdf_href: str = "") -> str:
    """A complete, self-contained report page. interactive=False flattens it for the PDF.

    pdf_href adds a link to the PDF of the same report. Give it relative (just the file
    name), so it works both from a folder and from a published page."""
    title, lead, sections = parse_report(report)
    verdict, rest = bottom_line(lead)
    company = f" &middot; {_esc(branding.COMPANY)}" if branding.COMPANY else ""
    contact = f" &middot; {_esc(branding.CONTACT)}" if branding.CONTACT else ""
    head_title = title or subject or branding.PRODUCT
    download = (f'<a class="btn btnlink" href="{_esc(pdf_href)}">Download PDF</a> '
                if pdf_href else "")
    tools = (f'<div class="noprint">{download}'
             '<button class="btn" onclick="window.print()">'
             "Print this page</button></div>") if interactive else ""
    script = f"<script>{SORT_JS}</script>" if interactive else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc(head_title)}</title>
<style>{_stylesheet()}</style>
</head>
<body>
<div class="band">
  <div class="product">{_esc(branding.PRODUCT)}</div>
  <div class="tagline">{_esc(branding.TAGLINE)}</div>
</div>
<div class="wrap">
{tools}
<h1>{_esc(head_title)}</h1>
{_meta_strip(meta)}
{_verdict(verdict)}
{_tiles(report)}
{_evidence_mix(report)}
{_cards(sections)}
{_contents(sections)}
{_md(rest) if rest.strip() else ""}
{_sections(sections, interactive)}
<div class="foot">
  {_esc(DISCLAIMER)}<br />
  Generated by {_esc(branding.PRODUCT)} on
  {dt.date.today().strftime("%d %B %Y")}{company}{contact}
</div>
</div>
{script}
</body>
</html>
"""


# The PDF engine draws with the standard PDF fonts, which cover Latin-1 and no more.
# A clinical report is full of characters outside it, above all the true minus sign in
# "-15.6", which would come out as a blank box and quietly turn a negative result into a
# positive-looking one. So these are swapped for characters the engine can draw. The HTML
# keeps the originals: a browser has the glyphs.
PDF_SWAPS = {
    "\u2212": "-", "\u2013": "-", "\u2014": "--",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...", "\u2264": "&lt;=", "\u2265": "&gt;=",
    "\u2260": "!=", "\u2248": "~", "\u00d7": "x",
    "\u2192": "-&gt;", "\u2190": "&lt;-",
    "\u03bc": "\u00b5",
    "\u03b1": "alpha", "\u03b2": "beta", "\u03b3": "gamma", "\u03b4": "delta",
    "\u03ba": "kappa", "\u03bb": "lambda", "\u03c3": "sigma", "\u03c7": "chi",
    "\u2191": "up", "\u2193": "down", "\u2020": "+",
}


def _drawable(ch: str) -> bool:
    try:
        ch.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


def pdf_safe(html: str) -> str:
    """Replace characters the PDF fonts cannot draw, so no figure is lost to a blank box."""
    for bad, good in PDF_SWAPS.items():
        html = html.replace(bad, good)
    out = []
    for ch in html:
        if not _drawable(ch):
            # Strip accents down to plain letters; drop what has no equivalent rather
            # than leave a box the reader would have to guess at.
            ch = "".join(c for c in unicodedata.normalize("NFKD", ch)
                         if not unicodedata.combining(c) and _drawable(c))
        out.append(ch)
    return "".join(out)


def html_to_pdf(html: str, path: str | Path) -> Path:
    """Write the HTML out as a PDF. Needs the optional 'pdf' extra."""
    try:
        from xhtml2pdf import pisa
    except ImportError as exc:
        raise RuntimeError("Saving a report as PDF needs the optional PDF support. "
                           'Install it with: pip install -e ".[pdf]"') from exc

    # The engine logs about CSS it does not implement. That is cosmetic and not something
    # a user can act on, so it stays out of the console.
    for name in ("xhtml2pdf", "xhtml2pdf.context", "pisa"):
        logging.getLogger(name).setLevel(logging.ERROR)

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as fh:
        status = pisa.CreatePDF(pdf_safe(html), dest=fh, encoding="utf-8")
    if status.err:
        out.unlink(missing_ok=True)
        raise RuntimeError(f"The PDF engine reported {status.err} error(s) for this report.")
    return out


def report_pdf(report: str, path: str | Path, *, subject: str = "",
               meta: dict | None = None) -> Path:
    """The flattened layout, written straight to a PDF."""
    return html_to_pdf(report_html(report, subject=subject, meta=meta, interactive=False), path)


def pdf_available() -> bool:
    """Whether this install can write PDFs, so callers can offer the option honestly."""
    try:
        import xhtml2pdf  # noqa: F401
    except ImportError:
        return False
    return True
