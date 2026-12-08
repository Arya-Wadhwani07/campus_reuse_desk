"""Verify Checkpoint 6 through the browser and unchanged v1 console fixtures."""

import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Page, Route, expect


def _role(page: Page, role: str) -> None:
    page.get_by_label("Fixture role").select_option(role)
    page.get_by_role("button", name="Switch").click()


def test_case_list_roles_and_local_assets(page: Page, console_url: str) -> None:
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    page.goto(f"{console_url}/console/cases")
    expect(page.get_by_text("Development fixture")).to_be_visible()
    expect(page.get_by_role("heading", name="Cases", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Robotics Club open house")).to_be_visible()
    expect(page.get_by_role("link", name="North Hall closure")).to_be_visible()
    assert page.evaluate("window.htmx.version") == "2.0.11"
    assert any(url.endswith("/console/static/console.css") for url in urls)
    assert all(url.startswith(console_url) for url in urls)
    assert page.request.get(f"{console_url}/console/cases/new").status == 403

    _role(page, "operator")
    expect(page.get_by_role("heading", name="No cases for this role")).to_be_visible()
    _role(page, "staff")
    expect(page.get_by_role("link", name="North Hall closure")).to_be_visible()
    _role(page, "requester")
    expect(page.get_by_role("link", name="New loan request")).to_be_visible()
    assert page.request.get(f"{console_url}/console/cases/case-recovery-01").status == 404
    assert page.request.get(f"{console_url}/console/cases/case-recovery-01/timeline").status == 404


def test_allocation_replays_from_request_through_receipt(page: Page, console_url: str) -> None:
    js_errors: list[str] = []
    page.on("pageerror", lambda error: js_errors.append(error.message))
    page.goto(f"{console_url}/console/cases")
    _role(page, "requester")
    page.get_by_role("link", name="New loan request").click()
    page.get_by_role("link", name="Load allocation example").click()
    title = page.get_by_label("Event title")
    expect(title).to_have_value("Robotics Club open house")
    rows = page.locator("[data-equipment]")
    expect(rows).to_have_count(2)
    page.get_by_role("button", name="Add equipment").click()
    expect(rows).to_have_count(3)
    expect(rows.last.get_by_label("Category")).to_be_focused()
    rows.last.get_by_role("button", name="Remove item").click()
    expect(rows).to_have_count(2)

    title.fill("   ")
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and response.url.endswith("/console/cases/new")
        )
    ) as invalid:
        page.get_by_role("button", name="Submit request").click()
    assert invalid.value.status == 422
    expect(title).to_have_attribute("aria-invalid", "true")
    expect(page.get_by_text("Enter a value for event title.")).to_be_visible()
    expect(page.get_by_label("Venue")).to_have_value("venue-student-center")
    expect(rows.nth(1).get_by_label("Quantity")).to_have_value("1")
    expect(page.get_by_label("Allow compatible substitutions")).to_be_checked()

    title.fill("Robotics Club open house")
    page.get_by_role("button", name="Submit request").click()
    expect(page).to_have_url(f"{console_url}/console/cases/case-loan-01")
    events = page.locator("#timeline-events li")
    expect(events.first).to_contain_text("Request received")
    expect(page.get_by_text("The case has no confirmed changes yet.")).to_be_visible()
    expect(page.get_by_text("Awaiting staff approval")).to_be_visible(timeout=16_000)
    expect(page.get_by_text("Validation conflict", exact=True)).to_be_visible()
    expect(page.get_by_text("The case has no confirmed changes yet.")).to_be_visible()
    expect(page.get_by_text("Loan confirmed", exact=True)).to_be_visible(timeout=9_000)
    expect(page.locator("#case-loans")).to_contain_text("loan-01 · revision loan-r2")
    expect(page.locator("#case-loans")).to_contain_text("annex-0940")
    expect(events).to_have_count(10)
    expect(events.last).to_contain_text("Loan committed")
    expect(page.locator("#timeline-poll[hx-get]")).to_have_count(0)
    assert not js_errors


def test_recovery_reconnect_preserves_timeline_and_focus(page: Page, console_url: str) -> None:
    js_errors: list[str] = []
    page.on("pageerror", lambda error: js_errors.append(error.message))
    fixture = json.loads(Path("fixtures/contracts/v1/new_loan.json").read_text(encoding="utf-8"))
    unavailable = next(
        row["response"] for row in fixture["alternatives"] if row["response"]["status"] == 503
    )
    cursors: list[int] = []

    def replay_update(route: Route) -> None:
        url = route.request.url
        cursors.append(int(parse_qs(urlsplit(url).query)["after"][0]))
        if len(cursors) == 1:
            route.fulfill(status=unavailable["status"], json=unavailable["body"])
        elif len(cursors) == 2:
            response = route.fetch(url=url.split("?", 1)[0] + "?after=0")
            route.fulfill(response=response)
        else:
            route.continue_()

    page.route("**/case-recovery-01/timeline?*", replay_update)
    page.goto(f"{console_url}/console/cases")
    page.get_by_role("link", name="North Hall closure").click()
    details = page.get_by_text("Affected loans (2)")
    details.focus()
    page.keyboard.press("Enter")
    expect(page.locator("details.affected")).to_have_attribute("open", "")
    expect(page.get_by_text("Updates unavailable. Reconnecting…")).to_be_visible()
    expect(page.get_by_text("Awaiting operator confirmation")).to_be_visible(timeout=12_000)
    expect(page.locator("#connection-message")).to_be_hidden()
    expect(details).to_be_focused()
    expect(page.locator("details.affected")).to_have_attribute("open", "")
    expect(page.get_by_text("Approval blocked", exact=True)).to_be_visible()
    expect(page.get_by_text("Operator decided", exact=True)).to_be_visible(timeout=10_000)
    expect(page.get_by_text("Amendments confirmed")).to_be_visible(timeout=10_000)
    loans = page.locator("#case-loans")
    expect(loans.locator("article")).to_have_count(2)
    expect(loans).to_contain_text("loan-event-b · revision recovery-r2")
    expect(loans).to_contain_text("8 ×")
    events = page.locator("#timeline-events li")
    expect(events).to_have_count(10)
    ids = events.evaluate_all("entries => entries.map(entry => entry.id)")
    assert len(set(ids)) == len(ids)
    assert cursors[:2] == [1, 1]
    assert max(cursors) > 1
    expect(page.locator("#timeline-poll[hx-get]")).to_have_count(0)
    assert not js_errors


def test_independent_request_is_acknowledged_and_escaped(page: Page, console_url: str) -> None:
    page.goto(f"{console_url}/console/cases")
    _role(page, "requester")
    page.goto(f"{console_url}/console/cases/new?example=true")
    sample_title = "Physics club <strong>equipment</strong>"
    page.get_by_label("Event title").fill(sample_title)
    page.get_by_role("button", name="Submit request").click()
    assert "/console/cases/local-" in page.url
    expect(page.get_by_role("heading", name=sample_title)).to_be_visible()
    expect(page.get_by_role("heading", name=sample_title).locator("strong")).to_have_count(0)
    expect(page.get_by_text("The live backend is required to plan this request.")).to_be_visible()
    expect(page.locator("#timeline-poll[hx-get]")).to_have_count(0)
    page.get_by_role("link", name="All cases").click()
    expect(page.get_by_role("link", name=sample_title)).to_be_visible()
