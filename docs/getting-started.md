# Getting started

This page takes you from a fresh clone to your first reviewed application, in about fifteen minutes.

## 1. Requirements

| Tool | Version | Why |
| --- | --- | --- |
| Python | 3.11 or newer (3.12 recommended) | Backend, job search, form filling |
| Node.js | 20 or newer | Builds the UI; also runs Notion's MCP server if you use Notion |
| A LaTeX compiler | [tectonic](https://tectonic-typesetting.github.io) (recommended) or TeX Live (`pdflatex` / `xelatex`) | Compiles your tailored résumé |
| Chromium for Playwright | installed in step 2 | Reads job pages and fills forms |
| A language model | any OpenAI-compatible `/chat/completions` endpoint | Scoring, tailoring, filling |

PostgreSQL needs **no install**: with `DATABASE_URL` empty, Seeko starts an embedded PostgreSQL server and keeps its
data in `data/postgres`.

## 2. Install

=== "uv (recommended)"

    ```bash
    cd backend
    uv venv --python 3.12 .venv
    uv pip install -e ".[dev]"
    .venv/bin/playwright install chromium
    cd ../frontend && npm install
    ```

=== "pip"

    ```bash
    cd backend
    python3.12 -m venv .venv
    .venv/bin/pip install -e ".[dev]"
    .venv/bin/playwright install chromium
    cd ../frontend && npm install
    ```

Optionally copy the example environment file; everything in it can also be set from the UI.

```bash
cp .env.example .env
```

## 3. Start Seeko

```bash
./dev.sh
```

This starts the API on `http://127.0.0.1:8000` and the UI on **`http://127.0.0.1:5173`** (the UI proxies `/api` to the
API). Stop both with ++ctrl+c++.

??? tip "Serving the built UI from the API instead"
    `cd frontend && npx vite build` produces `frontend/dist`. When that folder exists, the API serves the UI itself at
    `http://127.0.0.1:8000`. Set `APP_URL=http://127.0.0.1:8000` so notification links point there.

## 4. Work through the checklist

Open **Setup**. The **Checklist** at the top lists everything that still blocks the automation, each with a **Fix**
button that jumps to the right section. The same check is available from the command line:

```bash
cd backend && .venv/bin/python -m jobsearch doctor
```

Go through it in order:

1. **Model.** Enter the base URL, API key and model, then **Test endpoint**. The test checks the connection, the model
   name and whether the endpoint can return JSON, and explains common mistakes (a wrong key, a missing `/v1`, an unknown
   model). Any OpenAI-compatible service works: OpenAI, OpenRouter, Ollama, vLLM, LM Studio, Groq, Together, LiteLLM.
2. **Résumé.** Upload a `.tex` file, a PDF, or an Overleaf `.zip`. Uploads are drafts: check the compiled PDF and the
   "what can be tailored" panel, then **Save as base**. See [Résumé & tailoring](features/resume-tailoring.md).
3. **Candidate.** Your name, email and phone, plus work authorization, notice period and similar facts that forms ask
   for. Forms are filled from these, verbatim.
4. **Search.** Target role titles, locations, job types (jobs and/or internships), and company career page URLs to
   watch.
5. **Sources.** Career pages are on by default. LinkedIn, Indeed, Glassdoor and Internshala are opt-in; see
   [Job search](features/job-search.md#job-boards).

Optional sections: [Notion](features/notion.md), [Backup](features/backup.md),
[Notifications](features/notifications.md).

## 5. Run your first search

On **Pipeline**, press **Run discovery** (or open the command palette with ++ctrl+k++ and choose *Run discovery now*).
New jobs appear in the queue as they are saved. The worker then scores each one, tailors your résumé and fills the
form.

## 6. Review and approve

Jobs waiting for you are marked **Needs review**. Select one to see:

- the résumé diff (base → tailored) and the compiled PDF,
- a screenshot of the filled form,
- any questions the form asked that Seeko could not answer.

Press **Approve & submit** (or ++a++) to submit, or **Skip** (++s++). The browser window with the filled form stays
open until you decide.

!!! success "That's it"
    From here on, Seeko keeps searching on the schedule you set and keeps the [Tracker](guide/tracker.md) up to date.
    Read [Using Seeko](guide/pipeline.md) for the day-to-day workflow.
