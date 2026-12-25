# Applying & the answer bank

Once a résumé is tailored, Seeko opens the application in a browser, fills it, and stops before submitting (in the
default approval-gate mode).

## How a form is filled

```mermaid
sequenceDiagram
    participant W as Worker
    participant B as Browser
    participant A as Answer bank
    participant M as Model
    W->>B: open the posting, reveal the form (Apply tab, cookie banner, iframes)
    B-->>W: every visible field, tagged data-seeko-id
    W->>B: upload the tailored résumé to the résumé field
    W->>A: saved answers for these questions?
    A-->>W: answers that fit the field (matched to its options)
    W->>B: fill those fields — no model involved
    W->>M: remaining fields + profile + résumé + saved answers as facts
    M-->>W: answers, or null when not supported by your facts
    W->>B: fill confident answers
    W->>W: required fields still empty → questions for you
    W->>B: screenshot, then wait (approval gate) or submit (full-auto, clean form)
```

- Forms inside iframes and behind an *Apply* button or a cookie banner are handled; multi-step forms are followed with
  *Next* while every required field is answered.
- Only the résumé is uploaded automatically. A required cover-letter or other attachment field is left for you.
- The model must answer **only from your profile and résumé**. It returns *null* for anything it cannot support; it
  never invents employers, skills, numbers or personal data. Open-ended questions ("why this company?") get two to four
  truthful sentences grounded in your résumé and the job description.
- Legal, EEO and demographic questions get a "decline to answer" option when one exists, otherwise they are left for
  you.

## The gate

| Situation | Approval gate (default) | Full-auto |
| --- | --- | --- |
| Clean form, under the daily cap | waits for you | **submitted** |
| Daily cap reached | waits for you | waits for you |
| You know someone there and have not decided about asking | waits for you | waits for you |
| CAPTCHA, 2FA or login wall | waits for you | paused for you |
| Required question nobody could answer | waits for you, with the questions | paused for you |

Nothing is ever submitted except by `submit()`, which runs only on your approval or in full-auto on a clean form.

## Answer bank

A required question your profile and résumé do not answer (notice period, willingness to relocate, "how did you hear
about us") used to pause every form that asked it. Now it is asked **once**.

1. The form pauses and the question appears in the job's review under **This form needs N answers from you**, and in
   **Setup → Answers → Waiting for you**.
2. Answer it in either place, or type the answer into the open form and approve: Seeko reads what you typed just
   before submitting and saves it (*learned from a form*).
3. Every later form that asks the same question is filled from the bank first, without the model.
4. Saving an answer fills again every paused form that was only waiting on answered questions.

### Matching

- Questions are matched by their **normalised text**: case, punctuation, `*` and "(required)" are ignored, so
  *"Are you legally authorized to work in India? \*"* and *"are you legally authorized to work in india"* are the same
  question.
- For a select or radio field, a saved answer is matched to the form's **options**: the same text, or the single option
  that starts with it ("Yes" fills "Yes, I am authorized to work here"). If no option fits, or several do, the question
  is asked again and marked *not one of this form's options*.
- Checkboxes take yes/no answers.
- Saved answers are also given to the model as facts about you, so a differently worded question ("Can you relocate to
  Bengaluru?") can still use them.

!!! note "Only your own answers"
    The bank holds only answers you typed, in the UI or into a form. The model never writes to it.

## Approving, skipping, re-filling

| Action | Where | Effect |
| --- | --- | --- |
| Approve & submit | review, ++a++ | learns typed answers, submits, marks the job and its application *Applied* |
| Approve all ready | Pipeline, palette | approves every paused form that is completely filled |
| Skip | review, ++s++, Tracker bulk bar | closes the browser page, marks the job *skipped* |
| Fill again | after saving answers, or `POST /api/pipeline/jobs/{id}/refill` | closes the page, re-queues the job at *tailored* |
| Retry | review of a failed/skipped job, Tracker bulk bar | re-queues from the furthest completed step |
