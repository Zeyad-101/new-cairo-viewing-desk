"""Browser checks for the public demo's mobile and keyboard paths."""

import pytest
from playwright.sync_api import expect

from test_desk import demo_url


@pytest.mark.parametrize("width", [320, 390, 1440])
def test_long_inquiry_and_keyboard_focus_fit_the_inbox(page, demo_url, ready, width):
    inquiry = "new-cairo-" + "a" * 90
    ready(inquiry)
    page.set_viewport_size({"width": width, "height": 850})
    page.goto(demo_url + "/desk")
    row = page.locator(f'a[href="/desk/{inquiry}"]')
    row.focus()
    assert row.evaluate("el => el.scrollWidth <= el.clientWidth")
    assert row.evaluate("el => parseFloat(getComputedStyle(el).outlineOffset) < 0")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name=inquiry)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Open buyer view").click()
    expect(page.get_by_role("heading", name="Viewing enquiry")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_filters_announce_visible_results(page, demo_url):
    page.goto(demo_url + "/desk")
    page.get_by_role("button", name="Booked").click()
    expect(page.get_by_role("status")).to_have_text("No matching inquiries.", timeout=1200)
    page.get_by_role("button", name="All").click()
    expect(page.get_by_role("status")).to_have_text("1 inquiry shown")
    page.get_by_label("Find inquiry").fill("absent")
    expect(page.get_by_role("status")).to_have_text("No matching inquiries.")
    page.get_by_label("Find inquiry").fill("c1")
    expect(page.get_by_role("status")).to_have_text("1 inquiry shown")


def test_unavailable_slots_cannot_be_offered(page, demo_url, monkeypatch):
    from desk.web import detail

    monkeypatch.setattr("desk.web.detail", lambda cid: detail(cid) | {"slots": []})
    page.goto(demo_url + "/desk/c1")
    expect(page.get_by_text("No available slots", exact=False)).to_be_visible()
    expect(page.get_by_role("button", name="Approve offer")).to_have_count(0, timeout=1200)


@pytest.mark.parametrize("width", [320, 1440])
def test_missing_slot_guides_keyboard_user_back_to_selection(page, demo_url, width):
    page.set_viewport_size({"width": width, "height": 600})
    page.goto(demo_url + "/desk/c1")
    approve = page.get_by_role("button", name="Approve offer")
    approve.focus()
    page.keyboard.press("Enter")
    slot = page.get_by_role("checkbox").first
    expect(slot).to_be_focused(timeout=1200)
    expect(page.get_by_role("alert")).to_contain_text("Choose at least one time.")
    expect(page.get_by_role("alert")).to_be_in_viewport()
    page.keyboard.press("Space")
    expect(page.get_by_role("alert")).to_be_hidden()
    expect(slot).to_be_checked()


def test_buyer_simulation_has_accurate_navigation_and_replay_guidance(page, demo_url):
    page.goto(demo_url)
    page.get_by_role("button", name="Start buyer simulation").click()
    expect(page.locator("nav [aria-current=page]")).to_have_count(0, timeout=1200)
    expect(page.get_by_label("Message")).to_have_accessible_description(
        "Replay mode matches the suggested messages exactly. Other wording goes to review."
    )
    page.get_by_label("Message").fill("Can I bring my dog?")
    page.get_by_role("button", name="Send message").click()
    expect(page.locator("[data-suggestion]")).to_have_count(0)
    expect(page.get_by_label("Message")).to_have_accessible_description(
        "No scripted replies remain. Start a new inquiry from Demo home to try another conversation.",
        timeout=1200,
    )
