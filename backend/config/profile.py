from __future__ import annotations
import json
from pydantic import BaseModel, Field
from .settings import DATA_DIR

PROFILE_PATH = DATA_DIR / "candidate_profile.json"
RESUME_PATH = DATA_DIR / "base_resume.tex"


class Personal(BaseModel):
    name: str = ""; email: str = ""; phone: str = ""; location: str = ""
    linkedin: str = ""; github: str = ""; portfolio: str = ""


class AppMeta(BaseModel):
    work_authorization: str = ""; needs_sponsorship: bool = False
    salary_expectation: str = ""; notice_period: str = ""; years_experience: float = 0


class DealBreakers(BaseModel):
    """Lines you draw: a job that crosses one is skipped before the model sees it (fit.py). Everything is off by default."""
    min_salary: int = Field(0, ge=0)            # a year; compared with the top of the range a posting states
    salary_currency: str = "USD"
    no_sponsorship: bool = False                # skip when the posting rules out sponsorship and you need it
    max_years: int = Field(0, ge=0, le=50)      # skip when more years of experience are required; 0 = off
    avoid_levels: list[str] = Field(default_factory=list)     # fit.LEVELS, from the title
    phrases: list[str] = Field(default_factory=list)          # e.g. "security clearance"


class Search(BaseModel):
    role_titles: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_only: bool = False
    excluded_companies: list[str] = Field(default_factory=list)
    min_match_score: int = 60
    watchlist_urls: list[str] = Field(default_factory=list)   # ATS boards (API) or any careers page (browsed)
    job_types: list[str] = Field(default_factory=lambda: ["job", "internship"])
    deal_breakers: DealBreakers = Field(default_factory=DealBreakers)
    max_age_days: int = 30      # skip postings older than this when the page states a date; 0 = no limit


class CandidateProfile(BaseModel):
    personal: Personal = Field(default_factory=Personal)
    application: AppMeta = Field(default_factory=AppMeta)
    search: Search = Field(default_factory=Search)


def load_profile() -> CandidateProfile:
    if PROFILE_PATH.exists():
        return CandidateProfile.model_validate(json.loads(PROFILE_PATH.read_text()))
    return CandidateProfile()


def save_profile(p: CandidateProfile) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(p.model_dump_json(indent=2))


def load_resume() -> str:
    return RESUME_PATH.read_text() if RESUME_PATH.exists() else ""
