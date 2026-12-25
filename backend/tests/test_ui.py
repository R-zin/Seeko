"""The built UI in a real browser: Tracker tab (summary, application board drag-and-drop and menu, register filters),
command palette, keyboard shortcuts and theme. Needs frontend/dist (CI builds it first; locally: npx vite build)."""
import asyncio
import os
import socket
import threading
import time
from datetime import datetime, timedelta
import pytest
from playwright.async_api import async_playwright
import db
from db import Job, utcnow

DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist", "index.html")
if not os.path.exists(DIST):
    if os.environ.get("CI"):
        raise RuntimeError("frontend/dist is missing: CI must build the frontend before the backend tests")
    pytest.skip("frontend not built (cd frontend && npx vite build)", allow_module_level=True)


@pytest.fixture(scope="module")
def server():
    import uvicorn
    from main import app
    sock = socket.socket(); sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]; sock.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    for _ in range(200):
        if srv.started: break
        time.sleep(0.05)
    assert srv.started, "UI server did not start"
    now, today = utcnow(), datetime.now().date()
    rows = [("ui-a1", "Acme", "Backend Engineer", "interviewing", 88, "Onsite loop", 2),
            ("ui-a2", "Initech", "Platform Engineer", "assessment", 81, "Take-home", -1),
            ("ui-a3", "Globex", "Data Analyst Intern", "applied", 74, "", None),
            ("ui-a4", "Hooli", "Site Reliability Engineer", "offer", 96, "Offer call", 3),
            ("ui-a5", "Vercel", "Senior Backend Engineer", "applied", 91, "", None),
            ("ui-a6", "Stripe", "Staff Infra Engineer", "rejected", 70, "", None),
            ("ui-a7", "Umbrella", "ML Engineer", "not_applied", 79, "", None)]
    with db.SessionLocal() as s:
        for jid, co, title, app_status, score, step, d in rows:
            s.merge(Job(id=jid, source="greenhouse", company=co, title=title, url=f"https://jobs.test/{jid}",
                        canonical_url=f"https://jobs.test/{jid}", dedupe_key=f"ui|{jid}", jd_text="Python and SQL.",
                        status="tailored" if app_status == "not_applied" else "applied", score=score,
                        application_status=app_status, applied_at=None if app_status == "not_applied" else now - timedelta(days=9),
                        next_step=step, next_step_date=today + timedelta(days=d) if d is not None else None))
        s.commit()
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True; t.join(timeout=10)


@pytest.fixture
async def page(server):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1440, "height": 1800})   # tall: drags never scroll mid-gesture
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.errors = errors
        yield pg
        await b.close()


async def status_of(pg, jid: str) -> str:
    return await pg.evaluate(f"fetch('/api/jobs/{jid}').then(r => r.json()).then(j => j.application_status)")


async def test_tracker_summary_and_board(server, page):
    await page.goto(server + "/#tracker")
    board = page.get_by_role("heading", name="Application board")
    await board.wait_for()
    summary = page.get_by_label("Summary")
    assert "applications" in (await summary.inner_text()).lower()
    for col in ("Applied", "Assessment", "Interviewing", "Offer", "Closed"):
        await page.get_by_label(f"{col} column").wait_for()

    # drag a card to another column: its application status changes
    card = page.get_by_label("Applied column").get_by_role("listitem").filter(has_text="Senior Backend Engineer")
    await card.drag_to(page.get_by_label("Interviewing column"))
    await page.get_by_label("Interviewing column").get_by_text("Senior Backend Engineer").wait_for()
    for _ in range(40):
        if await status_of(page, "ui-a5") == "interviewing": break
        await asyncio.sleep(0.1)
    assert await status_of(page, "ui-a5") == "interviewing"

    # the card menu does the same without dragging (keyboard users)
    await page.get_by_label("Move Data Analyst Intern").select_option("rejected")
    await page.get_by_label("Closed column").get_by_text("Data Analyst Intern").wait_for()
    assert await status_of(page, "ui-a3") == "rejected"

    # jobs not applied to yet are not on the board
    assert not await page.get_by_label("Applied column").get_by_text("ML Engineer").count()
    assert page.errors == []


async def test_register_filter_and_bulk_bar(server, page):
    await page.goto(server + "/#tracker")
    await page.get_by_label("Application", exact=True).select_option("offer")
    reg = page.locator("section#s-03 tbody")
    await reg.get_by_text("Site Reliability Engineer").wait_for()
    await page.wait_for_function("() => document.querySelectorAll('section#s-03 tbody tr').length === 1")
    await page.get_by_label("Select Site Reliability Engineer").check()
    bar = page.get_by_role("toolbar", name="Bulk actions")
    assert "1 selected" in await bar.inner_text()
    await bar.get_by_role("button", name="Clear").click()
    await bar.wait_for(state="detached")
    assert page.errors == []


async def test_palette_shortcuts_and_theme(server, page):
    await page.goto(server + "/#pipeline")
    await page.get_by_role("heading", name="Queue").wait_for()
    await page.keyboard.press("Control+k")
    dialog = page.get_by_role("dialog", name="Command palette")
    await page.keyboard.type("Hooli")
    await dialog.get_by_role("option").filter(has_text="Site Reliability Engineer").wait_for()
    await page.keyboard.press("Enter")
    await dialog.wait_for(state="detached")
    await page.locator("[aria-current=true]").filter(has_text="Site Reliability Engineer").wait_for()

    await page.keyboard.press("?")
    await page.get_by_role("dialog", name="Keyboard shortcuts").wait_for()
    await page.keyboard.press("Escape")
    await page.keyboard.press("g"); await page.keyboard.press("t")
    await page.wait_for_function("() => location.hash === '#tracker'")
    await page.keyboard.press("t")
    await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'")
    assert page.errors == []


