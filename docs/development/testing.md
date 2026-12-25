# Testing

```bash
cd backend && .venv/bin/python -m pytest -q
```

The suite never touches your data: `tests/conftest.py` points `DATABASE_URL` at a temporary SQLite file, and it never
opens a live job site — scrapers, the model, Notion and webhooks are all faked.

## What runs where

| Tests | Needs | Without it |
| --- | --- | --- |
| Most of the suite | Python deps (`uv pip install -e ".[dev]"`) | — |
| PostgreSQL tests (`migrated` fixture runs a test on SQLite **and** PostgreSQL) | `TEST_DATABASE_URL`, else the embedded server | uses the embedded server |
| Browser tests (scraper, applier, bookmarklet) | Chromium for Playwright | skipped |
| Compile tests (résumé, tailoring) | `tectonic` (first run downloads its bundle) | skipped |
| UI tests (`tests/test_ui.py`) | a built frontend: `cd frontend && npx vite build` | skipped locally, **fail in CI** |

Each PostgreSQL test runs in its own schema, so tests can run against a shared server:

```bash
TEST_DATABASE_URL=postgresql://seeko:seeko@localhost:5432/seeko_test .venv/bin/python -m pytest -q
```

## Test files

| File | Covers |
| --- | --- |
| `test_jobsearch_graph.py`, `test_jobsearch_store.py`, `test_jobsearch_unit.py`, `test_jobsearch_cli.py` | Search graph with fake `Deps`, idempotent store, migrations vs models, classification, CLI |
| `test_scraper.py` | ATS clients, board configs, dedupe, text extraction (fixtures) |
| `test_resume.py`, `test_tailor.py` | Parsing, PDF/Overleaf import, compiler, every tailoring guard |
| `test_applier.py`, `test_answers.py` | Field extraction, filling against local forms, answer bank |
| `test_pipeline.py` | Stages, queue order, retries, approve / refill |
| `test_notion.py` | Schema check, push / pull / merge against `fake_notion_server.py` |
| `test_inbox.py` | Email wording, job matching, read-only enforcement and scans against `fake_imap.py` |
| `test_timeline.py` | Timeline events, next-step times, `.ics` files, reminders |
| `test_fit.py` | Reading pay, sponsorship, years and level; deal-breakers in the pipeline; freshness hints |
| `test_contacts.py` | Company matching, referral states, CSV import, full-auto waiting for your decision |
| `test_backup.py` | Full and incremental mirror, restore, sequences |
| `test_intake.py`, `test_notify.py`, `test_agenda.py`, `test_doctor.py`, `test_features.py` | Adding jobs, bookmarklet, webhooks, agenda / digest, readiness |
| `test_api.py`, `test_llm.py` | API endpoints and the cross-site guard; structured output fallbacks |
| `test_ui.py` | The built UI in Chromium: palette, shortcuts, theme, Tracker board drag-and-drop, register bulk actions |

## Guards need tests

Tailoring must never invent résumé content. Every new check in `tailor/tailor.py` (`check_edit`, `validate`) needs a
test that **fails without it** — see `tests/test_tailor.py` and `tests/test_resume.py`.

## Frontend

```bash
cd frontend && npx tsc -b && npx vite build
```

## Documentation

```bash
pip install -r docs/requirements.txt
mkdocs serve                     # http://127.0.0.1:8001 with live reload
mkdocs build --strict            # what CI runs
cd backend && .venv/bin/python ../docs/reference/gen_api.py           # regenerate the endpoint reference
cd backend && .venv/bin/python ../docs/reference/gen_api.py --check   # fails if it is out of date
```

## CI

GitHub Actions (`.github/workflows/ci.yml`) runs on every pull request and push to `main`:

| Job | Steps |
| --- | --- |
| `backend` | PostgreSQL 16 service · Python 3.12 deps · 3.11 syntax check · Chromium · tectonic (bundle cached) · frontend build · `pytest` |
| `frontend` | `npm ci` · `tsc -b` · `vite build` |
| `docs` | endpoint reference up to date · `mkdocs build --strict` |
