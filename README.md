# LinkedIn Explorer

Turn your **LinkedIn data export** into clean, neutral files you can use anywhere:

- `people.csv`: one row per person (connections, unaccepted invitations, received invitations) with dates and a status, keyed by profile URL.
- `posts/*.md`: one Markdown file per post, if your export includes Shares.

Python 3.9+ and nothing else to install: the standard library only. Everything runs on your computer; nothing is uploaded.

## Get your export

LinkedIn: **Settings & Privacy → Data privacy → Get a copy of your data**. Choose at least *Connections* and *Invitations* (add *Posts* for the Markdown files). LinkedIn emails a link. A basic export arrives within minutes; the full archive can take a day.

## Run it

**Terminal.** Drag the export folder or zip onto the window when asked:

```bash
python3 -m linkedin_explorer
```

or pass everything at once:

```bash
python3 -m linkedin_explorer ~/Downloads/Basic_LinkedInDataExport_10-03-2026 --out ~/linkedin-output
```

**Small window** (uses tkinter, which ships with most Python installs):

```bash
python3 -m linkedin_explorer --gui
```

Options: `--only connections|posts`, `--dry-run` (write nothing), `--as-of YYYY-MM-DD` (export date; by default read from a folder name like `…_10-03-2026`, else from file dates).

## Basic or Complete

Both work. A **Basic** export has Connections and Invitations, so you get `people.csv`. A **Complete** export adds Shares (the Markdown posts) and Member Follows (the `you_follow` column, matched on full name only because that file has no profile URLs; left blank when a name is not unique). If a later Basic export follows a Complete one, existing `you_follow` values are kept.

## What `people.csv` holds

| Column | Meaning |
|---|---|
| `linkedin_url` | `https://www.linkedin.com/in/…` (blank if LinkedIn gave none; then the row is matched by name) |
| `first_name`, `last_name`, `company`, `position`, `email` | from Connections.csv where present |
| `you_follow` | `yes` when you follow them (Complete exports only) |
| `status` | see below |
| `connected_on` | date you connected |
| `invite_sent_on`, `invites_sent` | latest invitation you sent to them, and how many |
| `invite_received_on` | latest invitation they sent you |
| `days_since_invite` | for `invite_unaccepted`: days between that invitation and the export date |
| `status_changed_on` | the export date on which the status last changed |
| `first_seen`, `last_seen` | export dates |

**Statuses**

- `connected`: in Connections.csv.
- `invite_unaccepted`: you invited them and they are not a connection. The export cannot say whether it is still pending, expired or withdrawn.
- `invite_received`: they invited you and you are not connected.
- `invite_gone`: was `invite_unaccepted` in your previous snapshot and has disappeared without becoming a connection (withdrawn, expired or declined). The date is the export it vanished from, not the exact day.
- `disconnected`: was `connected` in your previous snapshot and is gone.

## Keep it current

Run it again with a newer export and the **same target folder**. It reads the existing `people.csv`, keeps `first_seen`, and turns disappearances into `invite_gone` and `disconnected`. That is the only way to learn about withdrawals: LinkedIn does not record them in the export. Keep each export (or at least each `people.csv`) so history is not lost.

## Privacy

The files hold other people's names and profile URLs.

- Keep exports and outputs **out of git**. The `.gitignore` here excludes `*.csv`, `*.zip` and export folders.
- Choose a target folder outside any repository.

## Tests

```bash
python3 -m unittest discover -s tests
```

The tests use synthetic data only.
