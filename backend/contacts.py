"""People you know at companies, and asking them for a referral before you apply.

Everything here stays in your database: contacts are never sent to the model, to Notion or in a notification, and Seeko never
contacts anyone. It drafts a message from a fixed template, using only what you entered; you edit and send it.
"""
from __future__ import annotations
import csv
import io
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from db import Contact, Job, Referral, utcnow
from scraper.dedupe import norm_text

RELATIONS = {"colleague": "Worked together", "classmate": "Studied together", "friend": "Friend", "recruiter": "Recruiter", "met": "Met once", "": "Other"}
STATES = {"asked": "Asked", "agreed": "Agreed to refer", "referred": "Referred you", "declined": "Declined", "not_asking": "Not asking"}
MAX_CSV_ROWS = 40_000


class ContactError(ValueError):
    pass


def contact_dict(c: Contact) -> dict:
    return {k: getattr(c, k) for k in ("id", "name", "company", "role", "relation", "email", "link", "notes")}


def set_fields(c: Contact, **f) -> Contact:
    for k, v in f.items(): setattr(c, k, v.strip() if isinstance(v, str) else v)
    c.company_key = norm_text(c.company or "")
    if not (c.name or "").strip() or not c.company_key: raise ContactError("a contact needs a name and a company")
    if c.link and not c.link.lower().startswith(("https://", "http://")): raise ContactError("the link must start with https://")
    return c


def counts(s: Session) -> dict[str, int]:
    """Contacts per company key, for lists of jobs."""
    return dict(s.execute(select(Contact.company_key, func.count()).group_by(Contact.company_key)).all())


def for_job(s: Session, j: Job) -> list[dict]:
    key = norm_text(j.company or "")
    if not key: return []
    asked = {r.contact_id: r for r in s.scalars(select(Referral).where(Referral.job_id == j.id))}
    people = s.scalars(select(Contact).where(Contact.company_key == key).order_by(Contact.relation == "", Contact.name).limit(50))
    return [contact_dict(c) | {"state": asked[c.id].state if c.id in asked else None, "draft": draft(c, j)} for c in people]


def undecided(s: Session, job_id: str) -> int:
    """People you know at this job's company, when you have not yet decided about asking any of them."""
    j = s.get(Job, job_id)
    if j is None or s.scalar(select(Referral.id).where(Referral.job_id == job_id).limit(1)): return 0
    key = norm_text(j.company or "")
    return s.scalar(select(func.count()).select_from(Contact).where(Contact.company_key == key)) or 0 if key else 0


def set_state(s: Session, job_id: str, contact_id: int, state: str | None) -> None:
    if state is not None and state not in STATES: raise ContactError(f"state must be one of {', '.join(STATES)}")
    if s.get(Job, job_id) is None or s.get(Contact, contact_id) is None: raise LookupError
    r = s.scalar(select(Referral).where(Referral.job_id == job_id, Referral.contact_id == contact_id))
    if state is None:
        if r: s.delete(r)
        return
    if r is None:
        r = Referral(job_id=job_id, contact_id=contact_id); s.add(r)
    r.state = state
    if state != "not_asking" and r.asked_at is None: r.asked_at = utcnow()


_OPEN = {"colleague": "It has been a while since we worked together, and I hope you are doing well.",
         "classmate": "It has been a while since we studied together, and I hope you are doing well.",
         "friend": "Hope you are doing well!", "met": "We met a while ago, and I hope you are doing well."}


def draft(c: Contact, j: Job) -> dict:
    """{subject, text}. Fixed wording: it claims nothing about you that you did not enter."""
    from config.profile import load_profile
    first, me = c.name.split()[0], load_profile().personal
    hello = _OPEN.get(c.relation, "I hope you are doing well.")
    if c.relation == "recruiter":
        ask = f"I am interested in the {j.title} role at {j.company}. Are you the right person to talk to about it, or could you point me to them?"
    else:
        ask = (f"I am about to apply for the {j.title} role at {j.company} and saw that you work there. Would you be comfortable referring me, "
               "or telling me a little about the team? No problem at all if not.")
    text = "\n\n".join(x for x in (f"Hi {first},", hello, ask, j.url, "I can send my résumé and a short summary to make it easy.",
                                   "Thank you,\n" + (me.name or "[your name]")) if x)
    return {"subject": f"{j.title} at {j.company}", "text": text}


# ── import: LinkedIn's own export of your connections (Settings → Data privacy → Get a copy of your data) ──────────────
def import_csv(s: Session, raw: bytes) -> dict:
    """Add connections from Connections.csv. Running it again updates job changes and never touches your notes."""
    text = raw.decode("utf-8-sig", "replace")
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines[:20]) if "first name" in ln.lower() and "company" in ln.lower()), None)
    if start is None: raise ContactError("this is not LinkedIn's Connections.csv (no “First Name” and “Company” columns)")
    rows = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    have = {}
    for c in s.scalars(select(Contact)):
        have[("name", c.name.lower(), c.company_key)] = c
        if c.link: have[("link", c.link.rstrip("/").lower())] = c
    added = updated = skipped = 0
    for i, row in enumerate(rows):
        if i >= MAX_CSV_ROWS: break
        g = lambda k: next(((v or "").strip() for h, v in row.items() if isinstance(h, str) and h.strip().lower() == k and isinstance(v, str)), "")
        name, company, link = f"{g('first name')} {g('last name')}".strip()[:200], g("company")[:200], g("url")[:500]
        key = norm_text(company)
        if not name or not key: skipped += 1; continue
        if not link.lower().startswith(("https://", "http://")): link = ""
        c = (have.get(("link", link.rstrip("/").lower())) if link else None) or have.get(("name", name.lower(), key))
        if c is None:
            c = Contact(name=name, company=company, company_key=key, role=g("position")[:200], link=link, email=g("email address")[:200])
            s.add(c); added += 1
        elif (c.company, c.role) != (company, g("position")[:200]):
            c.company, c.company_key, c.role = company, key, g("position")[:200]; updated += 1
        have[("name", name.lower(), key)] = c
        if link: have[("link", link.rstrip("/").lower())] = c
    s.commit()
    return {"added": added, "updated": updated, "skipped": skipped}
