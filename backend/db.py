"""Database models and engine.

PostgreSQL is the primary store: set DATABASE_URL (postgresql://user:pass@host/db), or leave it empty and an embedded
PostgreSQL server (pgserver) is started with its data in data/postgres. SQLite URLs still work (tests, legacy installs).
The engine is created lazily so importing this module never starts a database. Schema changes go through Alembic
(backend/migrations); `init_db()` upgrades to head and adopts databases created before migrations existed.
"""
from __future__ import annotations
import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)   # naive UTC, as stored

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
                        create_engine, event, false, func, inspect, select)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from config.settings import get_settings, DATA_DIR

BACKEND_DIR = Path(__file__).resolve().parent
PG_DATA_DIR = DATA_DIR / "postgres"
LEGACY_SQLITE = DATA_DIR / "seeko.db"
BASELINE_REVISION = "0001"
JSONType = JSON().with_variant(JSONB(), "postgresql")
# Full-text document for job search on PostgreSQL. Must stay identical to the GIN index in migration 0003.
FTS_DOC = "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(company, '') || ' ' || coalesce(jd_text, ''))"
UNMODELED_INDEXES = {"ix_jobs_fts"}   # expression index created by migration 0003 (PostgreSQL only)


class Base(DeclarativeBase): pass


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("dedupe_key"), UniqueConstraint("canonical_url"),
                      Index("ix_jobs_status", "status"), Index("ix_jobs_job_type", "job_type"),
                      Index("ix_jobs_discovered_at", "discovered_at"), Index("ix_jobs_closed_at", "closed_at"),
                      Index("ix_jobs_updated_at", "updated_at"), Index("ix_jobs_notion_dirty", "notion_dirty"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    source: Mapped[str] = mapped_column(String)
    company: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    location: Mapped[str] = mapped_column(String, default="")
    url: Mapped[str] = mapped_column(String)
    canonical_url: Mapped[str] = mapped_column(String)
    dedupe_key: Mapped[str] = mapped_column(String)
    jd_text: Mapped[str] = mapped_column(Text, default="")        # full job description, plain text
    is_easy_apply: Mapped[bool] = mapped_column(Boolean, default=False)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # scraped scored tailoring tailored applying needs_review applied failed skipped | tracked (added by you as applied)
    status: Mapped[str] = mapped_column(String, default="scraped")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    missing_keywords: Mapped[str] = mapped_column(Text, default="[]")
    tailored_summary: Mapped[str] = mapped_column(Text, default="")
    tailored_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    notion_page_id: Mapped[str] = mapped_column(String, default="")
    notion_dirty: Mapped[bool] = mapped_column(Boolean, default=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")
    # Job search tracking (migration 0002)
    job_type: Mapped[str] = mapped_column(String, default="job", server_default="job")   # job | internship
    employment_type: Mapped[str] = mapped_column(String, default="", server_default="")  # as stated by the posting
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    valid_through: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    jd_source: Mapped[str] = mapped_column(String, default="", server_default="")   # api | json-ld | selector | page
    relevance: Mapped[float | None] = mapped_column(Float, nullable=True)            # 0..1 match to the search
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    times_seen: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    first_run_id: Mapped[str] = mapped_column(String, default="", server_default="")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)   # gone from its board / expired (0003)
    # Application tracking, edited by the user in the app or in Notion (0004). See APPLICATION_STATUSES.
    application_status: Mapped[str] = mapped_column(String, default="not_applied", server_default="not_applied")
    next_step: Mapped[str] = mapped_column(String, default="", server_default="")        # e.g. "Technical interview"
    next_step_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_step_time: Mapped[str] = mapped_column(String, default="", server_default="")   # "HH:MM" local; "" = all day (0006)
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Any change to the row (ORM and Core updates alike); the backup mirror copies by it.
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow, onupdate=utcnow)
    # Notion sync bookkeeping (workers/notion_service.py). Not part of what Notion shows, so changing them never marks dirty.
    notion_hash: Mapped[str] = mapped_column(String, default="", server_default="")    # hash of the last pushed page
    notion_base: Mapped[dict | None] = mapped_column(JSONType, nullable=True)          # last synced two-way values
    notion_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notion_error: Mapped[str] = mapped_column(Text, default="", server_default="")
    notion_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    notion_retry_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 0005: where the job came from (search | user: added by link / bookmarklet - never auto-skipped for a low score),
    # questions its form is waiting on (answer_bank keys), and automatic retries of transient failures.
    origin: Mapped[str] = mapped_column(String, default="search", server_default="search")
    waiting_on: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 0007: why it scored as it did {reasoning, matched, skipped, overridden}, and postings that closed and came back.
    fit: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    reopened_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    times_reopened: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


