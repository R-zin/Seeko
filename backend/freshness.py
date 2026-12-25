"""Hints about how alive a posting is. Hints only: nothing is ever skipped because of them (an old posting can be real)."""
from __future__ import annotations
import re
from datetime import datetime
from db import Job, utcnow

OLD_DAYS = 30
NEW_DAYS = 3
_FUTURE = re.compile(r"\b(?:talent (?:pool|pipeline|community)|general application|future (?:opportunities|openings|roles)|expression of interest|evergreen)\b", re.I)
_NOT_OPEN = re.compile(r"\bnot (?:currently )?(?:an? )?(?:active|open|current|actual|specific) (?:position|role|opening|vacancy|job)\b|\bevergreen (?:requisition|posting|role|position)\b", re.I)


def _d(n: int) -> str:
    return "today" if n <= 0 else "yesterday" if n == 1 else f"{n} days ago"


def hints(j: Job, now: datetime | None = None) -> list[dict]:
    """[{level: warn | good | info, text}] for one job, most telling first."""
    now, out = now or utcnow(), []
    add = lambda level, text: out.append({"level": level, "text": text})
    if j.closed_at: add("warn", f"No longer listed (since {j.closed_at:%Y-%m-%d})")
    if j.times_reopened:
        add("warn", f"Closed, then reopened{f' on {j.reopened_at:%Y-%m-%d}' if j.reopened_at else ''}" + (f" ({j.times_reopened} times)" if j.times_reopened > 1 else ""))
    if _FUTURE.search(j.title) or _NOT_OPEN.search(j.jd_text or ""): add("warn", "May collect applications for later rather than fill a job now")
    if j.posted_at:
        n = (now - j.posted_at).days
        if n >= OLD_DAYS: add("warn", f"Posted {n} days ago")
        else: add("good" if n <= NEW_DAYS else "info", f"Posted {_d(n)}")
    else:
        n = (now - j.discovered_at).days
        add("warn" if n >= OLD_DAYS else "info", f"No posting date; Seeko first saw it {_d(n)}")
    return out
