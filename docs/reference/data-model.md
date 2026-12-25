# Data model

Everything lives in one PostgreSQL database (SQLite still works, for tests). The schema is managed by Alembic
(`backend/migrations/`) and applied automatically at start-up.

```mermaid
erDiagram
    jobs ||--o{ job_sightings : "seen in"
    search_runs ||--o{ job_sightings : "found"
    jobs ||--o{ job_events : "timeline"
    jobs |o--o{ inbox_messages : "about"
    jobs }o--o{ answer_bank : "waiting_on (keys)"
    jobs ||--o{ referrals : "about"
    contacts ||--o{ referrals : "asked"
    jobs {
        string id PK
        string status "pipeline stage"
        string application_status "your tracking"
        string origin "search | user"
        text jd_text
        float score
        datetime updated_at "moves on every change"
        bool notion_dirty
    }
    search_runs {
        string id PK
        string status
        json spec
        json stats
    }
    job_sightings {
        int id PK
        string run_id FK
        string job_id FK
        bool is_new
    }
    seen_urls {
        string canonical_url PK
        string reason "why it was not kept"
    }
    answer_bank {
        string key PK "normalized question"
        text answer
        string source "you | learned"
    }
    job_events {
        int id PK
        string job_id FK
        datetime at
        string kind "status | next_step"
        string source "you | notion | email | seeko"
    }
    inbox_messages {
        string id PK "hash of the Message-ID"
        string job_id FK
        string kind
        string state "pending | accepted | dismissed | noted"
    }
    app_state {
        string key PK
        json value
    }
    logs {
        int id PK
        string level
        string job_id
        text message
    }
```

## Tables

| Table | Holds |
| --- | --- |
| `jobs` | Every posting: what it is, where it is in the pipeline, your tracking, and Notion / retry bookkeeping |
| `search_runs` | One row per search run: its spec, counts, status (`running`, `done`, `failed`, `interrupted`) and trigger |
| `job_sightings` | Which run saw which job (unique per run), and whether it was new then |
| `seen_urls` | Pages read once and not kept (not a match, closed, blocked…) so they are never read again |
| `answer_bank` | Questions from application forms, with your answers |
| `job_events` | The timeline: one row per change of application status or next step, written by a database event whoever makes the change |
| `inbox_messages` | Extracts of emails matched to a job, and what you decided |
| `contacts` | People you know, with a normalized company name for matching jobs |
| `referrals` | Where asking one contact about one job stands |
| `app_state` | Small key/value state (last digest day, last Notion pull, page budgets per site…) |
| `logs` | The activity log shown in the Tracker |

LangGraph checkpoints (for resuming a search) are kept in their own tables, created by the checkpointer.

## A job's two statuses

=== "Pipeline status (`status`)"

    What Seeko is doing with the job.

    ```mermaid
    stateDiagram-v2
        [*] --> scraped
        scraped --> scored
        scored --> tailoring
        tailoring --> tailored
        tailored --> applying
        applying --> needs_review: approval gate / paused form
        needs_review --> applied: you approve
        applying --> applied: full auto
        scored --> skipped: below the score threshold
        needs_review --> skipped: you skip
        tailoring --> failed
        applying --> failed
        [*] --> tracked: added as "I applied"
    ```

=== "Application status (`application_status`)"

    What happened with the application — yours to set, in the app or in Notion.

    | Key | Label |
    | --- | --- |
    | `not_applied` | Not applied |
    | `applied` | Applied |
    | `assessment` | Assessment |
    | `interviewing` | Interviewing |
    | `offer` | Offer |
    | `accepted` | Accepted |
    | `rejected` | Rejected |
    | `withdrawn` | Withdrawn |
    | `ghosted` | No response |

    A custom option made in Notion is kept as written. Seeko only works on jobs whose application status is
    *Not applied*: setting any other status stops the bot for that job.

## Important `jobs` columns

| Column | Meaning |
| --- | --- |
| `dedupe_key`, `canonical_url` | Normalized company + title, and the posting's canonical link; both unique, so a posting is stored once |
| `job_type`, `employment_type`, `is_remote` | Job or internship; as stated by the posting; remote |
| `posted_at`, `valid_through`, `closed_at` | Posting dates; when it disappeared from its board or expired |
| `jd_text`, `jd_source` | Full description as plain text, and where it came from (`api`, `json-ld`, `selector`, `page`) |
| `score`, `relevance`, `missing_keywords` | Model score against your résumé, match to the search, missing keywords |
| `origin` | `search` or `user` (added by you; picked first) |
| `waiting_on` | Answer-bank keys a paused form is waiting for |
| `attempts`, `retry_at` | Automatic retries of temporary failures |
| `application_status`, `next_step`, `next_step_date`, `notes`, `applied_at` | Your tracking (two-way with Notion) |
| `next_step_time` | `HH:MM`, local; empty = all day. Not sent to Notion, which gets the date only |
| `updated_at` | Moves on every change; drives Notion pushes and the backup |
| `notion_*` | Sync bookkeeping (page id, dirty flag, last pushed hash, merge base, errors). Never sent to Notion |

## Migrations

| Revision | Adds |
| --- | --- |
| `0001` | Baseline: `jobs`, `logs` as the pre-migration app created them |
| `0002` | Job search: job type, posting metadata, `search_runs`, `job_sightings`, `seen_urls` |
| `0003` | Closed postings and full-text search (GIN index over title, company and description on PostgreSQL) |
| `0004` | Application tracking, Notion sync bookkeeping, `updated_at` on jobs and runs |
| `0005` | `answer_bank`, `app_state`, `origin`, `waiting_on`, `attempts` / `retry_at` |
| `0006` | `job_events`, `inbox_messages`, `next_step_time`; one timeline entry for each earlier application |
| `0007` | `contacts`, `referrals`; `fit` (reasons, skip reason), `reopened_at`, `times_reopened` on jobs |

!!! note "Changing the schema"
    A new column or table needs a migration: `tests/test_jobsearch_store.py::test_migrations_match_models` fails
    otherwise. A new table also needs an entry in `backup.TABLES` so the backup copies it.
