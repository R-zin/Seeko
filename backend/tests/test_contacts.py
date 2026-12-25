"""Contacts: matched by company, drafts that claim nothing, imports that repeat safely, and no submit past an open question."""
import pytest
from sqlalchemy import select
import contacts
import db
from db import Contact, Job, Referral
from tests.test_pipeline import _Closable, mk, session  # noqa: F401
from workers import pipeline as P

CSV = ('Notes:\n"When exporting your connection data, you may notice..."\n\nFirst Name,Last Name,URL,Email Address,Company,Position,Connected On\n'
       'Dana,Lee,https://www.linkedin.com/in/dana,,"Acme, Inc.",Engineer,01 Jan 2024\nSam,,https://www.linkedin.com/in/sam,,,Freelance,01 Jan 2024\n'
       'Kim,Roe,javascript:alert(1),kim@x.test,Globex,PM,01 Jan 2024\n')


def job(jid="j", company="Acme"):
    return Job(id=jid, source="x", company=company, title="Backend Engineer", url="https://acme.test/1", canonical_url=jid, dedupe_key=jid)


def test_import_twice_and_a_job_change(migrated):
    _, SL = migrated
    with SL() as s:
        assert contacts.import_csv(s, CSV.encode()) == {"added": 2, "updated": 0, "skipped": 1}
        c = s.scalar(select(Contact).where(Contact.name == "Dana Lee")); c.notes = "met at PyCon"; s.commit()
        assert s.scalar(select(Contact.link).where(Contact.name == "Kim Roe")) == ""
        assert contacts.import_csv(s, CSV.encode())["added"] == 0
        assert contacts.import_csv(s, CSV.replace('"Acme, Inc.",Engineer', "Hooli,Lead").encode("utf-8-sig")) == {"added": 0, "updated": 1, "skipped": 1}
        s.refresh(c); assert (c.company, c.company_key, c.role, c.notes) == ("Hooli", "hooli", "Lead", "met at PyCon")
        with pytest.raises(contacts.ContactError): contacts.import_csv(s, b"a,b\n1,2")


def test_matching_states_and_draft(migrated):
    _, SL = migrated
    with SL() as s:
        s.add_all([job(), job("other", "Acmeville")]); dana = contacts.set_fields(Contact(), name="Dana Lee", company="ACME Inc.", relation="colleague")
        s.add(dana); s.commit()
        [p] = contacts.for_job(s, s.get(Job, "j"))
        assert p["state"] is None and contacts.for_job(s, s.get(Job, "other")) == [] and contacts.counts(s) == {"acme": 1}
        assert p["draft"]["text"].startswith("Hi Dana,") and "Backend Engineer role at Acme" in p["draft"]["text"] and "https://acme.test/1" in p["draft"]["text"]
        assert contacts.undecided(s, "j") == 1
        contacts.set_state(s, "j", dana.id, "asked"); s.commit(); first = s.scalar(select(Referral.asked_at))
        contacts.set_state(s, "j", dana.id, "agreed"); s.commit()
        assert first and s.scalar(select(Referral.asked_at)) == first and contacts.undecided(s, "j") == 0
        contacts.set_state(s, "j", dana.id, None); s.commit(); assert contacts.undecided(s, "j") == 1
        contacts.set_state(s, "j", dana.id, "not_asking"); s.commit()
        assert contacts.undecided(s, "j") == 0 and s.scalar(select(Referral.asked_at)) is None
        with pytest.raises(contacts.ContactError): contacts.set_state(s, "j", dana.id, "maybe")
        with pytest.raises(LookupError): contacts.set_state(s, "nope", dana.id, "asked")


@pytest.mark.parametrize("who,submitted", [(None, True), ("undecided", False), ("not_asking", True)])
async def test_full_auto_waits_when_you_know_someone(session, monkeypatch, who, submitted):  # noqa: F811
    mk(session, "x", "tailored")            # company "c"
    if who:
        with session() as s:
            c = contacts.set_fields(Contact(), name="Dana", company="C"); s.add(c); s.flush()
            if who != "undecided": contacts.set_state(s, "x", c.id, who)
            s.commit()
    from types import SimpleNamespace as NS
    sent, told = [], []
    async def fake_open(name, headless=True): return _Closable(), _Closable()
    async def fill(*a, **k): return NS(ready=True, blockers=[], needs_human=[], questions=[], from_bank=0)
    async def submit(page): sent.append(1)
    monkeypatch.setattr(P, "open_context", fake_open); monkeypatch.setattr(P, "fill_application", fill); monkeypatch.setattr(P, "submit", submit)
    monkeypatch.setattr(P, "decide", lambda res: "submit"); monkeypatch.setattr(P, "_bank", lambda: ({}, []))
    monkeypatch.setattr(P, "load_profile", lambda: None); monkeypatch.setattr(P, "load_resume", lambda: "")
    monkeypatch.setattr(P.notify, "emit", lambda *a, **k: told.append(a))
    try:
        await P.apply_job("x", {"url": "u", "title": "t", "company": "c"})
        assert bool(sent) == submitted and ("x" in P.pending) != submitted
        if not submitted: assert told[0][0] == "needs_review" and "Dana" not in str(told) and P.ready_ids() == ["x"]
    finally: P.pending.clear()


def test_api():
    from fastapi.testclient import TestClient
    from main import app
    with TestClient(app) as c:
        with db.SessionLocal() as s: s.merge(job("ct-api", "Contoso")); s.commit()
        assert c.post("/api/contacts", json={"name": "Dana"}).status_code == 422
        assert c.post("/api/contacts", json={"name": "Dana", "company": "Contoso", "link": "javascript:x"}).status_code == 422
        cid = c.post("/api/contacts", json={"name": "Dana", "company": "Contoso Ltd", "relation": "friend"}).json()["id"]
        assert c.patch(f"/api/contacts/{cid}", json={"role": "CTO"}).json()["role"] == "CTO"
        assert c.get("/api/contacts?q=conto").json()["total"] == 1
        assert next(j for j in c.get("/api/jobs").json() if j["id"] == "ct-api")["knows"] == 1
        url = f"/api/jobs/ct-api/referrals/{cid}"
        assert c.put(url, json={"state": "nope"}).status_code == 422 and c.put(url, json={"state": "asked"}).status_code == 200
        d = c.get("/api/jobs/ct-api").json()
        assert d["contacts"][0]["state"] == "asked" and d["freshness"] and d["fit"]["reasoning"] == ""
        assert [e["detail"] for e in c.get("/api/jobs/ct-api/timeline").json() if e["kind"] == "referral"] == ["Dana"]
        assert c.post("/api/contacts/import", files={"file": ("x.csv", b"nope")}).status_code == 422
        assert c.post("/api/jobs/ct-api/score").status_code == 409                       # no model set up
        assert c.delete(f"/api/contacts/{cid}").status_code == 200 and c.get("/api/jobs/ct-api").json()["contacts"] == []
