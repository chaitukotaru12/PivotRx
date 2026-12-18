"""Saving and listing reports (shared by the command line and the app)."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "report"


def save_report(drug: str, report: str, out_dir: str | Path = "reports",
                meta: dict | None = None) -> Path:
    """Write the report to <out_dir>/<drug>-<date>.md, adding -2, -3 ... rather than
    overwriting an earlier report on the same drug from the same day. If meta is given
    (drug, settings, counts), it is saved beside the report as <same name>.json.

    A styled .html is written beside it, and a .pdf as well when PDF support is
    installed. Those two are for reading and sharing; the .md stays the source of truth.
    Neither can cost you the report: if rendering fails the markdown is already on disk
    and the failure is reported in the return value's companion files only."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = f"{slugify(drug)}-{dt.date.today().isoformat()}"
    path, n = out / f"{base}.md", 2
    while path.exists():
        path, n = out / f"{base}-{n}.md", n + 1
    path.write_text(report, encoding="utf-8")
    info = None
    if meta is not None:
        info = {"drug": drug, "created": dt.datetime.now().isoformat(timespec="seconds"), **meta}
        path.with_suffix(".json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_renderings(path, report, subject=drug, meta=info)
    return path


def write_renderings(md_path: str | Path, report: str, *, subject: str = "",
                     meta: dict | None = None) -> list[Path]:
    """Write <name>.html, and <name>.pdf where PDF support is installed, beside the
    markdown. Returns what was written. Rendering is a convenience, so a failure here is
    swallowed: the markdown is the report and it is already saved."""
    from . import render

    md = Path(md_path)
    written: list[Path] = []
    # The page links to the PDF by name only, so the link works from a folder and from a
    # published site alike.
    pdf_href = md.with_suffix(".pdf").name if render.pdf_available() else ""
    try:
        html = render.report_html(report, subject=subject or md.stem, meta=meta,
                                  pdf_href=pdf_href)
    except Exception:
        return written
    try:
        html_path = md.with_suffix(".html")
        html_path.write_text(html, encoding="utf-8")
        written.append(html_path)
    except OSError:
        return written
    if render.pdf_available():
        try:
            # The PDF gets its own flattened layout: the engine understands no
            # JavaScript and would not fold a section open again.
            written.append(render.report_pdf(report, md.with_suffix(".pdf"),
                                             subject=subject or md.stem, meta=meta))
        except Exception:
            pass
    return written


def load_meta(path: str | Path) -> dict:
    """The details saved beside a report, or {} for reports saved without them."""
    side = Path(path).with_suffix(".json")
    try:
        return json.loads(side.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def list_reports(out_dir: str | Path = "reports") -> list[Path]:
    """Saved reports, newest first."""
    out = Path(out_dir)
    if not out.is_dir():
        return []
    return sorted(out.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
