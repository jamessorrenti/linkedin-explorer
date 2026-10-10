"""Shares (posts) to Markdown: one file per post, safe to re-run."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional, Set

from .csvutil import read_table
from .export import Export


def slugify(text: str, max_len: int = 50) -> str:
    if not text:
        return "untitled"
    first_line = text.strip().splitlines()[0]
    slug = re.sub(r"[^\w\s-]", "", first_line.lower())
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    if len(slug) > max_len:
        slug = slug[:max_len].rsplit("-", 1)[0]
    return slug or "untitled"


def clean_commentary(raw: str) -> str:
    """Undo LinkedIn's CSV escaping so line breaks in posts are preserved."""
    text = (raw or "").replace('"\n"', "\n").replace("\r\n", "\n").replace("\r", "\n")
    return text.strip('"').strip()


def parse_share_date(text: str) -> Optional[datetime]:
    text = (text or "").strip().replace(" UTC", "")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def parse_media_date(text: str) -> Optional[datetime]:
    """'You uploaded a video on May 13, 2026 at 7:56 PM (GMT)'."""
    m = re.search(r"on (.+?) at (\d+:\d+ [AP]M)", text or "")
    if not m:
        return None
    try:
        return datetime.strptime("%s %s" % (m.group(1), m.group(2)), "%B %d, %Y %I:%M %p")
    except ValueError:
        return None


def extract_hashtags(text: str) -> List[str]:
    """Unique hashtags (without the #), in order of first appearance."""
    seen, out = set(), []  # type: Set[str], List[str]
    for tag in re.findall(r"#(\w+)", text):
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out


def build_markdown(date: str, share_link: str, commentary: str, shared_url: str,
                   media_urls: List[str], visibility: str = "") -> str:
    """YAML front matter (JSON-quoted strings are valid YAML) followed by the post body."""
    q = lambda v: json.dumps(str(v), ensure_ascii=False)
    fm = ["---", "date: %s" % date, "linkedin_url: %s" % q(share_link)]
    if shared_url:
        fm.append("shared_url: %s" % q(shared_url))
    if visibility:
        fm.append("visibility: %s" % q(visibility))
    fm.append("hashtags: [%s]" % ", ".join(q(t) for t in extract_hashtags(commentary)))
    if media_urls:
        fm.append("media: [%s]" % ", ".join(q(u) for u in media_urls))
    fm += ["word_count: %d" % len(commentary.split()), "---"]
    return "\n".join(fm) + "\n\n" + (commentary or "*(Reshare — no commentary)*") + "\n"


def _media_lookup(export: Export, share_times: List[Optional[datetime]],
                  window_minutes: int = 2) -> Dict[int, List[str]]:
    path = export.find("rich_media.csv") or next(iter(export.find_all(r"^rich_media.*\.csv$")), None)
    if not path:
        return {}
    window = timedelta(minutes=window_minutes)
    lookup = {}  # type: Dict[int, List[str]]
    for row in read_table(path, ["Date/Time", "Media Link"]):
        when = parse_media_date(row.get("Date/Time", ""))
        if when is None:
            continue
        best, best_diff = None, None
        for i, st in enumerate(share_times):
            if st is None:
                continue
            diff = abs(st - when)
            if best_diff is None or diff < best_diff:
                best, best_diff = i, diff
        if best is not None and best_diff <= window:
            lookup.setdefault(best, []).append(row.get("Media Link", ""))
    return lookup


def export_posts(export: Export, out_dir: str, dry_run: bool = False,
                 log: Callable[[str], None] = print) -> Dict[str, int]:
    paths = export.find_all(r"^shares.*\.csv$")
    result = {"posts": 0, "written": 0, "skipped": 0}
    if not paths:
        log("No Shares CSV in this export (Basic exports leave it out): posts skipped.")
        return result
    rows = read_table(paths[0], ["Date", "ShareLink", "ShareCommentary"])
    result["posts"] = len(rows)
    times = [parse_share_date(r.get("Date", "")) for r in rows]
    media = _media_lookup(export, times)
    if not dry_run:
        os.makedirs(out_dir, exist_ok=True)
    used = set()  # type: Set[str]
    for i, r in enumerate(rows):
        commentary = clean_commentary(r.get("ShareCommentary", ""))
        when = times[i]
        prefix = when.strftime("%Y-%m-%d") if when else "undated"
        base = "%s-%s" % (prefix, slugify(commentary))
        name, n = base + ".md", 2
        while name in used:
            name, n = "%s-%d.md" % (base, n), n + 1
        used.add(name)
        path = os.path.join(out_dir, name)
        if dry_run:
            log("  [dry-run] would write %s" % name)
            continue
        if os.path.exists(path):
            result["skipped"] += 1
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(build_markdown(r.get("Date", "").strip(), r.get("ShareLink", ""), commentary,
                                   r.get("SharedUrl", ""), media.get(i, []),
                                   r.get("Visibility", "")))
        result["written"] += 1
    return result
