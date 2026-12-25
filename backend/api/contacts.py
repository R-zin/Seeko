from __future__ import annotations
from typing import Literal
from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
import contacts
from db import Contact, SessionLocal

router = APIRouter(prefix="/api", tags=["Contacts"])
MAX_UPLOAD = 20_000_000


class ContactIn(BaseModel):
    """Someone you know at a company. When changing one, send only what changes."""
    name: str | None = Field(None, max_length=200)
    company: str | None = Field(None, max_length=200)
    role: str | None = Field(None, max_length=200)
    relation: Literal["colleague", "classmate", "friend", "recruiter", "met", ""] | None = None
    email: str | None = Field(None, max_length=200)
    link: str | None = Field(None, max_length=500)
    notes: str | None = Field(None, max_length=5000)


class ReferralIn(BaseModel):
    state: Literal["asked", "agreed", "referred", "declined", "not_asking"] | None = None    # null = undecided again


@router.get("/contacts")
def list_contacts(q: str = "", limit: int = 100):
    """People you know, by company. `q` searches name, company and role."""
    with SessionLocal() as s:
        stmt = select(Contact)
        if q.strip():
            like = f"%{q.strip().lower()}%"
            stmt = stmt.where(or_(func.lower(Contact.name).like(like), func.lower(Contact.company).like(like), func.lower(Contact.role).like(like)))
        total = s.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = s.scalars(stmt.order_by(Contact.company_key, Contact.name).limit(max(1, min(limit, 500))))
        return {"total": total, "contacts": [contacts.contact_dict(c) for c in rows]}


@router.post("/contacts")
def add(b: ContactIn):
    """Add a contact (name and company are required)."""
    with SessionLocal() as s:
        try: c = contacts.set_fields(Contact(), **{"name": "", "company": "", **b.model_dump(exclude_none=True)})
        except contacts.ContactError as e: raise HTTPException(422, str(e))
        s.add(c); s.commit(); return contacts.contact_dict(c)


@router.patch("/contacts/{contact_id}")
def change(contact_id: int, b: ContactIn):
    """Change a contact."""
    with SessionLocal() as s:
        c = s.get(Contact, contact_id)
        if c is None: raise HTTPException(404)
        try: contacts.set_fields(c, **b.model_dump(exclude_none=True))
        except contacts.ContactError as e: raise HTTPException(422, str(e))
        s.commit(); return contacts.contact_dict(c)


@router.delete("/contacts/{contact_id}")
def remove(contact_id: int):
    """Delete a contact and what was noted about asking them."""
    from sqlalchemy import delete
    from db import Referral
    with SessionLocal() as s:
        c = s.get(Contact, contact_id)
        if c is None: raise HTTPException(404)
        s.execute(delete(Referral).where(Referral.contact_id == contact_id)); s.delete(c); s.commit()     # (SQLite does not cascade)
    return {"ok": True}


@router.post("/contacts/import")
async def import_connections(file: UploadFile):
    """Import LinkedIn's Connections.csv (your own data export). Safe to repeat."""
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD: raise HTTPException(413, "the file is larger than 20 MB")
    with SessionLocal() as s:
        try: return contacts.import_csv(s, raw)
        except contacts.ContactError as e: raise HTTPException(422, str(e))


@router.put("/jobs/{job_id}/referrals/{contact_id}")
def referral(job_id: str, contact_id: int, b: ReferralIn):
    """Note where asking this person about this job stands. Seeko sends nothing."""
    with SessionLocal() as s:
        try: contacts.set_state(s, job_id, contact_id, b.state)
        except LookupError: raise HTTPException(404)
        s.commit()
    return {"ok": True}
