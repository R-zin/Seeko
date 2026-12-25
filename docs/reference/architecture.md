# Architecture

Seeko is a FastAPI backend with a React frontend. One process runs the API, the background worker and the
integrations; a PostgreSQL database holds everything.

```mermaid
flowchart TB
    subgraph Browser
        UI[React UI<br/><small>Pipeline · Setup · Tracker</small>]
        BM[Bookmarklet]
    end
    subgraph Seeko["Seeko process (FastAPI, 127.0.0.1)"]
        API[REST API /api]
        W[Pipeline worker<br/><small>score · tailor · fill</small>]
        G[Job search graph<br/><small>LangGraph</small>]
        NS[Notion syncer]
        BK[Backup mirror]
        AG[Agenda / digest]
        IN[Inbox reader]
    end
    DB[(PostgreSQL<br/><small>embedded or yours</small>)]
    LLM[Model endpoint<br/><small>OpenAI-compatible</small>]
    PW[Chromium<br/><small>Playwright</small>]
    TEX[LaTeX compiler]
    N[(Notion)]
    BDB[(Backup PostgreSQL)]
    ML[(Your mailbox<br/><small>IMAP</small>)]
    WH[Slack / Discord / ntfy]

    UI <--> API
    BM -. "#add=… (your tab's text)" .-> UI
    API --> DB
    W --> DB & LLM & PW & TEX
    G --> DB & PW & LLM
    NS <-->|MCP server| N
    NS --> DB
    BK --> BDB
    BK --> DB
    ML -->|read-only| IN
    IN --> DB & WH
    AG --> WH
    W --> WH
```

## Backend (`backend/`)

| Module | Responsibility |
| --- | --- |
| `main.py` | App, lifespan (migrations, crash recovery, background tasks), cross-site write guard, router registration, serves the built UI |
| `api/` | One router per area (pipeline, jobs, answers, search, agenda, inbox, contacts, resume, settings, llm, notion, notify, backup, doctor, logs) |
| `db.py` | SQLAlchemy models, lazy engine (embedded PostgreSQL when `DATABASE_URL` is empty), Alembic migrations, change events that mark jobs for Notion |
| `workers/pipeline.py` | The single background loop: picks the next job (`next_job_id`), scores, tailors, fills; retries transient failures; approve / skip / refill |
| `workers/notion_service.py` | Live Notion sync: push dirty jobs, pull two-way edits, three-way merge |
| `jobsearch/` | The search graph (`graph.py`), polite browsing (`browse.py`), extraction (`extract.py`), screening (`classify.py`), idempotent storage (`store.py`), run control (`service.py`), job intake (`intake.py`), CLI |
| `scraper/` | ATS APIs (Greenhouse, Lever, Ashby, Workday), job-board configs, dedupe, scoring, HTML → text |
| `resume/` | Résumé parsing into editable segments, PDF → LaTeX, Overleaf import, sandboxed compiler |
| `tailor/` | Per-segment tailoring with edit checks, compile-error recovery, page-length control, whole-document validation, cover letters |
| `applier/` | Field extraction, answer bank, model field mapping, filling, the approval gate |
| `mcp_notion/` | Notion MCP client, tracker schema, data-source adapter |
| `inbox/` | Read-only IMAP client, email parsing, wording rules, job matching, suggestions |
| `fit.py`, `freshness.py` | What a posting says about pay, sponsorship and seniority, deal-breakers; hints about its age. Rules only, no model |
| `contacts.py` | People you know, referral states, message template, LinkedIn CSV import |
| `calendar_file.py` | Next steps as `.ics` |
| `notify.py`, `agenda.py`, `doctor.py`, `backup.py` | Notifications, follow-up agenda and digest, readiness checks, backup mirror |
| `llm/` | One OpenAI-compatible `/chat/completions` client; structured JSON output with fallbacks |

### Background tasks

Started in the app's lifespan; each one survives its own errors and never blocks the others.

| Task | Wakes up | Does |
| --- | --- | --- |
| Pipeline worker | continuously, every 5 s when idle | one job at a time through score → tailor → fill; scheduled discovery |
| Notion syncer | after every commit that changes a job, and every 30 s | push, then pull every `NOTION_PULL_INTERVAL_S` |
| Backup mirror | every `BACKUP_INTERVAL_S` | incremental copy; full check every 6 h |
| Inbox reader | every `INBOX_INTERVAL_MIN` minutes | reads new email, stores suggestions |
| Agenda | every minute | reminders; once a day: automatic "No response", then the digest |

### Change tracking

Every job has an `updated_at` that moves on any change. A database event marks a job *dirty for Notion* when a column
Notion shows changes and wakes the syncer after the commit. The backup mirror copies by `updated_at`.

## Frontend (`frontend/`)

React + TypeScript + Tailwind, built with Vite. In development `./dev.sh` serves it on `:5173` and proxies `/api`; a
production build in `frontend/dist` is served by the API itself.

| File | Responsibility |
| --- | --- |
| `App.tsx` | Top bar, tabs, global shortcuts, view transitions |
| `pages/Pipeline.tsx` | Queue, review, Pipeline shortcuts |
| `pages/Setup.tsx`, `checklist.tsx` | Settings sections, readiness checklist, section index |
| `pages/Tracker.tsx` | Summary, agenda, application board, register, controls, searches, log |
| `palette.tsx` | Command palette and shortcut sheet |
| `addjob.tsx`, `answers.tsx`, `tracking.tsx`, `resume.tsx` | Add a job, answer bank, tracking panel, résumé upload |
| `ui.tsx`, `index.css` | Design tokens (monochrome), primitives, theme, toasts, motion |

The screens were prototyped in Google Stitch (project "Seeko — monochrome redesign").

## Key decisions

- **One process, local only.** Simplest to run; the API binds to `127.0.0.1` and refuses cross-site browser writes.
- **PostgreSQL everywhere.** Full-text search over descriptions, LangGraph checkpoints, a reliable backup target. An
  embedded server means there is nothing to install.
- **Idempotent writes.** Search nodes can be retried and runs resumed without double-counting.
- **The model never decides facts.** Tailoring is checked edit by edit; form answers come from your data or stay empty.
- **Integrations are best-effort.** Notion, webhooks and the backup can fail without stopping the pipeline.
