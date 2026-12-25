# API

Everything the UI does goes through a local REST API at `http://127.0.0.1:8000/api`. You can script Seeko with it.

## Interactive explorer

While Seeko runs, open **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**. Every endpoint is listed by area
with its description, parameters and request/response schemas, and **Try it out** sends real requests to your running
Seeko. A read-only alternative is at `/redoc`, and the raw schema at `/openapi.json`.

![The interactive API explorer](../screenshots/api-explorer.png){ loading=lazy }

The [endpoint list](api-endpoints.md) is generated from the same schema.

## Conventions

- JSON in, JSON out. Errors are `{"detail": "…"}` with a 4xx/5xx status: `404` unknown job/question/run, `409` a state
  conflict (e.g. approving a job that is not waiting), `422` invalid input (with the reason), `502` an outside service
  (Notion, a webhook, the backup server) refused.
- Timestamps are ISO 8601 in UTC without a zone (`2026-11-22T08:31:02`); dates you type (next step, applied on) are
  calendar days (`2026-11-25`).
- Secrets (`notion_token`, `notify_webhook_url`) are returned as `"***"`; send `"***"` back to leave them unchanged.
- There is no login: the API listens on `127.0.0.1` only. Requests a browser sends **from another website** are
  refused with `403` (Origin check), so a page you visit cannot act on your Seeko. `curl`, scripts and the CLI send no
  `Origin` header and are unaffected.

## Examples

=== "curl"

    ```bash
    # What is waiting for me?
    curl -s http://127.0.0.1:8000/api/agenda | jq '{review, questions, follow_up: [.follow_up[].title]}'

    # Search saved jobs (full-text, PostgreSQL websearch syntax)
    curl -s 'http://127.0.0.1:8000/api/jobs?q="data engineer" -senior&job_type=internship' | jq '.[].title'

    # Add a job by link and let Seeko apply
    curl -s -X POST http://127.0.0.1:8000/api/jobs/add \
         -H 'Content-Type: application/json' \
         -d '{"url": "https://boards.greenhouse.io/acme/jobs/123", "mode": "apply"}'

    # Record an interview
    curl -s -X PATCH http://127.0.0.1:8000/api/jobs/<job_id> \
         -H 'Content-Type: application/json' \
         -d '{"application_status": "interviewing", "next_step": "Onsite", "next_step_date": "2026-12-03"}'

    # Answer a form question once, for every future form
    curl -s -X POST http://127.0.0.1:8000/api/answers \
         -H 'Content-Type: application/json' \
         -d '{"question": "What is your notice period?", "answer": "30 days"}'
    ```

=== "Python"

    ```python
    import httpx

    api = httpx.Client(base_url="http://127.0.0.1:8000/api")

    # Start a search for internships only, then watch it
    run = api.post("/search/runs", json={"job_types": ["internship"]}).json()
    print(api.get(f"/search/runs/{run['run_id']}").json()["status"])

    # Everything interviewing, with next steps
    for j in api.get("/jobs", params={"application_status": "interviewing"}).json():
        print(j["title"], j["company"], j["next_step_date"])

    # Approve every completely filled form
    print(api.post("/pipeline/approve-ready").json()["approved"])
    ```

=== "JavaScript"

    ```js
    const api = (path, init) =>
      fetch(`http://127.0.0.1:8000/api${path}`, init).then(r => r.json())

    const status = await api('/pipeline/status')
    console.log(`${status.applied_today}/${status.daily_cap} today, ${status.ready_to_submit} ready`)

    // Export every open internship with its description
    location.href = 'http://127.0.0.1:8000/api/jobs/export?format=csv&job_type=internship&state=open'
    ```

## Most-used endpoints

| Task | Request |
| --- | --- |
| Readiness check | `GET /api/doctor` |
| Worker status | `GET /api/pipeline/status` |
| List / search jobs | `GET /api/jobs?q=&status=&source=&job_type=&state=&application_status=` |
| One job, with diff and open questions | `GET /api/jobs/{id}` |
| Add a job | `POST /api/jobs/add` |
| Track an application | `PATCH /api/jobs/{id}` |
| Approve / skip | `POST /api/pipeline/jobs/{id}/approve`, `…/skip` |
| Approve every ready form | `POST /api/pipeline/approve-ready` |
| Questions waiting / answer one | `GET /api/answers`, `PUT /api/answers/{key}` |
| Start / stop a search | `POST /api/search/runs`, `POST /api/search/cancel` |
| Agenda / send digest | `GET /api/agenda`, `POST /api/agenda/digest` |
| Emails to review / accept one | `GET /api/inbox/suggestions`, `POST /api/inbox/suggestions/{id}/accept` |
| Timeline of a job | `GET /api/jobs/{id}/timeline` |
| Score a job again | `POST /api/jobs/{id}/score` |
| Contacts / import | `GET /api/contacts`, `POST /api/contacts/import` |
| Note a referral | `PUT /api/jobs/{id}/referrals/{contact_id}` |
| Calendar file | `GET /api/agenda/calendar.ics` |
| Export | `GET /api/jobs/export?format=csv` |

The complete list: **[Endpoints](api-endpoints.md)**.
