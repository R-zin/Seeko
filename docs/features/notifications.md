# Notifications & agenda

## Notifications

Hear about what needs you without keeping Seeko open. Set a webhook under **Setup → Notifications**, pick the events,
and press **Save & send test**.

=== "Slack"

    Create an incoming webhook and paste its `https://hooks.slack.com/services/…` URL. Messages arrive as text with a
    link back to Seeko.

=== "Discord"

    Channel settings → Integrations → Webhooks; paste the `https://discord.com/api/webhooks/…` URL. Mentions are
    disabled in Seeko's messages.

=== "ntfy (phone push)"

    Pick an unguessable topic and use `https://ntfy.sh/<topic>` (or your own ntfy server). Install the ntfy app and
    subscribe to the same topic. Tapping a notification opens Seeko.

=== "Anything else"

    Any other URL receives JSON:

    ```json
    {"event": "needs_review", "title": "Review: SRE at Hooli", "text": "Needs your answer to: …",
     "url": "http://127.0.0.1:5173/#pipeline", "data": {"job_id": "…"}}
    ```

| Event | When |
| --- | --- |
| `needs_review` | a form is filled and waiting for your approval, or for your answers |
| `applied` | Seeko submitted on its own (full-auto only; your own approvals are not announced) |
| `failed` | a job failed for good (after any automatic retries) |
| `new_jobs` | a search saved new jobs (the best five are listed) |
| `digest` | the daily follow-up digest |
| `inbox` | the [inbox reader](inbox.md) found news about an application (which job and what kind; never the email's text) |
| `reminder` | a next step with a time starts within `REMIND_BEFORE_MIN` minutes |

The same message is not repeated within ten minutes, and a webhook that does not answer never slows down or fails the
pipeline. Links point at `APP_URL`.

!!! note "Upgrading"
    If you saved settings before `inbox` and `reminder` existed, tick them once under Setup → Notifications.

## Agenda

Tracker → **Agenda** shows, and the daily digest sends:

- **Next steps** — overdue (up to two weeks), today, and the coming week.
- **Follow up** — applications at *Applied* or *Assessment* with no news for `FOLLOWUP_AFTER_DAYS` and no next step
  booked.
- **Closing soon** — open jobs you have not applied to, closing within five days.
- Forms waiting for approval and questions waiting for an answer.

### Reminders and calendar

Give a next step a **time** and Seeko reminds you `REMIND_BEFORE_MIN` (60) minutes before through your webhook, once.
Move it and you are reminded again.

**Add to calendar** on a job, or **Calendar file** in the Agenda for all upcoming steps, downloads an `.ics` file for
Google, Apple or Outlook calendar. Timed steps are one hour long with an alarm; steps without a time are all-day events.
Importing again updates the same events. A calendar app on the same computer can also subscribe to
`http://127.0.0.1:8000/api/agenda/calendar.ics`.

### Daily digest

Sent once a day after `DIGEST_HOUR` (local time) when the `digest` event is enabled. Nothing is sent on a day with
nothing to say. Send one immediately from the Tracker or the command palette.

### Automatic "No response"

With `AUTO_GHOST_DAYS` above 0, applications still at *Applied* that long after you applied are marked *No response*
once a day (unless a next step is still planned). The change is logged and synced to Notion like any edit. Off by
default.
