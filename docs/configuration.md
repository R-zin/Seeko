# Configuration

Seeko reads its settings from environment variables (or a `.env` file in the repository root). Most of them can also
be changed at runtime in the UI; those changes are saved to `data/settings.json` (git-ignored, file mode `600`) and
take precedence over `.env`.

!!! warning "Env-only settings"
    `DATABASE_URL` and `BACKUP_DATABASE_URL` can only be set in the environment. They are never read from
    `data/settings.json`, so the UI cannot point Seeko at a different database.

Variable names are case-insensitive. Lists are JSON (`ENABLED_SOURCES=["watchlist","linkedin"]`).

## Model

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `LLM_BASE_URL` | *(empty)* | Setup → Model | Base URL of any OpenAI-compatible `/chat/completions` endpoint, e.g. `https://api.openai.com/v1`, `http://localhost:11434/v1`. Empty with an empty key = the worker stays idle. |
| `LLM_API_KEY` | *(empty)* | Setup → Model | API key. Empty is fine for keyless local servers. |
| `LLM_MODEL` | `gpt-4o-mini` | Setup → Model | Model for every task unless overridden below. |
| `LLM_EXTRA_HEADERS` | *(empty)* | Setup → Model | JSON object of extra request headers, e.g. `{"HTTP-Referer":"http://localhost"}`. |
| `SCORING_MODEL` | *(empty)* | Setup → Model | Model for match scoring (falls back to `LLM_MODEL`). |
| `TAILOR_MODEL` | *(empty)* | Setup → Model | Model for résumé tailoring and cover letters. |
| `APPLIER_MODEL` | *(empty)* | Setup → Model | Model for mapping form fields to answers. |

