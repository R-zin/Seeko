"""Inbox reader: the mailbox is never changed, emails are sorted by wording, matched to the right job, and only suggest."""
import json
import re
from datetime import date, datetime, timedelta
import pytest
from sqlalchemy import select
from config.settings import get_settings, update_settings
from db import InboxMessage, Job, JobEvent
from inbox.mailbox import Mailbox, MailboxError, ReadOnlyPlain, ReadOnlyViolation, check_command, clean_password
from inbox.match import Ref, match, plausible
from inbox.message import Mail, parse, parse_invite
from inbox.rules import read
from inbox.service import InboxError, InboxService
from tests.fake_imap import FakeIMAP, mail

FUTURE = datetime.now().date() + timedelta(days=5)


def ics(day=FUTURE, at="1430", extra=""):
    return (f"BEGIN:VCALENDAR\nMETHOD:REQUEST\nBEGIN:VEVENT\nSUMMARY:Technical interview\\, Acme\nDTSTART:{day:%Y%m%d}T{at}00\n{extra}END:VEVENT\nEND:VCALENDAR")


# ── wording ──────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("subject,text,kind", [
    ("Thank you for applying to Acme", "We received your application. If your profile matches, we will invite you to an interview.", "confirmation"),
    ("Your application was sent to Acme", "Backend Engineer, Berlin", "confirmation"),
    ("Application received", "Our team will review your application and contact you to schedule a call. Only shortlisted candidates will get an interview.", "confirmation"),
    ("Thanks for applying", "Due to the high volume we are unable to respond to everyone. If you are not selected, we wish you well.", "confirmation"),
    ("Your application at Acme", "Thank you for your interest. Unfortunately, we have decided to move forward with other candidates.", "rejection"),
    ("Update on your application", "After the interview we will not be moving forward with your application.", "rejection"),
    ("Acme application", "We regret to inform you that the position has been filled.", "rejection"),
    ("Acme application", "We’ve chosen to pursue other candidates whose experience is closer.", "rejection"),
    ("Next steps with Acme", "Thanks for applying! We would like to invite you to a technical interview next week.", "interview"),
    ("Acme <> you", "Hi, I'd love to chat about the role. Could you share your availability for Tuesday?", "interview"),
    ("Interview confirmation", "Your interview with Dana is on Tuesday.", "interview"),
    ("Your next step: coding challenge", "Please complete the HackerRank test within 5 days.", "assessment"),
    ("Online assessment for Acme", "You have been invited to take an online assessment.", "assessment"),
    ("Good news from Acme", "We are delighted to offer you the position of Backend Engineer. Your offer letter is attached.", "offer"),
    ("Good news from Acme", "We are happy to offer you an interview.", "interview"),
    ("12 new jobs for you", "Acme is hiring. Thank you for applying in the past.", ""),
    ("Invoice 1234", "Your payment was received.", ""),
])
def test_wording(subject, text, kind):
    assert read(Mail(subject=subject, text=text)).kind == kind


def test_quoted_history_does_not_count():
    m = parse(mail("Dana <dana@acme.com>", "Re: Interview", "Unfortunately we are not moving forward.\n\nOn Mon, 1 Dec 2026, Dana wrote:\n> We are delighted to offer you the position").encode())
    assert read(m).kind == "rejection"
    m = parse(mail("Dana <dana@acme.com>", "Re: chat", "Thanks for applying!\n\nOn Mon, 1 Dec 2026 at 10:00, Dana <d@acme.com> wrote:\nWe will not be moving forward").encode())
    assert read(m).kind == "confirmation"


def test_invite_times():
    inv = parse_invite(ics())
    assert (inv.title, inv.day, inv.at) == ("Technical interview, Acme", FUTURE, "14:30")
    utc = parse_invite("BEGIN:VEVENT\nDTSTART:20261203T140000Z\nEND:VEVENT")
    win = parse_invite("BEGIN:VEVENT\nDTSTART;TZID=India Standard Time:20261203T193000\nEND:VEVENT")
    assert (utc.day, utc.at) == (win.day, win.at)                    # the same moment, whatever this machine's zone
    odd = parse_invite("BEGIN:VEVENT\nDTSTART;TZID=Mars/Base:20261203T193000\nEND:VEVENT")
    assert (odd.day, odd.at) == (date(2026, 12, 3), "")              # unknown zone: no time rather than a wrong one
    assert parse_invite("METHOD:CANCEL\n" + ics()) is None


