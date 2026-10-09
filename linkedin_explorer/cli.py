"""Command line interface (standard library only)."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime
from typing import Callable, Dict, List, Optional

from . import connections, shares
from .csvutil import read_table, write_table
from .export import Export

PEOPLE_FILE = "people.csv"


def run(export_path: str, out_dir: str, what: str = "all", dry_run: bool = False,
        as_of: Optional[date] = None, log: Callable[[str], None] = print) -> int:
    """Process an export into out_dir. Returns a process exit code."""
    out_dir = os.path.abspath(os.path.expanduser(out_dir.strip().strip("'\"")))
    try:
        export = Export(export_path)
    except (OSError, ValueError) as e:
        log("ERROR: %s" % e)
        return 1
    try:
        when = as_of or export.as_of()
        log("Export: %s" % export.source)
        log("Export date: %s    Output: %s" % (when.isoformat(), out_dir))
        if not dry_run:
            os.makedirs(out_dir, exist_ok=True)

        if what in ("all", "connections"):
            people_path = os.path.join(out_dir, PEOPLE_FILE)
            previous = None  # type: Optional[List[Dict[str, str]]]
            if os.path.exists(people_path):
                try:
                    previous = read_table(people_path, ["linkedin_url", "status"])
                    log("Updating previous snapshot: %d people" % len(previous))
                except ValueError:
                    log("Existing %s is unreadable; starting fresh." % PEOPLE_FILE)
            rows, summary, notes = connections.build_people(export, when, previous)
            for n in notes:
                log("  note: %s" % n)
            if dry_run:
                log("[dry-run] would write %d people to %s" % (len(rows), people_path))
            else:
                write_table(people_path, connections.COLUMNS, rows)
                log("Wrote %d people to %s" % (len(rows), people_path))
            for status in sorted(summary):
                log("  %-18s %d" % (status, summary[status]))

        if what in ("all", "posts"):
            res = shares.export_posts(export, os.path.join(out_dir, "posts"), dry_run, log)
            if res["posts"]:
                log("Posts: %d found, %d written, %d already existed" %
                    (res["posts"], res["written"], res["skipped"]))
        log("Done.")
        return 0
    finally:
        export.close()


def _prompt(label: str, default: str = "") -> str:
    suffix = " [%s]" % default if default else ""
    try:
        value = input("%s%s: " % (label, suffix)).strip()
    except EOFError:
        value = ""
    return value or default


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="linkedin_explorer",
        description="Turn a LinkedIn data export (folder or zip) into a clean people CSV and Markdown posts.")
    p.add_argument("export", nargs="?", help="export folder or .zip (drag it onto the terminal)")
    p.add_argument("--out", help="target folder for the results")
    p.add_argument("--only", choices=["all", "connections", "posts"], default="all")
    p.add_argument("--as-of", help="export date YYYY-MM-DD (default: from the folder name or file dates)")
    p.add_argument("--dry-run", action="store_true", help="show what would happen without writing")
    p.add_argument("--gui", action="store_true", help="open the small window instead")
    args = p.parse_args(argv)

    if args.gui or (not args.export and not sys.stdin.isatty()):
        from . import gui
        return gui.main()

    export_path, out_dir = args.export, args.out
    if not export_path:
        print("LinkedIn Explorer. Drag your export folder or zip here, then press Enter.")
        export_path = _prompt("Export")
    if not export_path:
        print("No export given.")
        return 1
    if not out_dir:
        out_dir = _prompt("Target folder", os.path.join(os.getcwd(), "linkedin-output"))
    as_of = None
    if args.as_of:
        as_of = connections.parse_date(args.as_of)
        if as_of is None:
            print("ERROR: --as-of must look like 2026-10-03")
            return 1
    return run(export_path, out_dir, args.only, args.dry_run, as_of)
