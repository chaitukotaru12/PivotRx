"""Saving and listing reports (shared by the command line and the app)."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "report"


def save_report(drug: str, report: str, out_dir: str | Path = "reports") -> Path:
    """Write the report to <out_dir>/<drug>-<date>.md, adding -2, -3 ... rather than
    overwriting an earlier report on the same drug from the same day."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = f"{slugify(drug)}-{dt.date.today().isoformat()}"
    path, n = out / f"{base}.md", 2
    while path.exists():
        path, n = out / f"{base}-{n}.md", n + 1
    path.write_text(report, encoding="utf-8")
    return path


def list_reports(out_dir: str | Path = "reports") -> list[Path]:
    """Saved reports, newest first."""
    out = Path(out_dir)
    if not out.is_dir():
        return []
    return sorted(out.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
