import socket
import threading
import time

import pytest
import uvicorn
from itsdangerous import URLSafeTimedSerializer
from playwright.sync_api import expect


@pytest.fixture
def demo_url(page, ready, monkeypatch):
    from desk.api import app
    from desk.store import accept
    from desk.worker import drain

    def local_webhook(event):
        receipt = accept(event)
        drain(1)
        return receipt

    monkeypatch.setattr("desk.web.deliver", local_webhook)

    ready("c1")
    monkeypatch.setenv("SESSION_SECRET", "browser-test")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            token = URLSafeTimedSerializer("browser-test", salt="desk-browser").dumps(
                {"role": "consultant", "subject": "Dina", "csrf": "test-csrf"})
            page.context.add_cookies([{"name": "desk_session", "value": token,
                                       "url": url + "/desk/", "httpOnly": True}])
            yield url
        finally:
            server.should_exit = True
            thread.join(timeout=5)


def test_payment_explanation(page, demo_url):
    page.goto(f"{demo_url}/desk/c1")
    expect(page.get_by_text("EGP 35,000 over", exact=True)).to_be_visible(timeout=1500)
    expect(page.locator('[dir="auto"]').first).to_be_visible()


@pytest.mark.parametrize("width", [1440, 390])
def test_approve_and_book(page, demo_url, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(demo_url + "/desk")
    expect(page.get_by_role("heading", name="Buyer inquiries")).to_be_visible()
    page.locator('a[href="/desk/c1"]').first.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("EGP 4,375 under", exact=True)).to_be_visible()
    page.locator('input[name="slot_ids"]').first.check()
    page.get_by_role("button", name="Approve offer").click()
    expect(page.get_by_text("Offer sent", exact=True).first).to_be_visible()
    page.get_by_role("button", name="Open buyer view").click()
    page.locator('input[name="slot_id"]').first.check()
    page.get_by_role("button", name="Confirm viewing").click()
    expect(page.get_by_text("Viewing booked", exact=True).first).to_be_visible()
    page.reload()
    expect(page.get_by_text("Viewing booked", exact=True).first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(demo_url + "/desk/c1")
    expect(page.get_by_text("Viewing booked", exact=True).first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_consultant_sees_question_beside_short_reply(page, demo_url, monkeypatch):
    from desk.store import Event, accept
    from desk.worker import drain

    monkeypatch.setenv("EXTRACT_MODE", "hybrid")
    monkeypatch.setattr("desk.extract._live", lambda *_: pytest.fail("Unexpected network"))
    for i, text in enumerate(["التجمع", "٢", "10m", "1m", "280k quarterly", "before 2029", "yes"]):
        accept(Event(event_id=f"turn{i}", conversation_id="guided", text=text))
        drain(1)
    page.goto(demo_url + "/desk/guided")
    evidence = page.locator(".fact").filter(has=page.locator('a[href="#event-turn6"]'))
    expect(evidence.get_by_text("Would you like to visit the model apartment?")).to_be_visible()
    expect(evidence.get_by_role("link", name="yes", exact=True)).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_buyer_entry_and_escaping(page, demo_url, db):
    page.goto(demo_url)
    page.get_by_role("button", name="Start buyer simulation").click()
    page.get_by_label("Message").fill('<img src=x onerror="window.bad=true">')
    page.get_by_role("button", name="Send message").click()
    expect(page.get_by_text("<img", exact=False)).to_be_visible()
    assert not page.evaluate("window.bad")
    page.reload()
    assert page.request.get(demo_url + "/sim/c1").status == 403
    assert db.execute("SELECT count(*) FROM conversations").fetchone() == (2,)


def test_example_inbox_and_filters(page, demo_url):
    page.goto(demo_url)
    page.get_by_role("button", name="Open consultant inbox").click()
    page.get_by_role("button", name="Load examples").click()
    expect(page.locator(".inquiry")).to_have_count(5)
    page.get_by_role("button", name="Ready").click()
    expect(page.locator(".inquiry:visible")).to_have_count(3)
    page.get_by_role("button", name="All").click()
    page.get_by_label("Find inquiry").fill("NC-105")
    expect(page.locator(".inquiry:visible")).to_have_count(1)
    page.get_by_label("Find inquiry").fill("")


def test_start_inquiry_from_inbox_and_return(page, demo_url):
    page.context.clear_cookies()
    page.goto(demo_url + "/desk")
    page.get_by_role("button", name="Open consultant inbox").click(timeout=2000)
    page.get_by_role("button", name="New inquiry").click(timeout=2000)
    page.locator("[data-suggestion]").first.click()
    page.get_by_role("button", name="Send message").click()
    expect(page.locator(".thread .ask")).to_have_count(1)
    page.get_by_role("link", name="Inquiries").click()
    expect(page.locator(".inquiry")).to_have_count(2)


def test_stale_approval_offers_refresh(page, demo_url, db):
    page.goto(demo_url + "/desk/c1")
    page.locator('input[name="slot_ids"]').first.check()
    db.execute("UPDATE conversations SET revision=revision+1 WHERE id='c1'")
    page.get_by_role("button", name="Approve offer").click()
    expect(page.get_by_role("alert")).to_contain_text("Refresh")
    page.get_by_role("button", name="Refresh page").click()
    expect(page.get_by_role("alert")).to_be_hidden()
    assert db.execute("SELECT count(*) FROM offers").fetchone() == (0,)


def test_retry_lost_response_and_resolve(page, demo_url, db):
    page.goto(demo_url + "/desk/c1")
    page.get_by_role("button", name="Open buyer view").click()
    ids = []

    def intercept(route):
        ids.append(route.request.post_data_json["event_id"])
        if len(ids) == 1:
            assert route.fetch().status == 202
            route.abort()
        else:
            route.continue_()

    page.route("**/sim/c1/messages", intercept)
    page.get_by_label("Message").fill("250k quarterly")
    submit = page.get_by_role("button", name="Send message")
    submit.click()
    expect(page.get_by_role("alert")).to_be_visible()
    submit.click()
    expect(page.get_by_text("250k quarterly", exact=True)).to_be_visible()
    assert len(ids) == 2 and ids[0] == ids[1]
    page.goto(demo_url + "/desk/c1")
    for field, value, quote in [("installment_max", "250000", "250k"), ("cadence", "quarterly", "quarterly")]:
        row = page.locator(f'[data-key="{field}"]')
        if field == "cadence":
            row.locator("select").select_option(value)
        else:
            row.locator("input").first.fill(value)
        row.get_by_label("Exact quote").fill(quote)
    page.get_by_label("Reason").fill("Buyer confirmed the lower cap")
    page.get_by_role("button", name="Recheck eligibility").click()
    expect(page.get_by_text("No match", exact=True)).to_be_visible()
    assert db.execute("SELECT count(*) FROM audit").fetchone() == (1,)
