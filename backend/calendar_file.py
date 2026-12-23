"""Next steps as an iCalendar file (RFC 5545) that Google, Apple and Outlook calendars import. Event ids are stable, so
importing again updates an event instead of adding a second one."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from db import Job, utcnow

DURATION = timedelta(hours=1)


def _text(v: str) -> str:
    v = v.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return "\\n".join(v.splitlines())


def _fold(line: str) -> str:
    """Lines may be 75 bytes long at most; a continuation starts with a space."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > 74: out.append(cur); cur = " "
        cur += ch
    return "\r\n".join([*out, cur])


def start_of(j: Job) -> datetime | None:
    """When a next step starts, in this machine's zone (None without a time)."""
    if not (j.next_step_date and j.next_step_time): return None
    return datetime.combine(j.next_step_date, datetime.strptime(j.next_step_time, "%H:%M").time())


def build(jobs: list[Job], remind_min: int = 60) -> str:
    utc = lambda d: f"{d.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Seeko//Next steps//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "X-WR-CALNAME:Seeko next steps"]
    for j in jobs:
        if not j.next_step_date: continue
        at = start_of(j)
        when = ([f"DTSTART:{utc(at)}", f"DTEND:{utc(at + DURATION)}"] if at else
                [f"DTSTART;VALUE=DATE:{j.next_step_date:%Y%m%d}", f"DTEND;VALUE=DATE:{j.next_step_date + timedelta(days=1):%Y%m%d}"])
        lines += ["BEGIN:VEVENT", f"UID:{j.id}@seeko", f"DTSTAMP:{utcnow():%Y%m%dT%H%M%SZ}",
                  f"SEQUENCE:{int((j.updated_at - datetime(2026, 1, 1)).total_seconds() // 60) if j.updated_at else 0}", *when,
                  "SUMMARY:" + _text(f"{j.next_step or 'Next step'} — {j.company or j.title}"),
                  "DESCRIPTION:" + _text("\n".join(x for x in (f"{j.title} at {j.company}", j.url) if x))]
        if at and remind_min > 0:
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:-PT{remind_min}M", "DESCRIPTION:" + _text(j.next_step or "Next step"), "END:VALARM"]
        lines.append("END:VEVENT")
    return "\r\n".join(map(_fold, [*lines, "END:VCALENDAR"])) + "\r\n"
