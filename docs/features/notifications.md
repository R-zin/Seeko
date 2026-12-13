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

The same message is not repeated within ten minutes, and a webhook that does not answer never slows down or fails the
pipeline. Links point at `APP_URL`.

## Agenda

Tracker → **Agenda** shows, and the daily digest sends:

- **Next steps** — overdue (up to two weeks), today, and the coming week.
- **Follow up** — applications at *Applied* or *Assessment* with no news for `FOLLOWUP_AFTER_DAYS` and no next step
  booked.
- **Closing soon** — open jobs you have not applied to, closing within five days.
- Forms waiting for approval and questions waiting for an answer.

### Daily digest

Sent once a day after `DIGEST_HOUR` (local time) when the `digest` event is enabled. Nothing is sent on a day with
nothing to say. Send one immediately from the Tracker or the command palette.

### Automatic "No response"

With `AUTO_GHOST_DAYS` above 0, applications still at *Applied* that long after you applied are marked *No response*
once a day (unless a next step is still planned). The change is logged and synced to Notion like any edit. Off by
default.
