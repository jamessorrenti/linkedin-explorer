# LinkedIn Explorer

Turn your **LinkedIn data export** into clean, neutral files you can use anywhere:

- `people.csv`: one row per person (connections, unaccepted invitations, received invitations) with dates and a status, keyed by profile URL.
- `posts/*.md`: one Markdown file per post (with YAML front matter), if your export includes Shares.
- `linkedin-explorer.html`: a standalone drag-and-drop browser explorer: lists everything in your export and lets you browse posts or preview any CSV (see below).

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

## A drop folder (no automatic pulling)

The tool only reads the path you give it. It never scans Downloads or anywhere else. To skip typing paths, pick one local folder, outside any synced or git-tracked location, and drop each export into it:

```bash
python3 -m linkedin_explorer --set-defaults --inbox ~/path/to/linkedin-exports --out ~/path/to/linkedin-people
```

After that, `python3 -m linkedin_explorer` finds the newest export directly inside the inbox, shows you which one, and asks before running. The choice is saved in `~/.linkedin-explorer.json`. The window pre-fills the same way.

## Explore your export in your browser

Open `linkedin-explorer.html` in any browser and drop the export **`.zip` exactly as LinkedIn sent it** onto it (or the unzipped folder, or individual CSVs). If dragging a folder does nothing in your browser, use **Choose folder…** (or **Open folder…** in the header), which works everywhere; a drop that can't be read says what it contained. You get a list of every file inside, and a click does something useful with it:

- **Ready to use:** `Shares*.csv` gets **Browse posts** (below) and **Download as .md zip**.
- **People:** a row appears whenever the export has `Connections.csv` or `Invitations.csv`. **Open people list** builds the same table as the Python CLI (one row per person with a status; `you_follow` when Member Follows is present), with a status filter, search and sortable columns. Connections LinkedIn withholds details for (no name, URL or company) are listed last in their status and marked, instead of showing as blank rows. **people.csv** (standard, with names, emails and employers) and **people_lite.csv** (profile URL, status and dates only) download byte-for-byte identical to the CLI's. Drop an earlier `people.csv` in with the export, or use **Add previous people.csv…**, and `first_seen`, `invite_gone` and `disconnected` are filled in. The export date comes from the folder name (e.g. `…_10-09-2026`) and can be changed on the page.
- **Rich media:** LinkedIn's archive has no photos or videos; they have to be downloaded one by one from **Settings & Privacy → Data privacy → Rich media**. Drop those files in (or use **Add media…**) and the explorer matches each to a row of `Rich_Media.csv` by upload time: LinkedIn names the downloads by their upload time in milliseconds (e.g. `1787762815648.png`), and the CSV gives the same time to the minute. Rows that are post photos or videos attach to the post made at that time, and show inline in the post viewer. A photo added to a **comment** is matched to `Comments_*.csv` instead: that file's times are to the second, and the photo's upload time falls within a second or so before the comment's (`1790464761277` = 23:19:21.277 vs a comment stamped 23:19:22). Those comments' previews get a `media` column with thumbnails. Anything else (message attachments, uploads newer than the export, files with no time in the name) goes in a gallery, where **Attach to post…** lets you place it by hand. Post downloads then include the images: `media_files:` in the front matter, `![](media/…)` in the body, and a `media/` folder in the zip.
- **CSV files:** every other CSV gets **Preview**, a searchable table (click a column header to sort it: numbers, dates and text each sort naturally, blanks always last, third click restores the original order; 500 rows at a time, with **Show next 500** and **Show all**; notes that LinkedIn puts above some headers are shown separately), and **Download**.
- **Other files:** download only.

- **Empty files:** CSVs with a header but no data rows (found by quickly checking small CSVs) are grouped separately so you can skip them.
- **Single-record files:** `Profile`, `Ad_Targeting` and `Registration` preview as a vertical Field | Value list instead of one very wide row.

Files are only unpacked when you click them, apart from the small CSVs checked for emptiness; the rest of the archive is never read. Zips need a current browser (Chrome 80+, Safari 16.4+, Firefox 113+); no Python needed, and nothing is uploaded. Safari may auto-unzip downloads into a folder and leave the real archive named `….zip.zip`; either one works.

**Browse posts** gives you:

- Search, filter by year and hashtag (click a hashtag in a post), hide reshares
- Step with the buttons, `j`/`k` or the arrow keys; `/` jumps to search
- Copy or download a post as Markdown, or **Download all as .zip** for the same files `posts/` gets

The explorer and the CLI produce identical Markdown (until you attach media, which only the browser does).

## Post files

Each post is `YYYY-MM-DD-slug.md` with YAML front matter, so Obsidian, static site generators and `grep` can read it:

```markdown
---
date: 2026-01-02 03:04:05
linkedin_url: "https://www.linkedin.com/..."
shared_url: "https://example.com/article"
visibility: "MEMBER_NETWORK"
hashtags: ["fleet", "macadmins"]
media: ["https://www.linkedin.com/..."]
word_count: 42
---

Post body here...
```

`shared_url`, `visibility` and `media` appear only when the export has them. Reshares with no commentary get the body `*(Reshare — no commentary)*`. Existing files are never overwritten, so delete older `posts/` output to regenerate it in this format.

## Two output files

- `people.csv`: everything above, for your own use. Keep it local.
- `people_lite.csv`: only the profile URL, status and dates, with no names, emails or employers, and without anonymous rows. This is the one to paste or import into a shared sheet.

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

## License and disclaimer

Released under the [MIT License](LICENSE).

This is an independent project. It is not affiliated with, endorsed by, or sponsored by LinkedIn. LinkedIn is a trademark of LinkedIn Corporation. The tool only reads the data export you request from LinkedIn yourself, and never connects to LinkedIn.
