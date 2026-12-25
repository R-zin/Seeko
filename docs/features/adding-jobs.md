# Adding a job you found

Jobs don't only come from searches. Add any posting yourself: by its link, by pasting it, or with one click from your
browser.

In the Pipeline, press **＋ Add a job by link** (or ++ctrl+k++ → *Add a job by link…*).

=== "Link"

    Paste the posting's URL and press **Preview**. Seeko reads the page **once**, the same careful way as a search:
    `robots.txt` is obeyed on careers pages, and a CAPTCHA or login wall stops it, with a suggestion to use the
    bookmarklet instead. Structured data (JSON-LD) is used when the page has it, otherwise the description element or
    the page text.

=== "Paste"

    Enter the title, company, location and description. A link is still needed if you want Seeko to apply; without
    one, the job can only be tracked.

=== "Bookmarklet"

    See [below](#bookmarklet): sends the page you are looking at, even on sites you are signed in to.

Then choose:

- **Tailor and fill it (waits for your approval)**: the job enters the pipeline. Jobs you add are never skipped for a
  low match score or a deal-breaker: you chose them.
- **I applied already — just track it**: the job is stored as *tracked* with application status *Applied*, dated
  today. Seeko never applies to it.

Duplicates are recognised by link and by company + title: adding a job Seeko already has returns that job (and, with
*I applied already*, marks it applied).

## Bookmarklet

The **＋ Seeko** link at the bottom of the add-a-job form is a bookmarklet. Drag it to your browser's bookmarks bar.
On any job page, click it:

1. It reads the page **in your tab**: your text selection if you made one, otherwise the job-description element or the
   main text, plus any JobPosting JSON-LD.
2. It opens Seeko in a new tab with that content in the URL fragment (`#add=…`), which is never sent to any server but
   Seeko itself.
3. Seeko shows a preview. Nothing is saved until you press **Add job**.

Because the content comes from your own browser, this works on sites you are signed in to, such as LinkedIn, without
Seeko ever opening those sites.

!!! tip
    On a busy page, select the job description before clicking the bookmarklet.

## From the command line

```bash
cd backend
.venv/bin/python -m jobsearch add https://boards.greenhouse.io/acme/jobs/123
.venv/bin/python -m jobsearch add --title "Platform Engineer" --company Initech --text @jd.txt --applied
```

## API

`POST /api/jobs/add` with `{"url": …}`, `{"title", "company", "location", "description"}` or `{"capture": …}`, plus
`"mode": "apply" | "applied"` and `"preview": true` to parse without saving. See the [API reference](../reference/api.md).
