"""Tests use synthetic data only. Run: python3 -m unittest discover -s tests"""
import os
import shutil
import tempfile
import unittest
import zipfile
from datetime import date

from linkedin_explorer import cli, connections
from linkedin_explorer.csvutil import profile_key, profile_url, read_table
from linkedin_explorer.export import Export

CONNECTIONS = (
    'Notes:\n"This is a synthetic note line."\n\n'
    "First Name,Last Name,URL,Email Address,Company,Position,Connected On\n"
    "Ada,Example,https://www.linkedin.com/in/ada-example,,Acme,Engineer,03 Oct 2026\n"
    "Bob,Sample,https://www.linkedin.com/in/bob-sample/?x=1,bob@example.test,Globex,Admin,01 Sep 2026\n"
    "No,Url,,,,,15 Aug 2026\n"
    ",,,,Hidden Co,Dev,14 Aug 2026\n"
    ",,,,Other Co,Ops,13 Aug 2026\n"
)
INVITATIONS = (
    "From,To,Sent At,Message,Direction,inviterProfileUrl,inviteeProfileUrl\n"
    'Me,Ada Example,"9/20/26, 9:00 AM",,OUTGOING,,https://www.linkedin.com/in/ada-example\n'
    'Me,Cy Pending,"9/25/26, 3:10 PM","Hi, Cy",OUTGOING,,https://www.linkedin.com/in/cy-pending\n'
    'Me,Cy Pending,"10/1/26, 8:00 AM",,OUTGOING,,https://www.linkedin.com/in/cy-pending\n'
    'Di Incoming,Me,"10/2/26, 1:00 PM",,INCOMING,https://www.linkedin.com/in/di-incoming,\n'
)
SHARES = (
    "Date,ShareLink,ShareCommentary,SharedUrl,MediaUrl,Visibility\n"
    '2026-05-13 19:56:00,https://www.linkedin.com/feed/update/1,"First line\nSecond line",https://example.test/a,,MEMBER_NETWORK\n'
    "2026-05-14 08:00:00,https://www.linkedin.com/feed/update/2,,,,MEMBER_NETWORK\n"
)
RICH_MEDIA = (
    "Date/Time,Media Description,Media Link\n"
    '"You uploaded a video on May 13, 2026 at 7:56 PM (GMT)",,https://example.test/video\n'
    " , , \n"
)


def make_export(root, with_shares=False, invitations=INVITATIONS, connections_csv=CONNECTIONS):
    os.makedirs(root, exist_ok=True)
    files = {"Connections.csv": connections_csv, "Invitations.csv": invitations}
    if with_shares:
        files.update({"Shares.csv": SHARES, "Rich_Media.csv": RICH_MEDIA})
    for name, text in files.items():
        with open(os.path.join(root, name), "w", encoding="utf-8") as f:
            f.write(text)
    return root


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)