# What the user tracks after (or instead of) Seeko applying. Free text is allowed too (a custom option made in Notion).
APPLICATION_STATUSES = {"not_applied": "Not applied", "applied": "Applied", "assessment": "Assessment",
                        "interviewing": "Interviewing", "offer": "Offer", "accepted": "Accepted", "rejected": "Rejected",
                        "withdrawn": "Withdrawn", "ghosted": "No response"}


def application_key(value: str | None) -> str:
    """'Interviewing' / 'interviewing' -> 'interviewing'; '' -> 'not_applied'; an unknown label is kept as written."""
    v = (value or "").strip()
    if not v: return "not_applied"
    low = v.lower()
    for key, label in APPLICATION_STATUSES.items():
        if low in (key, label.lower(), key.replace("_", " ")): return key
    return v[:60]


def update_application(job: "Job", **fields) -> None:
    """User edits to the tracking fields (from the app or from Notion). Marking a job applied without a date dates it now.
    A next step moved to another day without a new time loses its old time."""
    if "next_step_date" in fields:
        if not fields["next_step_date"]: fields["next_step_time"] = ""
        elif fields["next_step_date"] != job.next_step_date: fields.setdefault("next_step_time", "")
    if "application_status" in fields: job.application_status = application_key(fields.pop("application_status"))
    for k in ("applied_at", "next_step", "next_step_date", "next_step_time", "notes"):
        if k in fields: setattr(job, k, fields[k])
    if job.application_status == "applied" and job.applied_at is None and "applied_at" not in fields:
        job.applied_at = utcnow()


# Columns shown in Notion: a change to any of them marks the job for a Notion push (see _mark_notion_dirty).
NOTION_FIELDS = frozenset({"title", "company", "location", "url", "source", "status", "score", "tailored_summary",
                           "applied_at", "job_type", "employment_type", "is_remote", "posted_at", "valid_through",
                           "closed_at", "discovered_at", "jd_text", "application_status", "next_step",
                           "next_step_date", "notes"})


class LogEntry(Base):
    __tablename__ = "logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    level: Mapped[str] = mapped_column(String, default="info")
    job_id: Mapped[str] = mapped_column(String, default="")
    message: Mapped[str] = mapped_column(Text)


class SearchRun(Base):
    """One execution of the LangGraph job search. The id is also the LangGraph thread id (checkpoints)."""
    __tablename__ = "search_runs"
    __table_args__ = (Index("ix_search_runs_started_at", "started_at"),)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="running")   # running done failed interrupted
    trigger: Mapped[str] = mapped_column(String, default="manual")   # manual schedule cli api
    spec: Mapped[dict] = mapped_column(JSONType, default=dict)
    stats: Mapped[dict] = mapped_column(JSONType, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow, onupdate=utcnow)   # 0004


class SavedAnswer(Base):
    """An application-form question and your answer to it (applier/answers.py). `answer` None = waiting for you."""
    __tablename__ = "answer_bank"
    key: Mapped[str] = mapped_column(String, primary_key=True)        # normalized question text
    question: Mapped[str] = mapped_column(Text)                         # as last seen on a form
    kind: Mapped[str] = mapped_column(String, default="text", server_default="text")
    options: Mapped[list | None] = mapped_column(JSONType, nullable=True)   # choices on the last form that asked it
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String, default="", server_default="")   # you | learned (typed into a form)
    times_seen: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow, onupdate=utcnow)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AppState(Base):
    """Small persistent bookkeeping (e.g. the day the last digest went out)."""
    __tablename__ = "app_state"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[dict | list | str | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow, onupdate=utcnow)


