# Command line

Everything the job search and the database need is also available from the terminal. Run from `backend/`:

```bash
cd backend
.venv/bin/python -m jobsearch --help
```

The CLI uses the same database and settings as the app (`.env`, `data/settings.json`).

## Searching

### `run` — search now

Uses your profile and settings; every option overrides them for this run.

```bash
.venv/bin/python -m jobsearch run
.venv/bin/python -m jobsearch run --title "Data Analyst" --type internship --source internshala --location Kochi
.venv/bin/python -m jobsearch run --url https://boards.greenhouse.io/acme --max-details 10 --show-browser
```

| Option | Meaning |
| --- | --- |
| `--title TITLE` | target role (repeatable) |
| `--location LOCATION` | location (repeatable); `Remote` for remote |
| `--type {job,internship}` | job and/or internship (repeatable) |
| `--source {watchlist,linkedin,indeed,glassdoor,internshala}` | where to search (repeatable) |
| `--url URL` | career page or ATS board to watch (repeatable) |
| `--max-details N` | posting pages to open per source |
| `--show-browser` | run the browser visibly |

Press ++ctrl+c++ to stop; the run can be resumed.

### `runs`, `run-info`, `resume`

```bash
.venv/bin/python -m jobsearch runs --limit 15      # recent runs and what they found
.venv/bin/python -m jobsearch run-info <run_id>    # jobs a run found (new vs already known)
.venv/bin/python -m jobsearch resume <run_id>      # continue from the last completed step
```

## Jobs

### `jobs` — list stored jobs

```bash
.venv/bin/python -m jobsearch jobs --type internship --q "django -senior"
.venv/bin/python -m jobsearch jobs --state open --days 7 --json
```

| Option | Meaning |
| --- | --- |
| `--type {job,internship}` | only jobs or only internships |
| `--status STATUS` | pipeline status (`scraped`, `tailored`, `needs_review`, `applied`…) |
| `--state {open,closed}` | postings still open, or closed (gone from their board / expired) |
| `--days N` | first found within N days |
| `--q QUERY` | full-text search in title, company and description |
| `--limit N` | at most N rows |
| `--json` | JSON instead of a table |

### `show`, `export`

```bash
.venv/bin/python -m jobsearch show <job_id>                         # one job with its full description
.venv/bin/python -m jobsearch export --format csv -o jobs.csv       # everything, with descriptions
.venv/bin/python -m jobsearch export --format json --type internship --state open --q python
```

### `add` — add one job

```bash
.venv/bin/python -m jobsearch add https://jobs.lever.co/acme/1f2e        # Seeko will tailor and fill it
.venv/bin/python -m jobsearch add <url> --applied                       # you applied already: track it
.venv/bin/python -m jobsearch add --title "Platform Engineer" --company Initech --text @jd.txt --applied
```

| Option | Meaning |
| --- | --- |
| `url` | the posting's link (read once, carefully) |
| `--title`, `--company`, `--location` | describe it yourself (wins over what is read from the page) |
| `--text TEXT` / `--text @file` | the job description, or a file holding it |
| `--applied` | you applied already: track it, never apply |
| `--show-browser` | read the page in a visible browser |

Exits with status 1 and the reason when the job cannot be added (e.g. a login wall, or no link with *apply* mode).

## Health and database

### `doctor` — readiness check

```bash
.venv/bin/python -m jobsearch doctor
```

```text
✗ Language model           No endpoint configured: nothing is scored, tailored or filled.
                           → Setup → Model: base URL, key and model, then Test endpoint.
✓ Chromium for Playwright  /opt/pw-browsers/chromium-1243/chrome-linux64/chrome
! Target roles             No target roles: every title found counts as a match.
· Notion                   Not connected (optional).
5 problem(s) to fix before the automation can run
```

Exits with status 0 when ready, 1 when something blocks the automation, so it works in scripts.

### `db`, `backup`, `restore-backup`, `import-sqlite`

```bash
.venv/bin/python -m jobsearch db                        # database in use, row counts, backup in use
.venv/bin/python -m jobsearch backup                    # full copy to BACKUP_DATABASE_URL now
.venv/bin/python -m jobsearch restore-backup            # copy the backup into an empty primary
.venv/bin/python -m jobsearch restore-backup --force    # overwrite a primary that has data
.venv/bin/python -m jobsearch import-sqlite [path]      # import an old SQLite database (only into an empty one)
```

## LangGraph Studio

```bash
pip install "langgraph-cli[inmem]"
cd backend && langgraph dev        # graph "job_search", see langgraph.json
```
