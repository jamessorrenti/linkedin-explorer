"""Connections and invitations: one clean, neutral people table.

Reads Connections.csv and Invitations.csv from a LinkedIn export and writes
one row per person, keyed by profile URL. Re-running with a newer export
against the previous people.csv keeps first-seen dates and records people
whose invitation disappeared or who are no longer connections.

Status values
  connected          in Connections.csv
  invite_unaccepted  you sent an invitation and they are not a connection
                     (it may be pending, expired or withdrawn: the export
                     cannot tell these apart)
  invite_received    they invited you and you are not connected
  invite_gone        was invite_unaccepted in the previous snapshot, now
                     absent and still not a connection (withdrawn, expired
                     or declined; the date is the export it vanished from)
  disconnected       was connected in the previous snapshot, now absent
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from .csvutil import profile_key, profile_url, read_table
from .export import Export

COLUMNS = [
    "linkedin_url", "first_name", "last_name", "company", "position", "email",
    "status", "connected_on", "invite_sent_on", "invites_sent",
    "invite_received_on", "days_since_invite", "status_changed_on",
    "first_seen", "last_seen",
]

_DATE_FORMATS = ("%d %b %Y", "%m/%d/%y, %I:%M %p", "%m/%d/%Y, %I:%M %p",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%b %d, %Y")


def parse_date(text: str) -> Optional[date]:
    text = (text or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _iso(d: Optional[date]) -> str:
    return d.isoformat() if d else ""


def split_name(full: str) -> Tuple[str, str]:
    full = (full or "").strip()
    if " " not in full:
        return full, ""
    first, last = full.rsplit(" ", 1)
    return first, last


def _key(url: str, first: str, last: str) -> str:
    k = profile_key(url)
    return k if k else "name:%s %s" % (first.strip().lower(), last.strip().lower())


def _load_current(export: Export, as_of: date) -> Tuple[Dict[str, Dict[str, str]], List[str]]:
    notes = []  # type: List[str]
    people = {}  # type: Dict[str, Dict[str, str]]

    conn_path = export.find("connections.csv")
    if conn_path:
        for r in read_table(conn_path, ["First Name", "Last Name", "URL"]):
            first, last = r.get("First Name", ""), r.get("Last Name", "")
            key = _key(r.get("URL", ""), first, last)
            people[key] = {
                "linkedin_url": profile_url(r.get("URL", "")),
                "first_name": first, "last_name": last,
                "company": r.get("Company", ""), "position": r.get("Position", ""),
                "email": r.get("Email Address", ""),
                "status": "connected",
                "connected_on": _iso(parse_date(r.get("Connected On", ""))),
            }
    else:
        notes.append("Connections.csv not found: connection status will be incomplete.")

    inv_path = export.find("invitations.csv")
    if inv_path:
        for r in read_table(inv_path, ["Direction", "Sent At"]):
            sent = parse_date(r.get("Sent At", ""))
            outgoing = r.get("Direction", "").upper() == "OUTGOING"
            url = r.get("inviteeProfileUrl" if outgoing else "inviterProfileUrl", "")
            first, last = split_name(r.get("To" if outgoing else "From", ""))
            key = _key(url, first, last)
            p = people.get(key)
            if p is None:
                p = people[key] = {
                    "linkedin_url": profile_url(url), "first_name": first,
                    "last_name": last, "status": "",
                }
            if outgoing:
                n = int(p.get("invites_sent") or 0) + 1
                p["invites_sent"] = str(n)
                prev = parse_date(p.get("invite_sent_on", ""))
                if sent and (prev is None or sent > prev):
                    p["invite_sent_on"] = sent.isoformat()
                if not p["status"]:
                    p["status"] = "invite_unaccepted"
            else:
                prev = parse_date(p.get("invite_received_on", ""))
                if sent and (prev is None or sent > prev):
                    p["invite_received_on"] = sent.isoformat()
                if not p["status"]:
                    p["status"] = "invite_received"
    else:
        notes.append("Invitations.csv not found: invitation status will be missing.")

    for p in people.values():
        sent = parse_date(p.get("invite_sent_on", ""))
        if p["status"] == "invite_unaccepted" and sent:
            p["days_since_invite"] = str((as_of - sent).days)
    return people, notes


def build_people(export: Export, as_of: date,
                 previous: Optional[List[Dict[str, str]]] = None) -> Tuple[List[Dict[str, str]], Dict[str, int], List[str]]:
    current, notes = _load_current(export, as_of)
    prev = {}  # type: Dict[str, Dict[str, str]]
    for r in previous or []:
        prev[_key(r.get("linkedin_url", ""), r.get("first_name", ""), r.get("last_name", ""))] = r

    today = as_of.isoformat()
    rows = []  # type: List[Dict[str, str]]
    for key, p in current.items():
        old = prev.get(key)
        p["last_seen"] = today
        p["first_seen"] = (old or {}).get("first_seen") or today
        if old and old.get("status") == p["status"]:
            p["status_changed_on"] = old.get("status_changed_on") or p["first_seen"]
        else:
            p["status_changed_on"] = today
        rows.append(p)

    for key, old in prev.items():
        if key in current:
            continue
        row = dict(old)
        status = old.get("status", "")
        if status == "connected":
            row["status"], row["status_changed_on"] = "disconnected", today
        elif status == "invite_unaccepted":
            row["status"], row["status_changed_on"] = "invite_gone", today
        row["days_since_invite"] = ""
        rows.append(row)

    summary = {}  # type: Dict[str, int]
    for r in rows:
        summary[r["status"]] = summary.get(r["status"], 0) + 1
    rows.sort(key=lambda r: (r.get("status", ""), r.get("last_name", "").lower(), r.get("first_name", "").lower()))
    return rows, summary, notes