class JobEvent(Base):
    """One change to an application: its status, or its next step. Written by the session events below, never by hand."""
    __tablename__ = "job_events"
    __table_args__ = (Index("ix_job_events_job_id", "job_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id", ondelete="CASCADE"))
    at: Mapped[datetime] = mapped_column(DateTime)                       # when it happened ("applied": the applied date)
    kind: Mapped[str] = mapped_column(String)                            # status | next_step
    old: Mapped[str] = mapped_column(Text, default="", server_default="")
    new: Mapped[str] = mapped_column(Text, default="", server_default="")
    source: Mapped[str] = mapped_column(String, default="", server_default="")   # you | notion | email | seeko | "" unknown
    detail: Mapped[str] = mapped_column(Text, default="", server_default="")     # e.g. the subject of the email
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class InboxMessage(Base):
    """An email about an application (inbox/). Only a short extract is stored, never the whole message."""
    __tablename__ = "inbox_messages"
    __table_args__ = (Index("ix_inbox_messages_state", "state"), Index("ix_inbox_messages_job_id", "job_id"))
    id: Mapped[str] = mapped_column(String, primary_key=True)            # hash of the Message-ID
    message_id: Mapped[str] = mapped_column(String, default="", server_default="")
    received_at: Mapped[datetime] = mapped_column(DateTime)
    sender: Mapped[str] = mapped_column(String, default="", server_default="")
    subject: Mapped[str] = mapped_column(Text, default="", server_default="")
    snippet: Mapped[str] = mapped_column(Text, default="", server_default="")
    kind: Mapped[str] = mapped_column(String)                            # confirmation assessment interview offer rejection
    read_by: Mapped[str] = mapped_column(String, default="rules", server_default="rules")   # rules | model
    job_id: Mapped[str | None] = mapped_column(String, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    candidates: Mapped[list | None] = mapped_column(JSONType, nullable=True)   # job ids when several fit
    event_title: Mapped[str] = mapped_column(Text, default="", server_default="")   # from a calendar invite
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    event_time: Mapped[str] = mapped_column(String, default="", server_default="")
    # pending (waiting for you) | accepted | dismissed | noted (told Seeko nothing new)
    state: Mapped[str] = mapped_column(String, default="pending", server_default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Contact(Base):
    """Someone you know at a company (contacts.py). Never sent anywhere."""
    __tablename__ = "contacts"
    __table_args__ = (Index("ix_contacts_company_key", "company_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String)
    company: Mapped[str] = mapped_column(String)
    company_key: Mapped[str] = mapped_column(String)                     # scraper.dedupe.norm_text(company)
    role: Mapped[str] = mapped_column(String, default="", server_default="")
    relation: Mapped[str] = mapped_column(String, default="", server_default="")   # contacts.RELATIONS
    email: Mapped[str] = mapped_column(String, default="", server_default="")
    link: Mapped[str] = mapped_column(String, default="", server_default="")
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Referral(Base):
    """Asking one contact about one job."""
    __tablename__ = "referrals"
    __table_args__ = (UniqueConstraint("job_id", "contact_id"), Index("ix_referrals_contact_id", "contact_id"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id", ondelete="CASCADE"))
    contact_id: Mapped[int] = mapped_column(Integer, ForeignKey("contacts.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(String)                           # contacts.STATES
    asked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


def get_state(key: str, default=None, session_factory=None):
    with (session_factory or SessionLocal)() as s:
        row = s.get(AppState, key)
        return default if row is None else row.value


def set_state(key: str, value, session_factory=None) -> None:
    with (session_factory or SessionLocal)() as s:
        row = s.get(AppState, key)
        if row is None: s.add(AppState(key=key, value=value))
        else: row.value = value
        s.commit()


class JobSighting(Base):
    """Every time a search run finds a job (new or already known). Unique per (run, job), so re-runs are idempotent."""
    __tablename__ = "job_sightings"
    __table_args__ = (UniqueConstraint("run_id", "job_id"), Index("ix_job_sightings_job_id", "job_id"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String, ForeignKey("search_runs.id", ondelete="CASCADE"))
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String)
    url: Mapped[str] = mapped_column(String)
    is_new: Mapped[bool] = mapped_column(Boolean, default=False)
    seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SeenUrl(Base):
    """Pages that were read and rejected (expired, not a posting, wrong location...). Not re-read for a while."""
    __tablename__ = "seen_urls"
    canonical_url: Mapped[str] = mapped_column(String, primary_key=True)
    source: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String, default="")
    reason: Mapped[str] = mapped_column(String)
    run_id: Mapped[str] = mapped_column(String, default="")
    seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ── Change notifications ─────────────────────────────────────────────────────────────────────────────────────────
# Any ORM change to a column Notion shows sets notion_dirty; after the commit, listeners (the Notion syncer) are woken.
# Core UPDATE/INSERT statements bypass these events: code that writes jobs that way sets notion_dirty itself and
# calls jobs_changed() (see jobsearch/store.py). The syncer also polls, so a change from another process (the CLI)
# is picked up within its poll interval.
_change_listeners: list[Callable[[], None]] = []


def on_jobs_changed(fn: Callable[[], None]) -> None:
    if fn not in _change_listeners:
        _change_listeners.append(fn)


def jobs_changed() -> None:
    for fn in list(_change_listeners):
        try:
            fn()
        except Exception:   # a listener must never break a commit
            pass


@event.listens_for(Session, "before_flush")
def _mark_notion_dirty(session: Session, _ctx, _instances) -> None:
    for obj in session.new:
        if isinstance(obj, Job):
            session.info["jobs_changed"] = True
    for obj in session.dirty:
        if not isinstance(obj, Job):
            continue
        state = inspect(obj)
        if any(state.attrs[k].history.has_changes() for k in NOTION_FIELDS):
            obj.notion_dirty = True
            session.info["jobs_changed"] = True


def next_step_text(step: str, day: date | None, at: str) -> str:
    return " · ".join(x for x in (step or "", " ".join(x for x in (day.isoformat() if day else "", at or "") if x)) if x)


def _was(state, key: str):
    h = state.attrs[key].history
    return h.deleted[0] if h.deleted else (h.unchanged[0] if h.unchanged else None)


def set_event_source(session: Session, source: str, detail: str = "") -> None:
    """Who makes the changes in this session (you | notion | email); without it the timeline says "seeko"."""
    session.info["event_source"], session.info["event_detail"] = source, detail


@event.listens_for(Session, "before_flush")
def _collect_job_events(session: Session, _ctx, _instances) -> None:
    """Timeline: status and next-step changes, whoever makes them (app, Notion, inbox, pipeline)."""
    rows, now = session.info.setdefault("job_events", []), utcnow()
    base = {"source": session.info.get("event_source", "seeko"), "detail": session.info.get("event_detail", ""), "updated_at": now}
    for obj in [*session.new, *session.dirty]:
        if not isinstance(obj, Job): continue
        state = inspect(obj)
        changed = lambda *ks: any(state.attrs[k].history.has_changes() for k in ks)
        new_status = obj.application_status or "not_applied"
        old_status = _was(state, "application_status") or "not_applied"
        if new_status != old_status:
            at = obj.applied_at if new_status == "applied" and obj.applied_at else now
            rows.append(base | {"job_id": obj.id, "at": at, "kind": "status", "old": old_status, "new": new_status})
        elif obj not in session.new and changed("applied_at") and obj.applied_at:
            session.info.setdefault("applied_moved", {})[obj.id] = obj.applied_at    # you corrected the applied date
        if changed("next_step", "next_step_date", "next_step_time"):
            old = next_step_text(*(_was(state, k) for k in ("next_step", "next_step_date", "next_step_time")))
            new = next_step_text(obj.next_step, obj.next_step_date, obj.next_step_time)
            if old != new:
                rows.append(base | {"job_id": obj.id, "at": now, "kind": "next_step", "old": old, "new": new})


@event.listens_for(Session, "after_flush")
def _write_job_events(session: Session, _ctx) -> None:
    """After the flush, so a new job's row exists before its events reference it."""
    rows, moved = session.info.pop("job_events", []), session.info.pop("applied_moved", {})
    if rows: session.connection().execute(JobEvent.__table__.insert(), rows)
    t = JobEvent.__table__
    for job_id, at in moved.items():
        session.connection().execute(t.update().where(t.c.job_id == job_id, t.c.kind == "status", t.c.new == "applied")
                                     .values(at=at, updated_at=utcnow()))


@event.listens_for(Session, "after_commit")
def _after_commit(session: Session) -> None:
    if session.info.pop("jobs_changed", False):
        jobs_changed()


@event.listens_for(Session, "after_rollback")
def _after_rollback(session: Session) -> None:
    for k in ("jobs_changed", "job_events", "applied_moved"): session.info.pop(k, None)


# ── Engine ──────────────────────────────────────────────────────────────────────────────────────────────────────
_engine: Engine | None = None
_engine_lock = threading.Lock()
_embedded = None


def normalize_url(url: str) -> str:
    """postgres:// and postgresql:// use psycopg 3 (the driver installed with this app)."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def embedded_postgres_url() -> str:
    """Start (or attach to) the embedded PostgreSQL server whose data lives in data/postgres."""
    global _embedded
    try:
        import pgserver
    except ImportError as e:  # pragma: no cover - pgserver is a declared dependency
        raise RuntimeError("DATABASE_URL is not set and the embedded PostgreSQL package (pgserver) is not installed. "
                           "Set DATABASE_URL=postgresql://user:pass@host:5432/seeko or `pip install pgserver`.") from e
    if _embedded is None:
        PG_DATA_DIR.mkdir(parents=True, exist_ok=True)
        _embedded = pgserver.get_server(str(PG_DATA_DIR), cleanup_mode="stop")   # data persists; process stops on exit
    return _embedded.get_uri()


def database_url() -> str:
    return normalize_url(get_settings().database_url.strip() or embedded_postgres_url())


def get_engine() -> Engine:
    global _engine
    with _engine_lock:
        if _engine is None:
            url = database_url()
            if url.startswith("sqlite"):
                db_path = make_url(url).database
                if db_path and db_path != ":memory:": Path(db_path).parent.mkdir(parents=True, exist_ok=True)
                _engine = create_engine(url, connect_args={"check_same_thread": False})
            else:
                _engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)
            SessionLocal.configure(bind=_engine)
    return _engine


class _LazySessionmaker(sessionmaker):
    """Binds to the engine on first use, so `from db import SessionLocal` stays import-time cheap."""
    def __call__(self, **local_kw):
        if self.kw.get("bind") is None and "bind" not in local_kw:
            get_engine()
        return super().__call__(**local_kw)


SessionLocal = _LazySessionmaker(expire_on_commit=False)


def alembic_include_object(obj, name, type_, reflected, compare_to) -> bool:
    """What Alembic compares: our tables only (LangGraph's checkpoint tables share the database), and not the
    expression index that only migration 0003 knows about."""
    if type_ == "table" and reflected and compare_to is None:
        return name in Base.metadata.tables
    if type_ == "index" and name in UNMODELED_INDEXES:
        return False
    return True


def alembic_config():
    from alembic.config import Config
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return cfg


def migrate(engine: Engine | None = None) -> None:
    """Upgrade the schema to head. Databases created by create_all() before migrations existed are stamped first."""
    from alembic import command
    eng = engine or get_engine()
    cfg = alembic_config()
    with eng.begin() as conn:
        cfg.attributes["connection"] = conn
        insp = inspect(conn)
        if insp.has_table("jobs") and not insp.has_table("alembic_version"):
            cols = {c["name"] for c in insp.get_columns("jobs")}
            command.stamp(cfg, "head" if "job_type" in cols else BASELINE_REVISION)
        command.upgrade(cfg, "head")


def init_db() -> None:
    eng = get_engine()
    migrate(eng)
    if eng.dialect.name == "postgresql":
        n = import_legacy_sqlite()
        if n: log(f"imported {n} job(s) from the previous SQLite database ({LEGACY_SQLITE.name}); the file was left untouched")


def import_legacy_sqlite(path: Path = LEGACY_SQLITE, session_factory=None) -> int:
    """First boot on PostgreSQL: copy jobs and logs from the old SQLite file so already-found jobs stay known.
    Runs only while the target has no jobs; never modifies the SQLite file. Returns the number of jobs copied."""
    sf = session_factory or SessionLocal
    if not path.exists():
        return 0
    with sf() as s:
        if s.scalar(select(func.count()).select_from(Job)):
            return 0
    from sqlalchemy import MetaData, Table
    src = create_engine(f"sqlite:///{path}")
    try:
        md = MetaData()
        if not inspect(src).has_table("jobs"):
            return 0
        jobs_t = Table("jobs", md, autoload_with=src)
        logs_t = Table("logs", md, autoload_with=src) if inspect(src).has_table("logs") else None
        job_cols = {c.key for c in Job.__table__.columns}
        with src.connect() as c:
            jobs = [{k: v for k, v in dict(r._mapping).items() if k in job_cols} for r in c.execute(select(jobs_t))]
            logs = [dict(r._mapping) for r in c.execute(select(logs_t))] if logs_t is not None else []
    finally:
        src.dispose()
    from jobsearch.classify import classify_job_type
    with sf() as s:
        for j in jobs:
            # Internship if either the stored value or the posting itself says so (old files have no job_type column).
            by_posting = classify_job_type(j.get("title") or "", j.get("employment_type") or "", j.get("url") or "")
            j["job_type"] = "internship" if "internship" in (j.get("job_type"), by_posting) else "job"
            j["last_seen_at"] = j.get("last_seen_at") or j.get("discovered_at")
            s.merge(Job(**j))
        for entry in logs:
            entry.pop("id", None)   # let the target assign ids (keeps its sequence valid)
            s.add(LogEntry(**entry))
        s.commit()
    return len(jobs)


def log(message: str, level: str = "info", job_id: str = "") -> None:
    with SessionLocal() as s:
        s.add(LogEntry(message=message, level=level, job_id=job_id)); s.commit()