class UrlTests(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(profile_key("https://www.linkedin.com/in/Ada-Example/?a=1"), "ada-example")
        self.assertEqual(profile_url("linkedin.com/in/ada-example"), "https://www.linkedin.com/in/ada-example")
        self.assertEqual(profile_key("https://www.linkedin.com/sales/lead/ACw"), "")


class ConnectionTests(Base):
    def test_header_after_notes(self):
        root = make_export(os.path.join(self.tmp, "Basic_LinkedInDataExport_10-03-2026"))
        rows = read_table(os.path.join(root, "Connections.csv"), ["First Name", "URL"])
        self.assertEqual(len(rows), 5)

    def test_statuses_and_dates(self):
        root = make_export(os.path.join(self.tmp, "Basic_LinkedInDataExport_10-03-2026"))
        ex = Export(root)
        self.assertEqual(ex.as_of(), date(2026, 10, 3))
        rows, summary, _ = connections.build_people(ex, ex.as_of())
        by = {r["linkedin_url"] or r["first_name"]: r for r in rows}
        ada = by["https://www.linkedin.com/in/ada-example"]
        self.assertEqual(ada["status"], "connected")
        self.assertEqual(ada["connected_on"], "2026-10-03")
        self.assertEqual(ada["invite_sent_on"], "2026-09-20")
        cy = by["https://www.linkedin.com/in/cy-pending"]
        self.assertEqual((cy["status"], cy["invites_sent"], cy["invite_sent_on"]), ("invite_unaccepted", "2", "2026-10-01"))
        self.assertEqual(cy["days_since_invite"], "2")
        self.assertEqual(by["https://www.linkedin.com/in/di-incoming"]["status"], "invite_received")
        self.assertEqual(by["No"]["linkedin_url"], "")  # kept, matched by name
        self.assertEqual(summary["connected"], 5)  # two anonymous rows stay distinct

    def test_follows_from_complete_export(self):
        root = make_export(os.path.join(self.tmp, "Complete_LinkedInDataExport_10-03-2026"))
        with open(os.path.join(root, "Member_Follows_1.csv"), "w", encoding="utf-8") as f:
            f.write("Date,Status,FullName\n2026-01-01,Active,Ada Example\n2026-01-02,Active,Nobody Here\n")
        rows, _, notes = connections.build_people(Export(root), date(2026, 10, 3))
        by = {r["first_name"]: r for r in rows}
        self.assertEqual(by["Ada"]["you_follow"], "yes")
        self.assertEqual(by["Bob"].get("you_follow", ""), "")
        self.assertTrue(any("Member follows" in n for n in notes))

    def test_snapshot_merge(self):
        root = make_export(os.path.join(self.tmp, "Basic_LinkedInDataExport_10-03-2026"))
        ex = Export(root)
        first, _, _ = connections.build_people(ex, date(2026, 10, 3))
        newer_inv = INVITATIONS.split("\n")[0] + "\n"  # no invitations at all
        newer_con = CONNECTIONS.replace("Bob,Sample,https://www.linkedin.com/in/bob-sample/?x=1,bob@example.test,Globex,Admin,01 Sep 2026\n", "")
        root2 = make_export(os.path.join(self.tmp, "Basic_LinkedInDataExport_11-01-2026"),
                            invitations=newer_inv, connections_csv=newer_con)
        rows, summary, _ = connections.build_people(Export(root2), date(2026, 11, 1), first)
        by = {r["first_name"]: r for r in rows}
        self.assertEqual(by["Cy"]["status"], "invite_gone")
        self.assertEqual(by["Cy"]["status_changed_on"], "2026-11-01")
        self.assertEqual(by["Bob"]["status"], "disconnected")
        self.assertEqual(by["Ada"]["first_seen"], "2026-10-03")
        self.assertEqual(by["Ada"]["status_changed_on"], "2026-10-03")  # unchanged

    def test_zip_input_and_cli(self):
        root = make_export(os.path.join(self.tmp, "Basic_LinkedInDataExport_10-03-2026"), with_shares=True)
        zpath = os.path.join(self.tmp, "export.zip")
        with zipfile.ZipFile(zpath, "w") as z:
            for n in os.listdir(root):
                z.write(os.path.join(root, n), "inner/" + n)
        out = os.path.join(self.tmp, "out")
        lines = []
        code = cli.run(zpath, out, log=lines.append, as_of=date(2026, 10, 3))
        self.assertEqual(code, 0, lines)
        self.assertTrue(os.path.exists(os.path.join(out, "people.csv")))
        posts = sorted(os.listdir(os.path.join(out, "posts")))
        self.assertEqual(posts, ["2026-05-13-first-line.md", "2026-05-14-untitled.md"])
        with open(os.path.join(out, "posts", posts[0]), encoding="utf-8") as fh:
            body = fh.read()
        self.assertIn("https://example.test/video", body)
        self.assertTrue(body.startswith("---\ndate: 2026-05-13 19:56:00\n"), body)
        self.assertIn('linkedin_url: "https://www.linkedin.com/feed/update/1"', body)
        self.assertIn('shared_url: "https://example.test/a"', body)
        self.assertIn('visibility: "MEMBER_NETWORK"', body)
        self.assertIn("hashtags: []", body)
        self.assertIn('media: ["https://example.test/video"]', body)
        self.assertIn("word_count: 4\n---\n\nFirst line\nSecond line\n", body)
        # re-run is safe
        lines2 = []
        self.assertEqual(cli.run(zpath, out, log=lines2.append, as_of=date(2026, 10, 3)), 0)
        self.assertTrue(any("2 already existed" in l for l in lines2), lines2)

    def test_dry_run_writes_nothing(self):
        root = make_export(os.path.join(self.tmp, "x"), with_shares=True)
        out = os.path.join(self.tmp, "out")
        self.assertEqual(cli.run(root, out, dry_run=True, log=lambda s: None), 0)
        self.assertFalse(os.path.exists(out))

    def test_inbox_picks_newest_and_ignores_other_files(self):
        inbox = os.path.join(self.tmp, "inbox")
        old = make_export(os.path.join(inbox, "Basic_old"))
        new = make_export(os.path.join(inbox, "Complete_new"))
        open(os.path.join(inbox, "notes.txt"), "w").close()
        os.utime(old, (1, 1))
        self.assertEqual(cli.latest_export(inbox), new)
        self.assertIsNone(cli.latest_export(os.path.join(self.tmp, "missing")))

    def test_config_roundtrip_and_lite_file(self):
        os.environ["LINKEDIN_EXPLORER_CONFIG"] = os.path.join(self.tmp, "cfg.json")
        self.addCleanup(os.environ.pop, "LINKEDIN_EXPLORER_CONFIG", None)
        cli.save_config({"inbox": "/a", "out": "/b"})
        cli.save_config({"inbox": "/c"})
        self.assertEqual(cli.load_config(), {"inbox": "/c", "out": "/b"})
        root = make_export(os.path.join(self.tmp, "x"))
        out = os.path.join(self.tmp, "out")
        cli.run(root, out, log=lambda s: None, as_of=date(2026, 10, 3))
        with open(os.path.join(out, "people_lite.csv"), encoding="utf-8") as fh:
            header = fh.readline().strip()
        self.assertEqual(header, ",".join(cli.LITE_COLUMNS))
        self.assertNotIn("email", header)
        lite = read_table(os.path.join(out, "people_lite.csv"), ["linkedin_url", "status"])
        self.assertTrue(all(r["linkedin_url"] for r in lite))  # anonymous rows are left out

    def test_missing_export(self):
        self.assertEqual(cli.run(os.path.join(self.tmp, "nope"), self.tmp, log=lambda s: None), 1)

    def test_basic_export_has_no_shares(self):
        root = make_export(os.path.join(self.tmp, "b"))
        lines = []
        cli.run(root, os.path.join(self.tmp, "o"), log=lines.append, as_of=date(2026, 10, 3))
        self.assertTrue(any("No Shares CSV" in l for l in lines))


if __name__ == "__main__":
    unittest.main()
