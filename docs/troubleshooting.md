# Troubleshooting

Start with the readiness check — it names most problems and where to fix them:

```bash
cd backend && .venv/bin/python -m jobsearch doctor
```

(or **Setup** → the checklist at the top.)

## Setup

??? question "“No endpoint configured: nothing is scored, tailored or filled.”"
    Setup → Model: enter base URL, key and model, then **Test endpoint**. Any OpenAI-compatible `/chat/completions`
    server works. If structured output is unsupported, Seeko falls back to JSON mode, then to prompting.

??? question "“No tectonic / pdflatex / xelatex on PATH”"
    Install [tectonic](https://tectonic-typesetting.github.io/) (a single binary) and make sure it is on `PATH`.
    The first compile downloads its package bundle, so it needs network access once.

??? question "Chromium for Playwright is missing"
    ```bash
    cd backend && .venv/bin/playwright install chromium
    ```
    If your system has its own Chromium, the Playwright version in the venv must match it.

??? question "Notion: “`npx` is not on PATH”"
    The Notion MCP server runs with `npx -y @notionhq/notion-mcp-server@2`. Install Node.js 20+ and restart Seeko.

??? question "Notion: properties are missing or have the wrong type"
    Setup → Notion → **Save & test** lists what is mapped; **Set up database** adds the missing properties. Properties
    with the wrong type are never written — change their type in Notion or delete them.

## Job search

??? question "A source stopped with “blocked” (CAPTCHA, login wall, 429)"
    That is deliberate. Open the site in the browser profile (`--show-browser`), sign in or solve the check yourself,
    and wait for the cooldown. Seeko will not retry that site until then.

??? question "A run found nothing new"
    Known postings are never read again, so later runs only report what is new. Check **Tracker → Searches** for the
    run's counts (seen, new, not a match, closed), and widen the target roles or locations if everything is "not a match".

??? question "A search was interrupted"
    Resume it from the last completed step:
    ```bash
    .venv/bin/python -m jobsearch resume <run_id>
    ```

??? question "“a job search is using the browser right now”"
    Adding a job by link reads the page in the same browser profiles as the search; wait for the run to finish, or
    use the bookmarklet or paste the description instead.

## Pipeline

??? question "A job is stuck in *needs review* with questions"
    The form asked something Seeko cannot answer from your data. Answer it in **Setup → Answers** (or in the review
    panel); the job is re-queued automatically once every question it waits on has an answer.

??? question "A job failed"
    Temporary failures (timeouts, network, model rate limits) retry automatically with back-off, up to `AUTO_RETRY`
    times. Others are marked failed with the reason — open the job, fix the cause, then **Retry** (or **Retry failed** for all of them).

??? question "The bot ignores a job"
    Seeko only works on open jobs whose application status is *Not applied*. Setting any other status (in the app or
    in Notion) stops it for that job — on purpose.

??? question "Tailored résumé went to two pages"
    Seeko runs one condense pass and then reverts the edits that grew most. If the base résumé is already full, trim
    it. `artifacts/<job id>/tailor_report.json` shows what was accepted, rejected and reverted.

## Inbox

??? question "The mail server refused the login"
    Use an app password, not your normal one. Seeko stops trying after a refusal until you change the settings, so it
    cannot lock your account.

??? question "An email was not picked up"
    The job must be in Seeko with the company's name as the email writes it, the email must be in the folder that is read,
    and the rules only know English. After adding a job, press **Read the last 30 days again** in Setup → Inbox.

## Database and backup

??? question "Where is my data?"
    ```bash
    .venv/bin/python -m jobsearch db
    ```
    prints the database in use and row counts. With an empty `DATABASE_URL` it is the embedded PostgreSQL in
    `data/postgres`.

??? question "“DATABASE_URL in settings.json is ignored”"
    `DATABASE_URL` and `BACKUP_DATABASE_URL` are read from the environment (`.env`) only, so a settings change
    cannot point Seeko at another database.

??? question "Restore refuses to run"
    `restore-backup` only writes into an empty primary. Use `--force` to overwrite one that has data.

## UI

??? question "Changes in the UI give 403 “cross-site request refused”"
    You opened Seeko from an address it does not know (another host name or a tunnel). Set `APP_URL` to that address.

??? question "Animations are missing"
    Your system asks for reduced motion; Seeko honours `prefers-reduced-motion`.