# ── matching ─────────────────────────────────────────────────────────────────────────────────────────────────────────
REFS = [Ref("be", "Acme Inc.", "Backend Engineer", "applied"), Ref("sbe", "Acme Inc.", "Senior Backend Engineer (Remote)", "applied"),
        Ref("box", "Box", "Data Analyst", "applied"), Ref("new", "Globex", "Platform Engineer", "not_applied"),
        Ref("li", "LinkedIn", "SRE", "applied"), Ref("ini", "Initech", "ML Engineer", "applied")]


@pytest.mark.parametrize("m,want", [
    (Mail(sender="jobs@acme.com", subject="Senior Backend Engineer", text="hi"), ("sbe", [])),       # the longer title wins
    (Mail(sender="jobs@acme.com", subject="Your application: Backend Engineer", text="hi"), ("be", [])),
    (Mail(sender="jobs@acme.com", subject="Your application", text="hi"), (None, ["be", "sbe"])),    # cannot tell: you choose
    (Mail(sender="no-reply@greenhouse.io", subject="Your application", text="Thanks for applying to Initech"), ("ini", [])),
    (Mail(sender="a@shop.com", subject="Your order", text="Please check the box"), (None, [])),      # a word, not the company
    (Mail(sender="a@globex.com", subject="Hello", text="Our newsletter"), (None, [])),               # never applied there
    (Mail(sender="a@globex.com", subject="Platform Engineer", text="Thanks for applying"), ("new", [])),
    (Mail(sender="jobs@linkedin.com", sender_name="LinkedIn", subject="Your application was sent to Initech", text=""), ("ini", [])),
])
def test_match(m, want):
    assert match(m, REFS) == want


def test_unrelated_mail_is_not_opened():
    assert not plausible(Mail(sender="mum@family.org", sender_name="Mum", subject="Sunday lunch"), REFS)
    assert plausible(Mail(sender="dana@acme.com", subject="Tuesday?"), REFS)


# ── read-only ────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("cmd", [("STORE", "1", "+FLAGS", "(\\Deleted)"), ("SELECT", '"INBOX"'), ("EXPUNGE",), ("APPEND", "x"), ("DELETE", "x"),
                                 ("UID", "STORE", "1", "+FLAGS", "x"), ("UID", "MOVE", "1", "Trash"), ("UID", "COPY", "1", "x"),
                                 ("UID", "FETCH", "1", "(BODY[])"), ("UID", "FETCH", "1", "(RFC822)")])
def test_changing_commands_are_refused(cmd):
    with pytest.raises(ReadOnlyViolation): check_command(cmd[0], cmd[1:])


@pytest.fixture
def imap():
    srv = FakeIMAP(); yield srv; srv.close()


def opener(imap):
    return lambda host, port, user, pw, folder: Mailbox("127.0.0.1", imap.port, user, pw, folder, timeout=5, connect=lambda h, p, t: ReadOnlyPlain(h, p, t))


def test_connection_refuses_changes_and_never_marks_read(imap):
    imap.add(mail("a@acme.com", "Hi", "x"))
    with opener(imap)("h", 1, "me", "abcd abcd abcd abcd", "INBOX") as box:
        assert box.uidvalidity == "7" and box.uids(after=0) == [101] and box.uids(after=101) == []
        assert b"Subject: Hi" in box.headers([101])[0].raw and b"x" in box.body(101)
        for bad in (lambda: box.imap.store("1", "+FLAGS", "\\Seen"), lambda: box.imap.expunge(), lambda: box.imap.uid("STORE", "1", "+FLAGS", "x")):
            with pytest.raises(ReadOnlyViolation): bad()
    names = {re.match(r"(UID \w+|\w+)", c)[1].upper() for c in imap.commands}
    assert names == {"CAPABILITY", "LOGIN", "EXAMINE", "UID SEARCH", "UID FETCH", "LOGOUT"}
    assert all("PEEK" in c for c in imap.commands if "FETCH" in c)


def test_login_and_folder_errors(imap):
    with pytest.raises(MailboxError, match="app password") as e: opener(imap)("h", 1, "me", "wrong", "INBOX").__enter__()
    assert e.value.auth and "wrong" not in str(e.value)
    with pytest.raises(MailboxError, match="folder"): opener(imap)("h", 1, "me", imap.password, "Nope").__enter__()
    with pytest.raises(MailboxError): opener(imap)("h", 1, 'me"\r\nx DELETE INBOX', imap.password, "INBOX").__enter__()
    assert clean_password("abcd abcd abcd abcd") == "abcd" * 4 and clean_password("my pass word") == "my pass word"


