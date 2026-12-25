# Choosing jobs

Before you approve an application, its review shows **why this job**: how it matches your résumé, what the posting says
about pay, sponsorship and seniority, and how alive the posting looks. [People you know](contacts.md) there come next.

![Why this job: reasons on the left, facts from the posting on the right](../screenshots/why.png){ loading=lazy }

## Match reasons

The model that scores a job also says why, in one or two sentences, and lists what matches your résumé. Jobs scored before
this existed have a number but no reason: **Score again** asks the model once more. It never moves a job in the pipeline.

## Deal-breakers

Setup → **Search** → *Deal-breakers*. All are off until you set them.

| Deal-breaker | Skips a job when |
| --- | --- |
| Minimum pay, a year | the **top** of the stated range is below it. Hourly, daily and monthly pay is converted to a full-time year. Another currency is shown but not compared. |
| Rules out visa sponsorship | the posting says it does not sponsor (or wants citizens only) **and** *Needs visa sponsorship* is ticked under Candidate |
| Most years of experience asked | it requires more. For "3–5 years" the lower number counts; "preferred" years do not. |
| Levels to avoid | the title is at that level. No level in the title counts as mid-level. |
| Words to avoid | the title or description contains the word or phrase |

They are checked **before the model is called**, so a skipped job costs nothing. The job shows the reason and quotes the
sentence it came from.

- **Not stated is not a problem.** A posting without a salary is never skipped for its pay.
- **You have the last word.** **Retry** brings a skipped job back for good. Jobs you added yourself are never skipped, only flagged.
- New rules apply to jobs that have not been tailored yet; jobs already waiting for your review stay there, flagged.

!!! warning "Rules read English wording, and can misread it"
    Look through the *Closed* filter now and then, especially after setting a new deal-breaker.

## Freshness

| Hint | Meaning |
| --- | --- |
| Posted N days ago | from the posting's own date; marked from 30 days on |
| No posting date; Seeko first saw it N days ago | the posting may be older than that |
| Closed, then reopened | it left the company's board and came back. Recorded from this version on. |
| May collect applications for later | a talent pool, a general application, or a page that says it is not an open position |
| No longer listed | gone from its board, or past its closing date |

These are hints. An old posting can be a real job, so Seeko never skips one because of them (the separate *Skip postings
older than* setting does skip old ones during a search). It opens no extra pages to find them out.
