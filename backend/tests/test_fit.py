"""Deal-breakers and match reasons: read from the posting's own words, checked before any model call, never guessed."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace
import pytest
import fit
import freshness
from config.profile import CandidateProfile
from db import Job
from schemas import Score
from tests.test_pipeline import mk, session, status  # noqa: F401  (fixture)
from workers import pipeline as P


@pytest.mark.parametrize("text,want", [
    ("The base salary range is $120,000 - $150,000 per year.", (120000, 150000, "USD")),
    ("Compensation: $120k–$150k plus equity", (120000, 150000, "USD")),
    ("Salary 120-150k USD", (120000, 150000, "USD")),
    ("Pay: £55,000 to £65,000", (55000, 65000, "GBP")),
    ("Gehalt / salary: 60.000 € per year", (60000, 60000, "EUR")),
    ("Pay rate: $50 - $60 per hour", (104000, 124800, "USD")),
    ("CTC: ₹12 - 18 LPA", (1200000, 1800000, "INR")),
    ("Salary: INR 12,00,000 per annum", (1200000, 1200000, "INR")),
    ("Stipend: ₹25,000 per month", (300000, 300000, "INR")),
    ("SF: base pay $180,000 - $200,000. Remote: base pay $150,000 - $170,000.", (180000, 200000, "USD")),
    ("Salary: $120,000.00 - $150,000.00 annually", (120000, 150000, "USD")), ("$25.50 an hour", (53040, 53040, "USD")),
    # not pay
    ("We raised $120 million in funding.", None), ("We raised a $50M Series B.", None), ("Sign-on bonus of $10,000", None),
    ("We process $500,000 per day in payments for customers", None), ("$1,500 learning budget per year", None),
    ("401(k) match and 20 days of paid leave", None), ("Competitive salary", None), ("Join our team of 1,200 people", None),
])
def test_salary(text, want):
    got = fit.salary(text)
    assert (got and (got["low"], got["high"], got["currency"])) == want


@pytest.mark.parametrize("text,want", [
    ("We are unable to sponsor visas for this role.", "no"), ("Visa sponsorship is not available.", "no"),
    ("Applicants must be authorized to work in the US without sponsorship.", "no"), ("Must be a U.S. citizen.", "no"),
    ("We don’t offer sponsorship at this time.", "no"),
    ("Don't worry about your visa, we sponsor work permits.", "yes"), ("Whether or not you need sponsorship, we welcome you.", ""),
    ("US citizenship is not required.", ""), ("We cannot relocate you but we offer visa sponsorship.", "yes"),
    ("Visa sponsorship available for strong candidates.", "yes"), ("We will sponsor your visa.", "yes"),
    ("Will you now or in the future require sponsorship?", ""), ("We sponsor local meetups.", ""), ("Great team.", ""),
])
def test_sponsorship(text, want):
    assert fit.sponsorship(text)[0] == want


@pytest.mark.parametrize("text,want", [
    ("5+ years of experience with Python", 5), ("3-5 years of professional experience", 3),
    ("2+ years of Go experience\n8 years of experience in software", 8), ("10+ years of experience preferred", 0),
    ("We have over 20 years of experience in banking", 0), ("Founded 15 years ago with experience in retail", 0), ("Growing fast", 0),
])
def test_years(text, want):
    assert fit.years_required(text)[0] == want


def test_reading_never_fails():
    """These run on whatever a page contains; an exception here would stop the job."""
    import random
    rnd, bits = random.Random(7), ["$", "₹", "1", "20", "000", ",", ".", " ", "k", "-", "to", "LPA", "salary", "years", "experience", "sponsor", "not", "\n", "%"]
    for _ in range(3000): fit.findings("x", "".join(rnd.choice(bits) for _ in range(30)), "job", prof(min_salary=1))


def test_levels():
    assert [fit.level_of(t) for t in ("Senior Backend Engineer", "Staff Engineer", "Engineering Manager", "Product Manager", "Senior Product Manager",
                                      "Backend Engineer", "Junior Developer")] == ["senior", "lead", "manager", "mid", "senior", "mid", "junior"]
    assert fit.level_of("Backend Engineer", "internship") == "intern"


JD = "Salary: $80,000 - $90,000 per year. We cannot sponsor visas. 8+ years of experience required. An active security clearance is a must."


def prof(needs=True, **rules):
    p = CandidateProfile.model_validate({"application": {"needs_sponsorship": needs, "years_experience": 4}, "search": {"deal_breakers": rules}})
    p.search.min_match_score = 60
    return p


def test_nothing_breaks_until_you_draw_a_line():
    items = fit.findings("Senior Engineer", JD, "job", prof())
    assert fit.broken(items) == "" and {f.key: f.level for f in items} == {"salary": "info", "sponsorship": "warn", "years": "warn"}


@pytest.mark.parametrize("rules,key", [({"min_salary": 100000}, "salary"), ({"no_sponsorship": True}, "sponsorship"), ({"max_years": 6}, "years"),
                                       ({"avoid_levels": ["senior"]}, "level"), ({"phrases": ["Security clearance"]}, "phrase")])
def test_each_deal_breaker(rules, key):
    items = fit.findings("Senior Engineer", JD, "job", prof(**rules))
    assert [f.key for f in items if f.level == "break"] == [key] and items[0].quote
    assert fit.broken(fit.findings("Engineer", "A nice job.", "job", prof(**rules))) == ""       # not stated: never held against it


def test_fair_comparisons():
    assert not fit.broken(fit.findings("E", "Salary: €80,000", "job", prof(min_salary=100000)))                  # another currency
    assert not fit.broken(fit.findings("E", "Salary: $80,000 - $120,000", "job", prof(min_salary=100000)))       # the top counts
    assert fit.broken(fit.findings("E", "Salary: $80,000", "job", prof(min_salary=100000, salary_currency="CAD")))
    assert not fit.broken(fit.findings("E", "We cannot sponsor visas.", "job", prof(needs=False, no_sponsorship=True)))


# ── in the pipeline ──────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def worker(session, monkeypatch):  # noqa: F811
    calls = SimpleNamespace(scored=[], tailored=[], score=80)
    async def score(jd, title, company, resume=None, llm=None):
        calls.scored.append(title); return Score(score=calls.score, matched_keywords=["Python"], missing_keywords=["Go"], reasoning="Strong Python overlap.")
    async def tailor(job_id, *a): calls.tailored.append(job_id); return SimpleNamespace(summary="s", fell_back=False)
    async def apply_job(job_id, jd): pass
    monkeypatch.setattr(P, "score_job", score); monkeypatch.setattr(P, "tailor_resume", tailor); monkeypatch.setattr(P, "apply_job", apply_job)
    monkeypatch.setattr(P, "load_resume", lambda: ""); monkeypatch.setattr(P, "load_profile", lambda: prof(min_salary=100000))
    return calls


async def test_deal_breaker_skips_before_the_model(session, worker):  # noqa: F811
    mk(session, "bad", "scraped", jd_text=JD); mk(session, "mine", "scraped", jd_text=JD, origin="user"); mk(session, "ok", "scraped", jd_text="Nice")
    for j in ("bad", "mine", "ok"): await P.process_job(j)
    assert worker.scored == ["mine", "ok"] and worker.tailored == ["mine", "ok"]                 # a job you added is never skipped
    with session() as s:
        assert s.get(Job, "bad").status == "skipped" and "below your minimum of 100,000" in s.get(Job, "bad").fit["skipped"]
        assert s.get(Job, "ok").fit == {"reasoning": "Strong Python overlap.", "matched": ["Python"], "skipped": ""}
    assert P.retry("bad") == "scraped"                                                            # you bring it back: it stays back
    await P.process_job("bad")
    assert worker.tailored[-1] == "bad" and status(session, "bad") == "tailored"


async def test_low_score_says_why_and_retry_holds(session, worker):  # noqa: F811
    worker.score = 45; mk(session, "low", "scraped")
    await P.process_job("low")
    with session() as s: assert s.get(Job, "low").fit["skipped"] == "Scored 45, below your minimum of 60"
    assert P.retry("low") == "scored"; await P.process_job("low")
    assert status(session, "low") == "tailored"


async def test_rescore_keeps_the_stage(session, worker):  # noqa: F811
    mk(session, "old", "needs_review", score=50)
    assert await P.rescore("old") == 80
    with session() as s: j = s.get(Job, "old"); assert (j.status, j.score, j.fit["reasoning"], json.loads(j.missing_keywords)) == ("needs_review", 80, "Strong Python overlap.", ["Go"])


# ── freshness ────────────────────────────────────────────────────────────────────────────────────────────────────────
NOW = datetime(2026, 12, 25)


def hint(**kw):
    kw = {"title": "Engineer", "jd_text": "", "times_reopened": 0, "discovered_at": NOW - timedelta(days=5)} | kw
    return [(h["level"], h["text"]) for h in freshness.hints(Job(id="x", **kw), NOW)]


def test_freshness_hints():
    assert hint(posted_at=NOW - timedelta(days=60)) == [("warn", "Posted 60 days ago")]
    assert hint(posted_at=NOW - timedelta(days=1)) == [("good", "Posted yesterday")]
    assert hint() == [("info", "No posting date; Seeko first saw it 5 days ago")]
    assert hint(posted_at=NOW, times_reopened=2, reopened_at=NOW)[0] == ("warn", "Closed, then reopened on 2026-12-25 (2 times)")
    assert hint(posted_at=NOW, title="General Application")[0][0] == "warn"
    assert len(hint(posted_at=NOW, jd_text="Not ready? Join our talent community.")) == 1           # boilerplate on real postings
    assert hint(posted_at=NOW, jd_text="Please note this is not an open position.")[0][0] == "warn"


def test_reopened_posting_is_remembered(migrated):
    from jobsearch.store import Store
    _, SL = migrated
    st = Store(SL); st.start_run("r1", {}, "t"); st.start_run("r2", {}, "t")
    p = {"source": "greenhouse", "company": "Acme", "title": "Engineer", "url": "https://x.test/1", "jd_text": "x"}
    [jid] = st.persist_run("r1", [p], [], [])["new_job_ids"]
    with SL() as s: s.get(Job, jid).closed_at = datetime(2026, 1, 1); s.commit()
    st.persist_run("r2", [], [{"job_id": jid, "source": "greenhouse", "url": p["url"]}], [])
    with SL() as s:
        j = s.get(Job, jid); assert j.closed_at is None and j.times_reopened == 1 and j.reopened_at
