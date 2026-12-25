---
hide:
  - navigation
---

# Seeko

**Seeko is a local job-application assistant.** It finds jobs and internships, tailors your LaTeX résumé to each one
without inventing anything, fills the application form, and waits for your approval before it submits. Everything it
finds and does is tracked in PostgreSQL and, if you connect it, in Notion.

![The Tracker tab](screenshots/tracker-light.png){ loading=lazy }

## How it works

```mermaid
flowchart LR
    A[Discover<br/><small>career pages · job boards<br/>· links you add</small>] --> B[Score<br/><small>match against<br/>your résumé</small>]
    B --> C[Tailor<br/><small>rephrase only<br/>existing facts</small>]
    C --> D[Fill the form<br/><small>profile · résumé ·<br/>answer bank</small>]
    D --> E{Approval gate}
    E -- you approve --> F[Submitted]
    E -- you skip --> G[Skipped]
    F --> H[Track<br/><small>agenda · board ·<br/>Notion · backup</small>]
```

Each step runs on its own in a background worker. You decide how far it may go:

- **Approval gate** (the default): every application stops with the form filled and waits for you to look at it.
- **Full-auto** (opt-in): Seeko submits by itself, up to a daily cap. It still stops for a CAPTCHA, two-factor
  authentication or a required question it cannot answer.

## Where to start

<div class="grid cards" markdown>

-   :material-rocket-launch-outline: **[Getting started](getting-started.md)**

    Install, configure a model, add your résumé and run your first search.

-   :material-view-dashboard-outline: **[Using Seeko](guide/pipeline.md)**

    The Pipeline, Setup and Tracker tabs, the command palette and keyboard shortcuts.

-   :material-cog-outline: **[Configuration](configuration.md)**

    Every setting, its default, and where to change it.

-   :material-puzzle-outline: **[Features](features/job-search.md)**

    Job search, tailoring, the answer bank, Notion, backups, notifications.

-   :material-api: **[API](reference/api.md) · [CLI](reference/cli.md)**

    Every endpoint and command, plus the live API explorer at `/docs`.

-   :material-shield-check-outline: **[Safety & privacy](security.md)**

    What Seeko will and will not do on your behalf.

</div>

## What you get

| | |
| --- | --- |
| **Careful discovery** | Greenhouse, Lever, Ashby and Workday boards through their public APIs; any other careers page browsed politely; LinkedIn, Indeed, Glassdoor and Internshala if you opt in. Known postings are never opened twice. |
| **Honest tailoring** | The model may only reword your summary, reorder skills and rephrase bullets. Every edit is checked; anything that adds a number, a tool or a fact is rejected. |
| **Better choices** | Why each job matches, deal-breakers checked before the model is called, signs of a stale posting, and who you know at the company. |
| **Form filling** | Fields are answered from your profile, your résumé and your saved answers. Unknown required questions are asked once, then remembered. |
| **Tracking** | Application board, a dated timeline per job, replies picked up from your inbox (read-only, you confirm each one), calendar file, follow-up agenda, daily digest, full-text search over every saved job description, CSV/JSON export. |
| **Integrations** | Live two-way Notion database, Slack / Discord / ntfy notifications, a backup PostgreSQL server. |
| **Fast to drive** | Command palette, keyboard shortcuts, bulk edits, a bookmarklet that sends any job page to Seeko. |

!!! info "Runs on your machine"
    Seeko is a local app: the UI and API listen on `127.0.0.1`, your data stays in a local (or your own) PostgreSQL
    database, and the only outside services it talks to are the job sites, your model endpoint, and the integrations
    you turn on.
