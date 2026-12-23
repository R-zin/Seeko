# Tracker

Everything you have applied to, what needs doing next, and how the search is going. Open it with ++g++ then ++t++.

=== "Light"

    ![Tracker, light theme](../screenshots/tracker-light.png){ loading=lazy }

=== "Dark"

    ![Tracker, dark theme](../screenshots/tracker-dark.png){ loading=lazy }

## Summary

| Tile | Counts |
| --- | --- |
| Applications | jobs whose application status is anything past *Not applied*, except *Withdrawn* |
| Interviewing | *Interviewing* (and how many are in *Assessment*) |
| Offers | *Offer* and *Accepted* |
| Response rate | replies (assessment, interviewing, offer, accepted, rejected) ÷ applications |
| Awaiting reply | still at *Applied* (and how many you marked *No response*) |

## Agenda

**From your inbox** appears on top when an email says something new about an application: what it says, the job, and a
button that applies the change. Nothing changes until you press it. See [Inbox reader](../features/inbox.md).

Below it, three lists, refreshed every 30 seconds:

- **Next steps**: jobs with a next-step date that is overdue (up to two weeks), today, or in the coming week. Overdue
  ones carry a solid chip.
- **Follow up · N+ days**: applications still at *Applied* or *Assessment*, sent `FOLLOWUP_AFTER_DAYS` ago or more,
  with no next step booked. One click marks them *No response*, *Rejected* or *Interviewing*.
- **Closing soon**: open jobs you have not applied to whose posting closes within five days.

The header links to forms waiting for approval and questions waiting for an answer. **Send digest now** posts the same
list to your [notification webhook](../features/notifications.md); it also goes out by itself once a day.
**Calendar file** downloads every upcoming next step as an `.ics` file.

## Application board

![Dragging a card on the application board](../screenshots/board-drag.png){ loading=lazy }

Every application you sent, by stage: **Applied**, **Assessment**, **Interviewing**, **Offer** (offer and accepted)
and **Closed** (rejected, withdrawn, no response). Jobs you have not applied to are not on the board.

- **Drag** a card to another column to change its application status. The move shows at once and is undone if saving
  fails.
- Or use the card's **Move to…** menu, which also reaches statuses that have no column of their own (e.g. *Withdrawn*)
  and works from the keyboard.

Every change reaches Notion like any other edit. A job you mark anything but *Not applied* is never tailored or applied
to by Seeko again.

## Timeline

![Tracking fields and timeline of one job](../screenshots/timeline.png){ loading=lazy }

Every job keeps a dated history under *Your tracking* in the [Pipeline](pipeline.md): when it was found, each change of
application status and next step, who made it (you, Notion, an email you accepted, or Seeko), and the emails about it.
Applications from before this feature start with the date they were sent.

## Register

![The register with two rows selected](../screenshots/register-bulk.png){ loading=lazy }

Every job Seeko has seen.

- **Filter**: search (full-text over title, company and the saved description on PostgreSQL; supports
  `"exact phrase"`, `-exclude` and `OR`), posting open/closed, type, pipeline status, source and application status.
  **Reset** clears them.
- **Sort** by role, company, score or date found (click the column head).
- **Change** a job's application status straight from its row.
- **Bulk edit**: tick rows (or all shown) and use the bar at the bottom: set application status, skip, or retry failed.
- **Export CSV / JSON**: the filtered jobs with their full descriptions.
- The **Notion** column shows *synced*, *pending*, *error* (hover for the reason) or *deleted* (the page was deleted in
  Notion; *Resync all* recreates it).

## Controls

The submission mode (**Approval gate** / **Full-auto**, with a confirmation before switching to full-auto), the daily
cap, the auto-discovery interval and the default match threshold.

## Searches

Each search run: when and why it started, its status (a running search shows its current step and a progress bar),
postings found, already known, new (jobs and internships), rejected (hover for the reasons), and notes such as a source
that hit a CAPTCHA or a login wall, sources skipped while cooling down, postings that closed, and postings left for the
next run. **Search now** / **Stop search**; an interrupted or failed run can be **resumed** from its last completed
step.

## Log

The most recent 200 entries, filterable by level (the pills show counts). Errors never stop the worker.