## Automation

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `APPROVAL_MODE` | `true` | Tracker → Controls | `true`: every application waits for your approval. `false`: full-auto, capped by `DAILY_APPLY_CAP`. |
| `DAILY_APPLY_CAP` | `10` | Tracker → Controls | Most applications full-auto may submit per day. |
| `DISCOVERY_INTERVAL_MIN` | `0` | Tracker → Controls | Run a search every N minutes. `0` = only when you press *Run discovery*. |
| `MIN_MATCH_SCORE` | `60` | Tracker → Controls | Jobs scoring below this are skipped (the profile's own threshold wins when set). Jobs you add yourself are never skipped for their score. |
| `AUTO_RETRY` | `3` | Setup → Notifications | Retries of a job that failed for a transient reason (timeout, rate limit, server error), with a growing pause. |

## Job search

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `ENABLED_SOURCES` | `["watchlist"]` | Setup → Sources | `watchlist` (career pages) plus any of `linkedin`, `indeed`, `glassdoor`, `internshala`. |
| `SEARCH_MAX_QUERIES` | `6` | Setup → Sources | Searches per board per run (role titles × locations × job types, capped). |
| `SEARCH_MAX_PAGES` | `3` | Setup → Sources | Result pages per search or careers page. |
| `SEARCH_MAX_DETAILS` | `25` | Setup → Sources | Posting pages opened per source per run; the rest wait for the next run. |
| `SEARCH_DELAY_MIN_S` / `SEARCH_DELAY_MAX_S` | `3` / `8` | Setup → Sources | Random pause between page loads, in seconds. |
| `SEARCH_REVISIT_DAYS` | `14` | — | A page read and rejected is not read again for this many days. |
| `SEARCH_RESPECT_ROBOTS` | `true` | Setup → Sources | Obey `robots.txt` on careers pages. |
| `SEARCH_LLM_REVIEW` | `true` | Setup → Sources | Let the model double-check pages that have no structured job data. |
| `SEARCH_HEADLESS` | `true` | — | Run the search browser without a window. |
| `SEARCH_DAILY_PAGES` | `80` | Setup → Sources | Page loads per browsed site per rolling 24 h, across all runs. |
| `SEARCH_BLOCK_COOLDOWN_H` | `12` | Setup → Sources | After a CAPTCHA, login wall or HTTP 429, leave that site alone this long. |
| `INDEED_HOST` | `www.indeed.com` | Setup → Sources | Indeed country site, e.g. `in.indeed.com`, `uk.indeed.com`. |

## Database

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | *(empty)* | Empty = embedded PostgreSQL in `data/postgres`. Or any PostgreSQL URL: `postgresql://user:pass@host:5432/seeko`. SQLite URLs also work (used by the tests). |
| `BACKUP_DATABASE_URL` | *(empty)* | Second PostgreSQL server that keeps a live copy of every table, or `embedded`. Empty = off. See [Backup](features/backup.md). |
| `BACKUP_INTERVAL_S` | `30` | Incremental copy interval, in seconds. |

## Notion

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `NOTION_TOKEN` | *(empty)* | Setup → Notion | Internal integration token (`ntn_…`). Shown as `***` in the UI. |
| `NOTION_DATABASE_ID` | *(empty)* | Setup → Notion | The tracker database's ID (from its link). |
| `NOTION_PULL_INTERVAL_S` | `60` | Setup → Notion | How often edits made in Notion are read back. `0` = push only. |

## Inbox

Off until address and app password are set. See [Inbox reader](features/inbox.md).

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `IMAP_USER` | *(empty)* | Setup → Inbox | Your email address. |
| `IMAP_PASSWORD` | *(empty)* | Setup → Inbox | An app password. Shown as `***` in the UI. |
| `IMAP_HOST`, `IMAP_PORT` | `imap.gmail.com`, `993` | Setup → Inbox | IMAP server; always over TLS. |
| `IMAP_FOLDER` | `INBOX` | Setup → Inbox | The one folder that is read. |
| `INBOX_INTERVAL_MIN` | `15` | Setup → Inbox | How often new email is read; `0` = only on *Check now*. |
| `INBOX_LOOKBACK_DAYS` | `30` | Setup → Inbox | How far back the first read goes. |
| `INBOX_USE_MODEL` | `false` | Setup → Inbox | Send unclear emails that match a job to the model. |

## Notifications and follow-ups

| Variable | Default | UI | Meaning |
| --- | --- | --- | --- |
| `NOTIFY_WEBHOOK_URL` | *(empty)* | Setup → Notifications | Slack or Discord incoming webhook, `https://ntfy.sh/<topic>`, or any URL accepting JSON. Shown as `***` in the UI. |
| `NOTIFY_EVENTS` | all | Setup → Notifications | Which of `needs_review`, `applied`, `failed`, `new_jobs`, `digest`, `inbox`, `reminder` to send. |
| `DIGEST_HOUR` | `8` | Setup → Notifications | Local hour for the daily digest; `-1` = no digest. |
| `REMIND_BEFORE_MIN` | `60` | Setup → Notifications | Reminder this long before a next step that has a time; `0` = none. |
| `FOLLOWUP_AFTER_DAYS` | `7` | Setup → Notifications | An application with no news this long is listed under *Follow up*. |
| `AUTO_GHOST_DAYS` | `0` | Setup → Notifications | Mark applications "No response" after this many days; `0` = never. |
| `APP_URL` | `http://127.0.0.1:5173` | Setup → Notifications | Where you open Seeko; used for links in notifications and to allow the UI's own requests. |

## Your profile

The candidate profile lives in `data/candidate_profile.json` and is edited under **Setup → Candidate** and
**Setup → Search**:

```json title="data/candidate_profile.json"
{
  "personal": { "name": "", "email": "", "phone": "", "location": "",
                "linkedin": "", "github": "", "portfolio": "" },
  "application": { "work_authorization": "", "needs_sponsorship": false,
                   "salary_expectation": "", "notice_period": "", "years_experience": 0 },
  "search": { "role_titles": [], "keywords": [], "locations": [], "remote_only": false,
              "excluded_companies": [], "min_match_score": 60, "watchlist_urls": [],
              "job_types": ["job", "internship"], "max_age_days": 30,
              "deal_breakers": { "min_salary": 0, "salary_currency": "USD", "no_sponsorship": false,
                                 "max_years": 0, "avoid_levels": [], "phrases": [] } }
}
```

Your base résumé is `data/base_resume.tex`. Answers you give to form questions are kept in the database (the
[answer bank](features/applying.md#answer-bank)), not in this file.

## Files Seeko writes

| Path | Contents | In git? |
| --- | --- | --- |
| `data/` | settings overrides, profile, base résumé, embedded PostgreSQL, upload drafts | no |
| `artifacts/<job id>/` | tailored `.tex`/PDF, diff, tailoring report, filled-form screenshot, cover letter | no |
| `browser_data/<profile>/` | persistent browser profiles (your board sign-ins) | no |
| `.env` | your environment settings | no |
