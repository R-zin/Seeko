"""Application timeline, next-step times, calendar files and the reminder."""
from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy import select, text
import agenda
import calendar_file
import db
import notify
from config.settings import get_settings, update_settings
from db import Job, JobEvent, update_application

NOW = datetime(2026, 11, 19, 13, 0)


def job(jid="j", **kw):
    return Job(id=jid, source="careers", company="Acme", title="Backend Engineer", url=f"https://x/{jid}", canonical_url=f"https://x/{jid}",
               dedupe_key=jid, **kw)


def events(SL, jid="j"):
    with SL() as s:
        return [(e.kind, e.old, e.new, e.source) for e in s.scalars(select(JobEvent).where(JobEvent.job_id == jid).order_by(JobEvent.id))]


def test_every_change_is_recorded_once(migrated):
    _, SL = migrated
    with SL() as s: s.add(job()); s.commit()
    assert events(SL) == []
    with SL() as s:
        db.set_event_source(s, "you"); j = s.get(Job, "j")
        update_application(j, application_status="applied", applied_at=datetime(2026, 11, 2, 12)); s.commit()
        update_application(j, next_step="Call", next_step_date=date(2026, 12, 3), next_step_time="14:30"); s.commit()
        j.notes = "nothing to see"; s.commit()
    with SL() as s:
        update_application(s.get(Job, "j"), application_status="interviewing"); s.rollback()          # never happened
        update_application(s.get(Job, "j"), application_status="ghosted"); s.commit()
    assert events(SL) == [("status", "not_applied", "applied", "you"), ("next_step", "", "Call · 2026-12-03 14:30", "you"),
                          ("status", "applied", "ghosted", "seeko")]
    with SL() as s:       # dated when you applied; a corrected date moves it
        assert s.scalars(select(JobEvent.at).order_by(JobEvent.id)).first() == datetime(2026, 11, 2, 12)
        s.get(Job, "j").applied_at = datetime(2026, 11, 5, 12); s.commit()
        assert s.scalars(select(JobEvent.at).order_by(JobEvent.id)).first() == datetime(2026, 11, 5, 12)


def test_new_job_already_applied(migrated):
    _, SL = migrated
    with SL() as s: s.add(job(application_status="applied")); s.commit()
    assert events(SL) == [("status", "not_applied", "applied", "seeko")]


def test_moving_the_day_drops_the_old_time():
    j = job(); update_application(j, next_step_date=date(2026, 12, 3), next_step_time="14:30")
    update_application(j, next_step_date=date(2026, 12, 3)); assert j.next_step_time == "14:30"
    update_application(j, next_step_date=date(2026, 12, 4)); assert j.next_step_time == ""


def test_upgrade_gives_old_applications_their_first_entry(sqlite_engine):
    from alembic import command
    from sqlalchemy.orm import sessionmaker
    db.migrate(sqlite_engine)
    SL = sessionmaker(sqlite_engine)
    with SL() as s:
        s.add(job(application_status="interviewing", applied_at=datetime(2026, 11, 1))); s.commit()
    with sqlite_engine.begin() as c:
        cfg = db.alembic_config(); cfg.attributes["connection"] = c
        command.downgrade(cfg, "0005")                                 # the timeline table is gone, the job is not
    db.migrate(sqlite_engine)
    assert events(SL) == [("status", "not_applied", "applied", "")]


def test_calendar_file():
    timed = job("t", next_step="Onsite, round 2; bring\nID", next_step_date=date(2026, 12, 3), next_step_time="14:30", updated_at=NOW)
    ics = calendar_file.build([timed, job("d", next_step_date=date(2026, 12, 4), updated_at=NOW), job("n")], 45)
    assert ics.count("BEGIN:VEVENT") == 2 and "UID:t@seeko" in ics and "TRIGGER:-PT45M" in ics
    assert "SUMMARY:Onsite\\, round 2\\; bring\\nID — Acme" in ics                # typed text cannot add calendar lines
    assert "DTSTART;VALUE=DATE:20261204" in ics and "DTEND;VALUE=DATE:20261205" in ics
    at = datetime(2026, 12, 3, 14, 30).astimezone(timezone.utc)
    assert f"DTSTART:{at:%Y%m%dT%H%M%SZ}" in ics
    long = calendar_file.build([job("l", next_step="é" * 200, next_step_date=date(2026, 12, 4), updated_at=NOW)])
    assert all(len(line.encode()) <= 75 for line in long.split("\r\n")) and "é" * 200 in long.replace("\r\n ", "")


@pytest.fixture
def hook(monkeypatch):
    sent = []
    async def send(event, title, text="", href=None, data=None, force=False): sent.append((event, title, text)); return True
    monkeypatch.setattr(notify, "send", send)
    old = get_settings().model_dump()
    update_settings(notify_webhook_url="https://hook.test/x", notify_events=["reminder"], remind_before_min=60)
    yield sent
    update_settings(**{k: old[k] for k in ("notify_webhook_url", "notify_events", "remind_before_min")})


async def test_reminder_once_per_time(migrated, hook):
    _, SL = migrated
    with SL() as s:
        s.add(job("soon", application_status="interviewing", next_step="Call", next_step_date=NOW.date(), next_step_time="13:45"))
        s.add(job("later", application_status="interviewing", next_step_date=NOW.date(), next_step_time="18:00"))
        s.add(job("allday", application_status="interviewing", next_step_date=NOW.date()))
        s.add(job("over", application_status="rejected", next_step_date=NOW.date(), next_step_time="13:30")); s.commit()
    assert await agenda.remind(SL, NOW) == 1 and await agenda.remind(SL, NOW + timedelta(minutes=5)) == 0
    assert hook == [("reminder", "13:45 — Call", "Backend Engineer at Acme")]
    with SL() as s: s.get(Job, "soon").next_step_time = "13:50"; s.commit()
    assert await agenda.remind(SL, NOW) == 1                                       # moved: remind again
    with SL() as s:
        j = s.get(Job, "soon"); j.next_step_date, j.next_step_time = NOW.date() + timedelta(days=1), "00:20"; s.commit()
    assert await agenda.remind(SL, NOW.replace(hour=23, minute=40)) == 1            # across midnight


def test_api():
    from fastapi.testclient import TestClient
    from main import app
    url = "/api/jobs/tl-api"
    with TestClient(app) as c:
        with db.SessionLocal() as s: s.merge(job("tl-api")); s.commit()
        assert c.get(url + "/calendar.ics").status_code == 404
        assert c.patch(url, json={"next_step_time": "10:00"}).status_code == 422
        assert c.patch(url, json={"next_step_date": "2030-01-02", "next_step_time": "25:00"}).status_code == 422
        r = c.patch(url, json={"application_status": "interviewing", "next_step": "Call", "next_step_date": "2030-01-02", "next_step_time": "10:00"})
        assert r.json()["next_step_time"] == "10:00"
        assert [(e["kind"], e["source"]) for e in c.get(url + "/timeline").json()] == [("found", "seeko"), ("status", "you"), ("next_step", "you")]
        assert "BEGIN:VEVENT" in c.get(url + "/calendar.ics").text and "UID:tl-api@seeko" in c.get("/api/agenda/calendar.ics").text
