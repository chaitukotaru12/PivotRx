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
    (drug, settings, counts), it is saved beside the report as <same name>.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = f"{slugify(drug)}-{dt.date.today().isoformat()}"
    path, n = out / f"{base}.md", 2
    while path.exists():
        path, n = out / f"{base}-{n}.md", n + 1
    path.write_text(report, encoding="utf-8")
    if meta is not None:
        info = {"drug": drug, "created": dt.datetime.now().isoformat(timespec="seconds"), **meta}
        path.with_suffix(".json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return path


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
