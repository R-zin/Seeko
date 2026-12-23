from __future__ import annotations
import asyncio
from datetime import date
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from api.jobs import TIME, ser
from config.settings import update_settings
from db import Job, SessionLocal
from inbox.mailbox import MailboxError
from inbox.service import InboxError, service

router = APIRouter(prefix="/api/inbox", tags=["Inbox"])


class Accept(BaseModel):
    """All optional: without them the suggestion is applied as shown."""
    job_id: str | None = None                       # which job, when several fit
    application_status: str | None = Field(None, min_length=1, max_length=60)
    next_step: str | None = Field(None, max_length=300)
    next_step_date: date | None = None
    next_step_time: str | None = Field(None, pattern=TIME)


@router.get("")
def status():
    """Mailbox connection, last read, last error and how many suggestions wait."""
    return service.status()


@router.get("/suggestions")
def suggestions():
    """Emails that may change an application, newest first."""
    return service.suggestions()


@router.post("/suggestions/{message_id}/accept")
def accept(message_id: str, b: Accept):
    """Apply a suggestion to its job: the application status, and the next step when the email has a date."""
    try:
        job_id = service.accept(message_id, b.job_id, b.application_status, b.next_step, b.next_step_date, b.next_step_time)
    except LookupError: raise HTTPException(404)
    except InboxError as e: raise HTTPException(409, str(e))
    with SessionLocal() as s: return ser(s.get(Job, job_id))


@router.post("/suggestions/{message_id}/dismiss")
def dismiss(message_id: str):
    """Drop a suggestion; the job is not changed."""
    try: service.dismiss(message_id)
    except LookupError: raise HTTPException(404)
    except InboxError as e: raise HTTPException(409, str(e))
    return {"ok": True}


@router.post("/test")
async def test():
    """Log in to the mailbox and open the folder (read-only), without reading any message."""
    if not service.configured(): raise HTTPException(400, "fill in the server, address and app password first")
    def check():
        with service.open() as box: return box.folder
    try: return {"ok": True, "folder": await asyncio.to_thread(check)}
    except MailboxError as e: raise HTTPException(502, str(e))


@router.post("/scan")
async def scan(again: bool = False):
    """Read new email now. `again=true` goes back over the last INBOX_LOOKBACK_DAYS days."""
    try: return await service.scan(again)
    except InboxError as e: raise HTTPException(409, str(e))
    except MailboxError as e: raise HTTPException(502, str(e))


@router.post("/disconnect")
def disconnect():
    """Forget the app password and delete every stored email extract. Changes you accepted stay."""
    update_settings(imap_password="")
    return {"ok": True, "deleted": service.forget()}
