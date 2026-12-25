# Pipeline — the review queue

The Pipeline tab is where applications wait for you. Open it with ++g++ then ++p++.

![The Pipeline tab](../screenshots/pipeline.png){ loading=lazy }

## At the top

- **Readiness banner**: shown while something blocks the automation (no model, no résumé…). It links to the
  [Setup checklist](setup.md#checklist).
- **Stat cards**: jobs found (and how many are internships), forms awaiting your review, applications sent so far,
  and submissions today against the daily cap.
- **Run discovery** starts a search now. **Pause worker** stops the background worker after the job it is on;
  searches you start by hand still run.
- **Approve all ready (N)** appears when several forms are completely filled and only need your approval. It asks
  for confirmation, then submits them one by one.
- **＋ Add a job by link** opens the [add-a-job form](../features/adding-jobs.md).

## The queue

Filter with the pills (or keys ++1++–++5++):

| Filter | Shows |
| --- | --- |
| All | every job |
| Needs review | forms filled and paused for you |
| In progress | scraped, scored, tailoring, tailored, filling |
| Applied | applied by Seeko, or tracked as applied by you |
| Closed | skipped or failed |

Each card shows the title, company and source, the pipeline status, and the match score (0–100), plus *you know N* when you have contacts there. Move through the
queue with ++j++ / ++k++.

### Pipeline statuses

```mermaid
stateDiagram-v2
    direction LR
    [*] --> scraped: found / added
    scraped --> scored: score ≥ threshold
    scraped --> skipped: deal-breaker, or score < threshold
    scored --> tailoring
    tailoring --> tailored
    tailored --> applying
    applying --> needs_review: approval gate / something to answer
    applying --> applied: full-auto, clean form
    needs_review --> applied: you approve
    needs_review --> skipped: you skip
    needs_review --> tailored: answers saved → fill again
    scraped --> failed
    tailored --> failed
    [*] --> tracked: "I applied already"
```

A step that fails for a transient reason (timeout, rate limit, 5xx) goes back to the last finished step and is retried
with a growing pause, up to `AUTO_RETRY` times. Anything else marks the job **failed**; **Retry** re-queues it from the
furthest step it completed. A skipped job you bring back this way is not skipped again.

## Reviewing a job

Selecting a job opens its review:

- **Decision bar**: *Approve & submit* (++a++) and *Skip* (++s++) for a paused form. If the form needs answers, the
  bar says how many.
- **This form needs N answers from you**: questions the form asked that your profile and résumé do not answer. Answer
  them here and press *Save answers & fill again*; Seeko saves them to the [answer bank](../features/applying.md#answer-bank)
  and fills the form again. You can also type the answers straight into the open browser window and approve: Seeko
  learns them before submitting.
- **Why this job**: the reason for the score, what matches your résumé, and what the posting says about pay, sponsorship,
  seniority and its age. A skipped job says why. See [Choosing jobs](../features/choosing-jobs.md).
- **People you know**: contacts at the company, a draft message, and where asking for a referral stands. See
  [Contacts & referrals](../features/contacts.md).
- **Your tracking**: application status, applied date, next step and its date, notes. Edits reach Notion within
  seconds.
- **What changed**: the tailoring summary, and an audit of every accepted, rejected and reverted edit.
- **Missing from your résumé**: keywords the posting asks for that your résumé does not mention.
- **Fig. 1 — Résumé diff** (base → tailored) and **Fig. 2 — Compiled PDF**.
- **Fig. 3 — Filled application** (a screenshot taken before submitting).
- **Job description** as saved when the posting was found, and a **cover letter** drafted on request from your résumé
  and profile only.

!!! note "After a restart"
    The filled form lives in an open browser page. If Seeko restarts while a job is waiting, that page is gone: the job
    goes back to *tailored* and the form is filled again on the next pass.
