# Setup

Everything Seeko needs to run, in one long page. Open it with ++g++ then ++s++.

![The Setup tab](../screenshots/setup.png){ loading=lazy }

The **section index** on the left stays in view as you scroll. The ring shows how many checks are ready; a solid
**!** marks a section that blocks the automation, an outlined **!** one worth a look. Click a section to jump to it.

## Checklist

Every check with its state, worst first:

| Mark | Meaning |
| --- | --- |
| ✓ | ready |
| solid **!** | blocks the automation: nothing useful happens until it is fixed |
| outlined **!** | limits it (e.g. no target roles: every title counts as a match) |
| hollow dot | optional or informational (Notion, backup, notifications, the submission mode) |

**Fix** / **Review** jump to the section that fixes the item. Items fixed outside the UI (installing a LaTeX compiler,
installing Chromium) show the command instead. The same report: `GET /api/doctor` and `python -m jobsearch doctor`.

## Model

Base URL, API key and model, plus optional per-task models (scoring, tailoring, form filling) and extra headers.
**Test endpoint** checks connectivity, the model name and JSON output, and explains a 401, a missing `/v1` or an unknown
model. See [Configuration → Model](../configuration.md#model).

## Résumé

Upload `.tex`, `.pdf` or an Overleaf `.zip`. Uploads stay drafts until you press **Save as base**; the current base is
never overwritten by an upload. The panel shows the compiled PDF, compile errors with line numbers, and which parts of
the résumé tailoring may edit. Details: [Résumé & tailoring](../features/resume-tailoring.md).

## Candidate and Search

Your contact details and the application facts forms ask for (work authorization, sponsorship, salary expectation,
notice period, years of experience), then what to search for: role titles, keywords, locations, remote only, excluded
companies, minimum match score, job types, maximum posting age, and the company career pages to watch.
**Deal-breakers** (pay, sponsorship, years, level, words) skip jobs before the model reads them: see
[Choosing jobs](../features/choosing-jobs.md#deal-breakers).

## Answers

Questions application forms asked that your profile does not answer.

- **Waiting for you**: questions with no answer yet, or whose answer is not one of the options the last form offered.
  Shows how often each was asked and how many jobs are waiting on it.
- **Saved answers**: edit or remove any. Answers learned from a form you completed are marked *learned from a form*.
- **Add**: save an answer before any form asks (e.g. *What is your notice period?* → *30 days*).

Saving an answer fills again every paused form that was only waiting on answered questions.

## Sources

Turn career pages and job boards on or off, sign in to a board (opens a visible browser; sign in, then close it), and
set the browsing budget: postings per source, result pages, searches per board, the delay range, page loads per site per
day, the cool-down after a block, the Indeed country site, robots.txt, and the model double-check.

## Notion

Token, database ID and how often to read edits back. **Save & test**, **Set up database** (adds missing properties),
**Resync all**, **Pull edits now**, and live counters for pages, waiting pushes and errors. See [Notion](../features/notion.md).

## Backup

Shows the backup server in use, when it last copied and how many rows it holds, with **Back up now**. The server itself
is set in `.env`. See [Backup database](../features/backup.md).

## Notifications

Webhook URL, which events to send, and the follow-up settings (digest hour, reminder before a next step, follow-up after N days, automatic "No
response", retries after a timeout). **Save & send test** posts a test message. See
[Notifications & agenda](../features/notifications.md).

## Inbox

Email address, app password, server, folder and how often to read. **Save & test** logs in and opens the folder
read-only; **Check now** reads new email; **Read the last N days again** is for jobs you added after their emails arrived;
**Disconnect** forgets the password and deletes the stored extracts. See [Inbox reader](../features/inbox.md).

## Contacts

People you know at companies: import LinkedIn's `Connections.csv`, add someone by hand, search, delete. See
[Contacts & referrals](../features/contacts.md).
