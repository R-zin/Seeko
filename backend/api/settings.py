from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from config.settings import get_settings, update_settings
from config.profile import CandidateProfile, load_profile, save_profile

router = APIRouter(prefix="/api", tags=["Settings"])


SEARCH_KEYS = ("search_max_queries", "search_max_pages", "search_max_details", "search_delay_min_s", "search_delay_max_s",
               "search_revisit_days", "search_respect_robots", "search_llm_review", "indeed_host",
               "search_daily_pages", "search_block_cooldown_h")


class AppSettings(BaseModel):
    approval_mode: bool | None = None; daily_apply_cap: int | None = None; discovery_interval_min: int | None = None; min_match_score: int | None = None
    enabled_sources: list[str] | None = None; notion_token: str | None = None; notion_database_id: str | None = None
    search_max_queries: int | None = Field(None, ge=1, le=50); search_max_pages: int | None = Field(None, ge=1, le=20)
    search_max_details: int | None = Field(None, ge=1, le=500); search_delay_min_s: float | None = Field(None, ge=0, le=120)
    search_delay_max_s: float | None = Field(None, ge=0, le=300); search_revisit_days: int | None = Field(None, ge=0, le=365)
    search_respect_robots: bool | None = None; search_llm_review: bool | None = None; indeed_host: str | None = None
    search_daily_pages: int | None = Field(None, ge=1, le=5000); search_block_cooldown_h: float | None = Field(None, ge=0, le=720)
    notion_pull_interval_s: int | None = Field(None, ge=0, le=86400); backup_interval_s: int | None = Field(None, ge=5, le=86400)
    notify_webhook_url: str | None = Field(None, max_length=1000); notify_events: list[str] | None = None
    digest_hour: int | None = Field(None, ge=-1, le=23); followup_after_days: int | None = Field(None, ge=1, le=90)
    auto_ghost_days: int | None = Field(None, ge=0, le=365); auto_retry: int | None = Field(None, ge=0, le=10)
    app_url: str | None = Field(None, max_length=200); remind_before_min: int | None = Field(None, ge=0, le=1440)
    imap_host: str | None = Field(None, max_length=200, pattern=r"^[A-Za-z0-9.-]*$"); imap_port: int | None = Field(None, ge=1, le=65535)
    imap_user: str | None = Field(None, max_length=200); imap_password: str | None = Field(None, max_length=200)
    imap_folder: str | None = Field(None, max_length=200); inbox_interval_min: int | None = Field(None, ge=0, le=1440)
    inbox_lookback_days: int | None = Field(None, ge=1, le=365); inbox_use_model: bool | None = None


@router.get("/settings")
def get():
    """All runtime settings except the model (secrets are returned as "***")."""
    s = get_settings()
    return {"approval_mode": s.approval_mode, "daily_apply_cap": s.daily_apply_cap, "discovery_interval_min": s.discovery_interval_min, "min_match_score": s.min_match_score,
            "enabled_sources": s.enabled_sources, "notion_token": "***" if s.notion_token else "", "notion_database_id": s.notion_database_id,
            "notion_pull_interval_s": s.notion_pull_interval_s, "backup_interval_s": s.backup_interval_s,
            "notify_webhook_url": "***" if s.notify_webhook_url else "", "notify_events": s.notify_events,
            "digest_hour": s.digest_hour, "followup_after_days": s.followup_after_days, "auto_ghost_days": s.auto_ghost_days,
            "auto_retry": s.auto_retry, "app_url": s.app_url, "remind_before_min": s.remind_before_min,
            "imap_host": s.imap_host, "imap_port": s.imap_port, "imap_user": s.imap_user, "imap_password": "***" if s.imap_password else "",
            "imap_folder": s.imap_folder, "inbox_interval_min": s.inbox_interval_min, "inbox_lookback_days": s.inbox_lookback_days,
            "inbox_use_model": s.inbox_use_model} | {
            k: getattr(s, k) for k in SEARCH_KEYS}


@router.put("/settings")
def put(b: AppSettings):
    """Change runtime settings. Send only what changes; "***" for a secret means unchanged."""
    d = b.model_dump()
    for secret in ("notion_token", "notify_webhook_url", "imap_password"):   # "***" = unchanged (the UI never sees the real value)
        if d.get(secret) == "***": d[secret] = None
    cur = get_settings()
    if d["imap_host"] is not None and d["imap_host"] != cur.imap_host and cur.imap_password and d["imap_password"] is None:
        raise HTTPException(422, "enter the app password again: a saved password is never sent to a different server")
    if d.get("notify_webhook_url") and not d["notify_webhook_url"].startswith(("https://", "http://")):
        raise HTTPException(422, "the webhook URL must start with https://")
    if d.get("notify_events") is not None:
        d["notify_events"] = [e for e in d["notify_events"] if e in __import__("notify").EVENTS]
    update_settings(**d)
    if any(d[k] is not None for k in ("imap_host", "imap_user", "imap_password", "imap_folder", "inbox_interval_min")):
        from inbox.service import service
        service.wake()
    return {"ok": True}


@router.get("/profile")
def get_profile():
    """Your candidate profile: contact details, application facts and what to search for."""
    return load_profile()


@router.put("/profile")
def put_profile(p: CandidateProfile):
    """Replace your candidate profile."""
    save_profile(p); return {"ok": True}
