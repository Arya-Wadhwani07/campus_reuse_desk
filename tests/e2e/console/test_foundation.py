"""Verify Checkpoint 6 through the browser and unchanged v1 console fixtures."""

import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Page, Route, expect


def _role(page: Page, role: str) -> None:
    page.get_by_label("Fixture role").select_option(role)
    page.get_by_role("button", name="Switch").click()


def _open_case(page: Page, title: str) -> None:
    page.get_by_role("link", name=title).click()


def _recovery_pending_handoff(page: Page, console_url: str) -> None:
    page.goto(f"{console_url}/console/cases")
    _role(page, "staff")
    page.get_by_role("link", name="Report disruption").click()
    page.get_by_role("link", name="Load recovery example").click()
    page.get_by_role("button", name="Submit disruption").click()
    page.get_by_role("button", name="Book the USB-C adapter elsewhere").click()
    _role(page, "reviewer")
    _open_case(page, "North Hall closure")
    expect(page.locator("#case-loans article")).to_have_count(2)
    with page.expect_response(lambda response: response.url.endswith("/review")) as stale:
        page.get_by_role("button", name="Approve revision").click()
    assert stale.value.status == 409
    expect(page.get_by_role("alert")).to_contain_text("STALE_REVISION")
    expect(page.locator("#case-loans")).not_to_contain_text("Commit receipt")
    expect(page.locator("#case-loans")).not_to_contain_text("revision recovery-r2")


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
    denied = page.request.post(
        f"{console_url}/console/cases/case-loan-01/review",
        form={"revision_id": "loan-r2", "decision_id": "verify-denied", "decision": "approve"},
    )
    assert denied.status == 403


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
    _role(page, "staff")
    _open_case(page, "Robotics Club open house")
    page.get_by_role("button", name="Book the 09:15 loading slot").click()
    _role(page, "reviewer")
    _open_case(page, "Robotics Club open house")
    expect(page.get_by_text("Awaiting staff approval")).to_be_visible()
    expect(page.get_by_text("Validation conflict", exact=True)).to_be_visible()
    expect(page.get_by_text("The case has no confirmed changes yet.")).to_be_visible()
    revisions = page.locator("#revisions")
    expect(revisions).to_contain_text("annex-0915")
    expect(revisions).to_contain_text("annex-0940")
    expect(revisions).to_contain_text("Ready 10:40")
    page.locator("#timeline-events details").first.locator("summary").click()
    expect(page.get_by_text("Facilities cart release", exact=False).first).to_be_visible()
    page.locator("#timeline-events details").nth(1).locator("summary").click()
    page.get_by_role("link", name="ev-fac-cart", exact=True).click()
    expect(page.locator("#evidence-ev-fac-cart")).to_have_attribute("open", "")
    decision_id = page.locator("input[name='decision_id']").input_value()
    page.get_by_role("button", name="Approve revision").click()
    expect(page.get_by_text("Loan confirmed", exact=True)).to_be_visible()
    expect(page.locator("#case-loans")).to_contain_text("loan-01 · revision loan-r2")
    expect(page.locator("#case-loans")).to_contain_text("annex-0940")
    expect(page.locator("#case-loans")).to_contain_text("commit-loan-01")
    replay = page.request.post(
        f"{console_url}/console/cases/case-loan-01/review",
        form={"revision_id": "loan-r2", "decision_id": decision_id, "decision": "approve"},
    )
    assert replay.status == 200
    assert replay.text().count("commit-loan-01") == 1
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
    _open_case(page, "North Hall closure")
    details = page.get_by_text("Affected loans (2)")
    details.focus()
    page.keyboard.press("Enter")
    expect(page.locator("details.affected")).to_have_attribute("open", "")
    expect(page.get_by_text("Updates unavailable. Reconnecting…")).to_be_visible()
    expect(page.get_by_text("Awaiting staff approval")).to_be_visible(timeout=12_000)
    expect(page.locator("#connection-message")).to_be_hidden()
    expect(details).to_be_focused()
    expect(page.locator("details.affected")).to_have_attribute("open", "")
    events = page.locator("#timeline-events li")
    expect(events).to_have_count(2)
    ids = events.evaluate_all("entries => entries.map(entry => entry.id)")
    assert len(set(ids)) == len(ids)
    assert cursors[:2] == [1, 1]
    assert not js_errors


