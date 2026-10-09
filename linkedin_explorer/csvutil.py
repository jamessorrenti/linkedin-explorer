"""CSV helpers for LinkedIn export files (standard library only)."""
from __future__ import annotations

import csv
import io
import re
from typing import Dict, Iterable, List


def read_table(path: str, required: Iterable[str]) -> List[Dict[str, str]]:
    """Read a LinkedIn CSV whose header row may be preceded by note lines.

    The header is the first line containing every name in `required`
    (case-insensitive). Everything above it is ignored.
    """
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        lines = f.read().splitlines(keepends=True)
    need = [r.strip().lower() for r in required]
    start = None
    for i, line in enumerate(lines):
        cells = [c.strip().lower() for c in next(csv.reader([line]), [])]
        if all(n in cells for n in need):
            start = i
            break
    if start is None:
        raise ValueError("%s: header with columns %s not found" % (path, ", ".join(required)))
    reader = csv.DictReader(io.StringIO("".join(lines[start:])))
    rows = []
    for row in reader:
        clean = {(k or "").strip(): (v or "").strip() for k, v in row.items() if k is not None}
        if any(clean.values()):
            rows.append(clean)
    return rows


def write_table(path: str, columns: List[str], rows: Iterable[Dict[str, str]]) -> int:
    n = 0
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})
            n += 1
    return n


_URL = re.compile(r"linkedin\.com/in/([^/?#\s]+)", re.I)


def profile_key(url: str) -> str:
    """Lower-case profile slug, or '' when the URL is not a /in/ profile."""
    m = _URL.search(url or "")
    return m.group(1).lower() if m else ""


def profile_url(url: str) -> str:
    """Canonical https://www.linkedin.com/in/<slug>, or '' if not a profile."""
    m = _URL.search(url or "")
    return "https://www.linkedin.com/in/" + m.group(1) if m else ""
