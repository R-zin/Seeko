from __future__ import annotations
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from db import init_db
from api import llm as llm_api

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    import asyncio
    from workers import pipeline
    pipeline.recover_orphans()
    from jobsearch.store import Store
    if n := Store().mark_interrupted():
        from db import log
        log(f"{n} job search run(s) were interrupted by a restart; resume them from the Tracker or `python -m jobsearch resume`", "warn")
    from workers.notion_service import service as notion
    from backup import service as backup
    from inbox.service import service as inbox
    import agenda
    tasks = [asyncio.create_task(pipeline.loop()), asyncio.create_task(notion.run()), asyncio.create_task(backup.run()),
             asyncio.create_task(agenda.run()), asyncio.create_task(inbox.run())]
    yield
    for t in tasks: t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await pipeline.shutdown()


API_DESCRIPTION = """Local API behind the Seeko UI. Everything the UI does goes through these endpoints.

* Listens on 127.0.0.1 and has no login: it is meant for your own machine.
* Browser writes from other websites are refused (Origin check); scripts and the CLI send no Origin and are unaffected.
* Guides and concepts: the documentation site (`docs/`, built with MkDocs)."""

OPENAPI_TAGS = [
    {"name": "Pipeline", "description": "The worker and the review queue: approve, skip, fill again, retry."},
    {"name": "Jobs", "description": "Every job Seeko has seen: list, search, export, add your own, track your application."},
    {"name": "Answer bank", "description": "Form questions your profile does not answer, and your answers to them."},
    {"name": "Job search", "description": "Search runs: start, stop, resume, inspect."},
    {"name": "Agenda", "description": "Next steps, follow-ups, deadlines and the daily digest."},
    {"name": "Inbox", "description": "Read-only inbox reader: emails about your applications, as suggestions you accept or dismiss."},
    {"name": "Contacts", "description": "People you know at companies, and asking them for a referral."},
    {"name": "Résumé", "description": "Base résumé upload (.tex / .pdf / Overleaf .zip), drafts, compile."},
    {"name": "Settings", "description": "Runtime settings and your candidate profile."},
    {"name": "Model", "description": "The OpenAI-compatible model endpoint."},
    {"name": "Notion", "description": "Live two-way sync with your Notion tracker database."},
    {"name": "Notifications", "description": "Slack / Discord / ntfy / webhook notifications."},
    {"name": "Backup", "description": "The backup PostgreSQL server."},
    {"name": "Readiness", "description": "What still blocks the automation, with the fix for each item."},
    {"name": "Log", "description": "Recent log entries."},
]

app = FastAPI(title="Seeko", version="1.0", description=API_DESCRIPTION, openapi_tags=OPENAPI_TAGS, lifespan=lifespan)
app.include_router(llm_api.router)

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


def origin_allowed(origin: str) -> bool:
    """Browsers send Origin on cross-site writes. Only Seeko's own pages (local, or APP_URL) may change things."""
    from urllib.parse import urlsplit
    from config.settings import get_settings
    try:
        o = urlsplit(origin)
        own = urlsplit(get_settings().app_url)
    except ValueError:
        return False
    return o.scheme in ("http", "https") and (o.hostname in LOCAL_HOSTS or (o.scheme, o.netloc) == (own.scheme, own.netloc))


@app.middleware("http")
async def block_cross_site_writes(request, call_next):
    """CSRF guard for a local app without logins: a page on another site must not be able to submit applications
    (e.g. POST /api/pipeline/approve-ready) or change settings through your browser. Non-browser clients send no Origin."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        cross = request.headers.get("sec-fetch-site") == "cross-site"
        if (origin and not origin_allowed(origin)) or (cross and not origin):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "cross-site request refused"}, status_code=403)
    return await call_next(request)


@app.get("/api/health", tags=["Readiness"])
def health():
    """Liveness check."""
    return {"ok": True}

# routers added as modules land (see register() calls below)
def _register():
    for name in ("settings", "resume", "jobs", "pipeline", "search", "notion", "backup", "doctor", "answers", "notify",
                 "agenda", "inbox", "contacts", "logs"):
        try:
            mod = __import__(f"api.{name}", fromlist=["router"])
            app.include_router(mod.router)
        except ModuleNotFoundError as e:
            if e.name != f"api.{name}": raise
_register()

if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="ui")