async def test_inbox_suggestion_next_step_time_and_timeline(server, page):
    """An email becomes a one-click update; the next step gets a time; both show on the job's timeline."""
    with db.SessionLocal() as s:
        s.merge(Job(id="ui-in", source="greenhouse", company="Wonka", title="Release Engineer", url="https://jobs.test/ui-in",
                    canonical_url="https://jobs.test/ui-in", dedupe_key="ui|ui-in", status="applied", application_status="applied", applied_at=utcnow()))
        s.flush()
        s.merge(db.InboxMessage(id="ui-m1", received_at=utcnow(), sender="Wonka <jobs@wonka.test>", subject="Interview invitation",
                                snippet="We'd like to invite you to an <b>interview</b>.", kind="interview", job_id="ui-in", state="pending"))
        s.commit()
    await page.goto(server + "/#tracker")
    card = page.get_by_role("region", name="From your inbox").get_by_role("listitem").filter(has_text="Release Engineer")
    await card.get_by_text("<b>interview</b>").wait_for()                    # shown as text, never as markup
    day = (datetime.now() + timedelta(days=2)).date().isoformat()
    await card.get_by_label("Date").fill(day); await card.get_by_label("Time").fill("14:30")
    await card.get_by_role("button", name="Mark interviewing").click()
    await page.get_by_label("Interviewing column").get_by_text("Release Engineer").wait_for()
    await page.locator("section#s-01").get_by_text(f"{day} 14:30").wait_for()

    await page.goto(server + "/#pipeline")
    await page.get_by_role("heading", name="Queue").wait_for()
    await page.evaluate("window.dispatchEvent(new CustomEvent('seeko:select-job', { detail: 'ui-in' }))")
    line = page.get_by_role("list", name="Timeline")
    await line.get_by_text("Interviewing").wait_for()
    assert "from email · Interview invitation" in await line.inner_text()
    await page.get_by_label("Time", exact=True).fill("15:00")
    await page.get_by_role("button", name="Save tracking").click()
    await line.get_by_text(f"{day} 15:00").wait_for()
    assert await page.get_by_role("link", name="Add to calendar").count() == 1
    assert page.errors == []


async def test_setup_inbox_section(server, page):
    await page.goto(server + "/#setup")
    sec = page.locator("section#s-10")
    await sec.get_by_label("Email address").wait_for()
    assert await sec.get_by_role("button", name="Save & test").is_disabled()      # needs an address and an app password
    assert not await sec.get_by_label("Let the model read unclear emails").is_checked()
    assert page.errors == []


async def test_why_panel_and_asking_for_a_referral(server, page):
    """A job in review shows why it matches and who you know there; asking is recorded, and nothing is sent."""
    from db import Contact
    with db.SessionLocal() as s:
        s.merge(Job(id="ui-fit", source="greenhouse", company="Wayne Inc", title="Senior Data Engineer", url="https://jobs.test/ui-fit",
                    canonical_url="https://jobs.test/ui-fit", dedupe_key="ui|ui-fit", status="needs_review", score=88, posted_at=utcnow() - timedelta(days=45),
                    jd_text="Salary: $120,000 - $150,000 per year. 5+ years of experience required.",
                    fit={"reasoning": "Strong overlap in Python and Airflow.", "matched": ["Python"], "skipped": ""}))
        s.add(Contact(name="Dana Lee", company="Wayne", company_key="wayne", relation="colleague")); s.commit()
    await page.goto(server + "/#pipeline")
    await page.get_by_role("heading", name="Queue").wait_for()
    await page.evaluate("window.dispatchEvent(new CustomEvent('seeko:select-job', { detail: 'ui-fit' }))")
    why = page.get_by_role("region", name="Why this job")
    await why.get_by_text("Strong overlap in Python and Airflow.").wait_for()
    facts = await why.get_by_role("list", name="From the posting").inner_text()
    assert "USD 120,000 – 150,000 a year" in facts and "5+ years" in facts and "Posted 45 days ago" in facts
    note = page.get_by_role("note").filter(has_text="You know Dana Lee at Wayne Inc")
    await note.wait_for()
    people = page.get_by_role("region", name="People you know")
    await people.get_by_role("button", name="Draft message").click()
    assert (await people.get_by_label("Message to Dana Lee").input_value()).startswith("Hi Dana,")
    await people.get_by_label("Referral from Dana Lee").select_option("asked")
    await note.wait_for(state="detached")
    assert page.errors == []


async def test_setup_deal_breakers_and_contacts(server, page):
    await page.goto(server + "/#setup")
    await page.locator("section#s-04").get_by_label("Minimum pay, a year").wait_for()
    sec = page.locator("section#s-11")
    await sec.get_by_label("LinkedIn Connections.csv").set_input_files({"name": "Connections.csv", "mimeType": "text/csv", "buffer":
        b"First Name,Last Name,URL,Email Address,Company,Position,Connected On\nLin,Park,https://www.linkedin.com/in/lin,,Stark,CTO,01 Jan 2024\n"})
    await sec.get_by_role("list", name="Contacts").get_by_text("Lin Park").wait_for()
    assert page.errors == []