# ── scan → suggestion → accept (both databases) ──────────────────────────────────────────────────────────────────────
@pytest.fixture
def conf():
    old = get_settings().model_dump()
    update_settings(imap_host="mail.test", imap_user="me@example.com", imap_password="abcd" * 4, inbox_use_model=False)
    yield
    update_settings(**{k: old[k] for k in ("imap_host", "imap_user", "imap_password", "inbox_use_model", "notify_webhook_url", "notify_events")})


@pytest.fixture
def box(migrated, imap, conf, monkeypatch):
    _, SL = migrated
    monkeypatch.setattr("inbox.service.log", lambda *a, **k: None)              # (writes to the app's own database)
    with SL() as s:
        for jid, co, title, st in [("a", "Acme", "Backend Engineer", "applied"), ("i", "Initech", "ML Engineer", "applied"),
                                   ("i2", "Initech", "Data Engineer", "applied"), ("g", "Globex", "Platform Engineer", "not_applied")]:
            s.add(Job(id=jid, source="careers", company=co, title=title, url=f"https://x/{jid}", canonical_url=f"https://x/{jid}",
                      dedupe_key=jid, application_status=st, status="tailored"))
        s.commit()
    asked = []
    async def model(m): asked.append(m); return "interview"
    svc = InboxService(SL, opener(imap), model); svc.asked, svc.SL = asked, SL
    return svc


def get(svc, model, key):
    with svc.SL() as s: return s.get(model, key)


async def test_rejection_is_one_click(box, imap):
    imap.add(mail("Acme Careers <no-reply@acme.com>", "Your application", "Unfortunately we will not be moving forward."))
    imap.add(mail("Mum <mum@family.org>", "Sunday lunch", "Private"))
    r = await box.scan()
    assert (r["read"], r["suggestions"]) == (1, 1)
    assert len([c for c in imap.commands if "BODY.PEEK[]" in c]) == 1          # the private email was never downloaded
    [sug] = box.suggestions()
    assert (sug["kind"], sug["job"]["id"], sug["sure"]) == ("rejection", "a", True)
    assert get(box, Job, "a").application_status == "applied"                  # nothing changes by itself
    box.accept(sug["id"])
    assert get(box, Job, "a").application_status == "rejected" and box.suggestions() == []
    with box.SL() as s: ev = s.scalars(select(JobEvent).where(JobEvent.job_id == "a", JobEvent.new == "rejected")).one()
    assert (ev.old, ev.source, ev.detail) == ("applied", "email", "Your application")
    with pytest.raises(InboxError): box.accept(sug["id"])


async def test_invite_fills_the_next_step(box, imap):
    imap.add(mail("Dana <dana@acme.com>", "Interview invitation", "We'd like to invite you to an interview.", ics=ics()))
    await box.scan()
    [sug] = box.suggestions()
    assert sug["event"] == {"title": "Technical interview, Acme", "date": FUTURE.isoformat(), "time": "14:30"}
    box.accept(sug["id"])
    j = get(box, Job, "a")
    assert (j.application_status, j.next_step, j.next_step_date, j.next_step_time) == ("interviewing", "Technical interview, Acme", FUTURE, "14:30")
    # a further round while already interviewing is news because of its date
    imap.add(mail("Dana <dana@acme.com>", "Interview invitation", "Your interview with Lee is confirmed.", ics=ics(FUTURE + timedelta(days=3))))
    imap.add(mail("Dana <dana@acme.com>", "Interview details", "Your interview with Dana is on Tuesday."))
    await box.scan()
    assert [x["event"]["date"] for x in box.suggestions() if x["event"]] == [(FUTURE + timedelta(days=3)).isoformat()]


async def test_scan_is_incremental_and_never_repeats(box, imap):
    imap.add(mail("a@acme.com", "Your application", "We have decided to go with other candidates.", mid="one"))
    await box.scan()
    box.dismiss(box.suggestions()[0]["id"])
    n = len(imap.commands); r = await box.scan()
    assert r["read"] == 0 and not any("FETCH" in c for c in imap.commands[n:])
    await box.scan(again=True)
    assert box.suggestions() == []                                             # dismissed stays dismissed
    imap.uidvalidity = 8                                                       # the server renumbered: start over, still no duplicates
    assert (await box.scan())["read"] == 1 and box.suggestions() == []


