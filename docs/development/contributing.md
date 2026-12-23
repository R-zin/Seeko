# Contributing

## Set up

```bash
git clone https://github.com/R-zin/Seeko && cd Seeko
cd backend && uv venv --python 3.12 .venv && uv pip install -e ".[dev]" && .venv/bin/playwright install chromium
cd ../frontend && npm ci
cd .. && ./dev.sh
```

See [Testing](testing.md) for the suite and [Architecture](../reference/architecture.md) for the layout.

## Rules that keep Seeko safe

!!! danger "Never fabricate résumé content"
    Tailoring may only rephrase facts already in the base résumé. Keep `check_edit` and `validate` strict; every new
    guard needs a test that fails without it.

!!! warning "Approval first"
    The approval gate is the default. Full-auto is opt-in, capped per day, and must pause on CAPTCHA, 2FA or an
    unknown required field. Nothing submits outside `engine.submit()`.

!!! warning "Careful job search"
    Never re-read a known posting (check the database before opening pages). Keep per-source budgets and jittered
    delays. Stop a source at the first CAPTCHA, login wall or 429 — never work around one. Obey robots.txt on career
    pages.

- **The answer bank holds only your answers** — typed in the UI or into a paused form. The model never writes to it.
- **Integrations never block the pipeline.** Notion, notifications, the digest and the backup fail on their own.
- **Board selectors drift.** Keep them in `scraper/boards.py`; tests use fixtures, never live sites.

## Database changes

1. Change the model in `db.py`.
2. Add a migration in `backend/migrations/versions/` (`test_migrations_match_models` checks they agree).
3. A new table → add it to `backup.TABLES`.
4. A column Notion shows → add it to `NOTION_FIELDS` and `mcp_notion/schema.PROPS`. Bookkeeping columns
   (`notion_*`, `updated_at`) must never be in either, or the sync loops.
5. Core (non-ORM) writers that change shown columns set `notion_dirty` and call `db.jobs_changed()` themselves.

Graph state stays JSON-native (dicts, ISO date strings) so checkpoints serialize, and store writes stay idempotent.

## API changes

- Keep every state-changing endpoint under `/api/` so the cross-site write guard covers it. Never add allow-all CORS.
- Give new routes a router tag and a one-line docstring — it becomes the endpoint's summary in the
  [explorer](../reference/api.md) — then regenerate the endpoint reference:

    ```bash
    cd backend && .venv/bin/python ../docs/reference/gen_api.py
    ```

## UI changes

- Colours are monochrome tokens in `index.css`; `accent` / `ok` / `warn` are inks. Show state by fill, outline or
  shape — never by hue.
- Motion comes from `.anim-in`, `.anim-pop`, `.anim-fade`, `.stagger`, `.skeleton`; all turn off under
  `prefers-reduced-motion`.
- On the Tracker board, keep card layout stable on hover: a layout shift under the pointer breaks drag-and-drop.
- New screens: prototype in Stitch (project "Seeko — monochrome redesign") first.

## Documentation

These pages live in `docs/` and are built with MkDocs Material. Change the docs in the same pull request as the
behaviour they describe; CI builds them with `--strict`, so broken links fail the build.

## Pull requests

- One feature per pull request, with tests.
- Screenshots for UI changes.
- CI (backend, frontend, docs) must be green.