def test_recovery_requires_operator_and_fresh_review(page: Page, console_url: str) -> None:
    js_errors: list[str] = []
    page.on("pageerror", lambda error: js_errors.append(error.message))
    _recovery_pending_handoff(page, console_url)
    expect(page.get_by_text("Approval blocked", exact=True)).to_be_visible()
    expect(page.get_by_text("Awaiting operator confirmation")).to_be_visible()
    expect(page.get_by_role("button", name="Approve revision")).to_have_count(0)
    _role(page, "operator")
    page.get_by_role("link", name="Handoff queue").click()
    expect(page.get_by_text("Engineering Lab")).to_be_visible()
    expect(page.get_by_text("09:30", exact=False)).to_be_visible()
    page.get_by_role("button", name="Confirm handoff").click()
    expect(page.get_by_text("operator-confirm-01")).to_be_visible()
    _role(page, "reviewer")
    _open_case(page, "North Hall closure")
    expect(page.get_by_text("Operator decided", exact=True)).to_be_visible()
    expect(page.locator("#case-loans")).not_to_contain_text("Commit receipt")
    revisions = page.locator("#revisions")
    expect(revisions).to_contain_text("Ready 09:55")
    expect(revisions).to_contain_text("Ready 09:58")
    revisions.get_by_role("link", name="Engineering", exact=False).click()
    expect(page.locator("#evidence-ev-eng-early")).to_have_attribute("open", "")
    expect(page.locator("input[name='revision_id']")).to_have_value("recovery-r2")
    page.get_by_role("button", name="Approve revision").click()
    expect(page.get_by_text("Amendments confirmed")).to_be_visible()
    loans = page.locator("#case-loans")
    expect(loans.locator("article")).to_have_count(2)
    expect(loans).to_contain_text("loan-event-b · revision recovery-r2")
    expect(loans).to_contain_text("8 ×")
    expect(loans).to_contain_text("commit-recovery-01")
    expect(page.get_by_role("heading", name="Inventory after commit")).to_be_visible()
    events = page.locator("#timeline-events li")
    expect(events).to_have_count(10)
    expect(page.locator("#timeline-poll[hx-get]")).to_have_count(0)
    assert not js_errors


def test_declined_handoff_escalates_late_fallback(page: Page, console_url: str) -> None:
    _recovery_pending_handoff(page, console_url)
    _role(page, "operator")
    page.get_by_role("link", name="Handoff queue").click()
    page.get_by_role("button", name="Decline handoff").click()
    expect(page.get_by_text("Declined", exact=True)).to_be_visible()
    _role(page, "reviewer")
    _open_case(page, "North Hall closure")
    expect(page.get_by_text("Escalated to staff")).to_be_visible()
    expect(page.get_by_text("09:50 fallback", exact=False)).to_contain_text("10:18")
    expect(page.locator("#case-loans")).not_to_contain_text("Commit receipt")


def test_expired_handoff_is_read_only_and_rejects_confirmation(
    page: Page, console_url: str
) -> None:
    _recovery_pending_handoff(page, console_url)
    _role(page, "staff")
    _open_case(page, "North Hall closure")
    page.get_by_role("button", name="Simulate expired handoff").click()
    expect(page.get_by_text("Escalated to staff")).to_be_visible()
    _role(page, "operator")
    page.get_by_role("link", name="Handoff queue").click()
    expect(page.get_by_text("Expired", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Confirm handoff")).to_have_count(0)
    denied = page.request.post(
        f"{console_url}/console/operator/operator-req-01/decision",
        form={
            "asset_id": "display-usb-c-01",
            "window_start": "2026-12-09T09:30:00-08:00",
            "decision": "confirm",
        },
    )
    assert denied.status == 409
    assert "OPERATOR_REQUEST_EXPIRED" in denied.text()


def test_reject_review_leaves_allocation_uncommitted(page: Page, console_url: str) -> None:
    page.goto(f"{console_url}/console/cases")
    _role(page, "staff")
    _open_case(page, "Robotics Club open house")
    page.get_by_role("button", name="Book the 09:15 loading slot").click()
    _role(page, "reviewer")
    _open_case(page, "Robotics Club open house")
    page.get_by_label("Decision note").fill("The new pickup time is outside our staffed hours.")
    page.get_by_role("button", name="Reject revision").click()
    expect(page.get_by_text("Request declined", exact=True)).to_be_visible()
    expect(page.locator("#case-loans")).not_to_contain_text("Commit receipt")


def test_independent_request_is_acknowledged_and_escaped(page: Page, console_url: str) -> None:
    page.goto(f"{console_url}/console/cases")
    _role(page, "requester")
    page.goto(f"{console_url}/console/cases/new?example=true")
    sample_title = "Viterbi Club Showcase <strong>equipment</strong>"
    page.get_by_label("Event title").fill(sample_title)
    page.get_by_role("button", name="Submit request").click()
    assert "/console/cases/local-" in page.url
    expect(page.get_by_role("heading", name=sample_title)).to_be_visible()
    expect(page.get_by_role("heading", name=sample_title).locator("strong")).to_have_count(0)
    expect(page.get_by_text("The live backend is required to plan this request.")).to_be_visible()
    expect(page.locator("#timeline-poll[hx-get]")).to_have_count(0)
    page.get_by_role("link", name="All cases").click()
    expect(page.get_by_role("link", name=sample_title)).to_be_visible()