async def test_only_the_latest_news_is_suggested(box, imap):
    imap.add(mail("a@acme.com", "Thank you for applying", "We received your application."), datetime(2026, 12, 1))
    imap.add(mail("a@acme.com", "Online assessment", "Please complete the coding challenge."), datetime(2026, 12, 3))
    imap.add(mail("a@acme.com", "Your application", "Unfortunately you were not selected."), datetime(2026, 12, 9))
    await box.scan()
    assert [x["kind"] for x in box.suggestions()] == ["rejection"]
    with box.SL() as s: assert sorted(s.scalars(select(InboxMessage.state))) == ["noted", "noted", "pending"]


async def test_changing_the_job_yourself_settles_a_suggestion(box, imap):
    imap.add(mail("a@acme.com", "Online assessment", "Please complete the coding challenge."))
    await box.scan()
    with box.SL() as s: s.get(Job, "a").application_status = "interviewing"; s.commit()
    assert box.suggestions() == []


async def test_choose_between_jobs(box, imap):
    imap.add(mail("a@initech.com", "Your application", "Unfortunately you were not selected."))
    await box.scan()
    [sug] = box.suggestions()
    assert sug["job"] is None and {c["id"] for c in sug["candidates"]} == {"i", "i2"}
    with pytest.raises(InboxError): box.accept(sug["id"])
    with pytest.raises(InboxError): box.accept(sug["id"], job_id="a")
    box.accept(sug["id"], job_id="i2")
    assert get(box, Job, "i2").application_status == "rejected" and get(box, Job, "i").application_status == "applied"


async def test_receipt_marks_an_outside_application(box, imap):
    imap.add(mail("no-reply@greenhouse.io", "Thank you for applying to Globex", "Role: Platform Engineer."), datetime(2026, 12, 4, 9))
    imap.add(mail("a@hooli.com", "Thank you for applying", "We received your application."))
    assert (await box.scan())["unmatched"] == 1                                # not in Seeko: counted, not stored
    [sug] = box.suggestions(); box.accept(sug["id"])
    j = get(box, Job, "g")
    assert (j.application_status, j.applied_at) == ("applied", datetime(2026, 12, 4, 9))


async def test_model_is_opt_in_and_only_for_unclear(box, imap):
    unclear = "Thanks for applying! We would love to chat. Please complete the coding challenge."
    imap.add(mail("a@acme.com", "Hello", unclear, mid="u1"))
    await box.scan()
    assert box.asked == [] and box.suggestions()[0]["sure"] is False
    update_settings(inbox_use_model=True)
    imap.add(mail("a@initech.com", "ML Engineer", unclear, mid="u2"))
    imap.add(mail("a@initech.com", "Data Engineer", "Unfortunately you were not selected.", mid="u3"))
    await box.scan()
    assert [m.subject for m in box.asked] == ["ML Engineer"]
    assert next(x for x in box.suggestions() if x["job"]["id"] == "i")["read_by"] == "model"


async def test_refused_login_is_not_retried(box, imap):
    update_settings(imap_password="nope")
    with pytest.raises(MailboxError): await box.scan()
    assert box.status()["paused"] and "app password" in box.status()["last_error"] and "nope" not in json.dumps(box.status())
    update_settings(imap_password="abcd" * 4)
    assert not box.status()["paused"]


async def test_notification_leaves_the_email_out(box, imap, monkeypatch):
    import notify
    sent = []; monkeypatch.setattr(notify, "emit", lambda *a, **k: sent.append(a))
    imap.add(mail("Dana <dana@acme.com>", "Interview SECRET", "We would like to invite you to an interview SECRET."))
    await box.scan()
    assert sent and sent[0][0] == "inbox" and "Backend Engineer at Acme: interview" in sent[0][2]
    assert "SECRET" not in str(sent) and "dana" not in str(sent)


async def test_disconnect_forgets_everything(box, imap):
    imap.add(mail("a@acme.com", "Your application", "Unfortunately you were not selected."))
    await box.scan()
    assert box.forget() == 1 and box.suggestions() == []
    await box.scan(); assert len(box.suggestions()) == 1                       # position forgotten too


def test_api_keeps_the_password(conf):
    from fastapi.testclient import TestClient
    from main import app
    with TestClient(app) as c:
        assert c.get("/api/settings").json()["imap_password"] == "***"
        assert c.put("/api/settings", json={"imap_password": "***", "imap_folder": "INBOX"}).status_code == 200
        assert get_settings().imap_password == "abcd" * 4
        assert c.put("/api/settings", json={"imap_host": "evil.test", "imap_password": "***"}).status_code == 422
        assert get_settings().imap_host == "mail.test"
        assert c.post("/api/inbox/disconnect").status_code == 200
        assert c.get("/api/inbox").json()["configured"] is False
        assert c.post("/api/inbox/scan").status_code == 409
