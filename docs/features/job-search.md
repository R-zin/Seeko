# Job search

Discovery is a [LangGraph](https://langchain-ai.github.io/langgraph/) graph (`backend/jobsearch/graph.py`). It finds
postings, never opens a posting it already knows, screens what it reads, and saves the keepers with their full
description.

```mermaid
flowchart LR
    plan --> collect
    collect -->|one branch per source| dedupe
    dedupe --> fetch
    fetch -->|one branch per source| screen
    screen -->|unstructured pages| review
    screen --> persist
    review --> persist
    persist --> finish
```

| Step | What happens |
| --- | --- |
| **plan** | Builds the run from your profile and settings: role titles × locations × job types per board (capped by `SEARCH_MAX_QUERIES`); career pages from the watchlist. Applies the daily page budget and skips sources still cooling down after a block. |
| **collect** | Per source, in parallel: ATS boards through their JSON APIs; careers pages and job boards browsed with Playwright (pagination, "Load more", links inside iframes). |
| **dedupe** | Drops leads already in the database (by canonical link, and by company + title) and pages rejected within `SEARCH_REVISIT_DAYS`. Known jobs get a *sighting* instead. |
| **fetch** | Reads each new posting (up to `SEARCH_MAX_DETAILS` per source; the rest wait for the next run). |
| **screen** | Keeps a posting only if its title matches a target role, its location fits, it is not too old or expired, the company is not excluded, and it has a real description. Classifies job vs internship and remote. |
| **review** | Optional (`SEARCH_LLM_REVIEW`): the model double-checks pages that had no structured data. |
| **persist** | Writes jobs, sightings and rejected pages idempotently; closes postings that left their board. |

## Sources

### Career pages (`watchlist`)

Add company career URLs under **Setup → Search**.

- **Greenhouse, Lever, Ashby, Workday** boards are read through their public JSON APIs: complete, fast and polite.
  When a board no longer lists a saved job, the job is marked **closed**.
- **Any other careers page** is browsed: Seeko follows its pagination and "Load more" buttons and reads links inside
  iframes. `robots.txt` is obeyed (`SEARCH_RESPECT_ROBOTS`).

### Job boards

LinkedIn, Indeed, Glassdoor and Internshala are **off by default** and opt-in under **Setup → Sources**. They are
browsed in a persistent, signed-in browser profile (`browser_data/<board>`): press **Sign in** once, sign in in the
window that opens, and close it.

!!! warning "Terms of service"
    These sites restrict automation in their terms and may limit your account. Keep volumes low. Seeko never solves or
    bypasses a CAPTCHA or login wall: the source stops for that run and the reason is shown under Tracker → Searches.
    For a single posting on these sites, the [bookmarklet](adding-jobs.md#bookmarklet) is the safer route.

## Careful by design

- **Already found = never re-read.** Every lead is checked against the database before its page is opened.
- **Budgets.** Per run: searches per board, result pages per search, postings per source. Across runs: at most
  `SEARCH_DAILY_PAGES` page loads per site per 24 h.
- **Pacing.** A random 3–8 s pause between page loads (`SEARCH_DELAY_MIN_S` / `SEARCH_DELAY_MAX_S`).
- **Blocks stop the source.** The first CAPTCHA, login wall or HTTP 429 stops that source for the run, and the site is
  left alone for `SEARCH_BLOCK_COOLDOWN_H` hours.

## Screening rules

| Rule | Detail |
| --- | --- |
| Title | All words of one- or two-word targets, two thirds of longer ones. Synonyms are understood (SDE / SWE / developer); "Sales Engineer" is not a "Software Engineer". |
| Job type | From the posting itself: schema.org `employmentType`, the title, the URL. |
| Location | Matches one of your locations, or remote (unless *remote only*). |
| Freshness | Posted within `max_age_days` (profile) and not past its stated expiry. |
| Company | Not in your excluded companies. |
| Description | A real job description, not a listing or a login page. |

Rejected pages are remembered with their reason, which you see per run under Tracker → Searches.
Pay, sponsorship and seniority are checked later, on saved jobs: see [Choosing jobs](choosing-jobs.md#deal-breakers).

## Runs: progress, stop, resume

Each run has an ID, which is also its LangGraph thread. Tracker → Searches shows the step a run is on. **Stop search**
ends it cleanly, and an interrupted or failed run can be **resumed**: checkpoints are kept in PostgreSQL, so completed
steps are not repeated. Only one search runs at a time.

## From the command line

```bash
cd backend
.venv/bin/python -m jobsearch run                                   # profile + settings
.venv/bin/python -m jobsearch run --title "Data Analyst" --type internship --source internshala --location Kochi
.venv/bin/python -m jobsearch runs                                  # recent runs
.venv/bin/python -m jobsearch resume <run_id>                       # continue an interrupted run
```

See the [CLI reference](../reference/cli.md). The graph can also be opened in LangGraph Studio:
`pip install "langgraph-cli[inmem]"` then `langgraph dev` in `backend/` (graph `job_search`).
