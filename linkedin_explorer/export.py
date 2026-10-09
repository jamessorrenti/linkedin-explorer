"""Locate files inside a LinkedIn data export (folder or .zip)."""
from __future__ import annotations

import os
import re
import tempfile
import zipfile
from datetime import date, datetime
from typing import Dict, List, Optional


class Export:
    """A LinkedIn export, opened from a folder or a zip file."""

    def __init__(self, path: str):
        path = os.path.abspath(os.path.expanduser(path.strip().strip("'\"")))
        if not os.path.exists(path):
            raise FileNotFoundError("Export not found: %s" % path)
        self._tmp = None  # type: Optional[tempfile.TemporaryDirectory]
        self.source = path
        if os.path.isfile(path):
            if not zipfile.is_zipfile(path):
                raise ValueError("Not a folder or zip file: %s" % path)
            self._tmp = tempfile.TemporaryDirectory(prefix="linkedin-export-")
            with zipfile.ZipFile(path) as z:
                root = os.path.realpath(self._tmp.name)
                for member in z.namelist():  # guard against path traversal
                    target = os.path.realpath(os.path.join(root, member))
                    if not target.startswith(root + os.sep) and target != root:
                        raise ValueError("Unsafe path in zip: %s" % member)
                z.extractall(root)
            self.root = root
        else:
            self.root = path
        self.files = self._index()

    def _index(self) -> Dict[str, str]:
        found = {}  # type: Dict[str, str]
        for dirpath, _dirs, names in os.walk(self.root):
            for n in sorted(names):
                if n.lower().endswith(".csv") and not n.startswith("."):
                    found.setdefault(n.lower(), os.path.join(dirpath, n))
        return found

    def find(self, name: str) -> Optional[str]:
        """Exact file name (case-insensitive)."""
        return self.files.get(name.lower())

    def find_all(self, pattern: str) -> List[str]:
        """Regex against file names, e.g. r'^shares.*\\.csv$'."""
        rx = re.compile(pattern, re.I)
        return [p for n, p in sorted(self.files.items()) if rx.search(n)]

    def as_of(self) -> date:
        """Export date: from a name like ..._10-03-2026 (MM-DD-YYYY), else file time."""
        for part in (os.path.basename(self.source), os.path.basename(self.root)):
            m = re.search(r"(\d{2})-(\d{2})-(\d{4})", part)
            if m:
                try:
                    return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
                except ValueError:
                    pass
        anchor = self.find("connections.csv") or next(iter(self.files.values()), self.root)
        return datetime.fromtimestamp(os.path.getmtime(anchor)).date()

    def close(self) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None
