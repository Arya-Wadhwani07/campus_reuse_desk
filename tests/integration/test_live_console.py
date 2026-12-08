"""Exercise authenticated browser actions with independent emulator records."""

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from socket import AF_INET, SOCK_STREAM, socket
from threading import Thread
from time import monotonic, sleep
from typing import Any

import pytest
import uvicorn
from playwright.sync_api import Browser, Page, expect, sync_playwright
from test_checkpoint4_api import PRINCIPALS, Clock, ScenarioDriver, at, exchange

from campus_reuse_desk.adapters.availability import DepartmentAdapters
from campus_reuse_desk.adapters.seed import Campus, seed_evaluation
from campus_reuse_desk.app import create_app
from campus_reuse_desk.console.forms import fields_from_sample
from campus_reuse_desk.contracts.api import LoanRequest
from campus_reuse_desk.orchestration.hermes import HermesDriver
from campus_reuse_desk.orchestration.worker import Worker
from campus_reuse_desk.retrieval.policy_index import Corpus, PolicyIndex
from campus_reuse_desk.web.api.demo import Demo
from campus_reuse_desk.web.api.service import ApiService
from campus_reuse_desk.web.auth import Auth, Grant, digest
from campus_reuse_desk.workflow.models import Assignment
from campus_reuse_desk.workflow.service import Workflow

WAIT = 150_000


@pytest.fixture
def chromium() -> Iterator[Browser]:
    """Close the Chromium event loop before backend-only tests."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser
        finally:
            browser.close()


@contextmanager
def launch(db: Any, *, demo: bool) -> Iterator[tuple[str, dict[str, str], bool]]:
    """Start one isolated emulator-backed console and planning worker."""
    corpus = Corpus.load(Path("policies/documents-v1.json"))
    campus = Campus.load(Path("fixtures/campus/v1/campus.json"), corpus)
    index = PolicyIndex(corpus)
    workflow = Workflow(db, Clock(at("07:20")))
    assignment = Assignment(reviewer_id="campus-reviewer", staff_ids=("campus-staff",))
    evaluation = Demo(workflow, campus, assignment) if demo else None
    if not demo and not db.document("policies/active").get().exists:
        seed_evaluation(db, campus)
    tokens = {name: token_urlsafe(32) for name in PRINCIPALS}
    auth = Auth(
        tuple(
            Grant(
                digest=digest(tokens[name]),
                actor_id=actor,
                display_name=name,
                roles=frozenset({role}),
                departments=scopes,
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
            for name, (actor, role, scopes) in PRINCIPALS.items()
        )
    )
    service = ApiService(workflow, campus, assignment, corpus.evidence(), evaluation)
    real = os.environ.get("CAPSTONE_TEST_HERMES_ROOT")
    driver: HermesDriver | ScenarioDriver = ScenarioDriver(campus, "confirm")
    if real:
        root = Path(real)
        driver = HermesDriver(
            root / ".venv/Scripts/python.exe",
            root,
            Path("deploy/hermes/run_planning.py").resolve(),
            "gpt-5.6-sol",
            115,
            read_only_auth=True,
        )
    worker = Worker(workflow, DepartmentAdapters(workflow, campus.directory), index, driver)

    def release() -> None:
        if isinstance(driver, HermesDriver):
            driver.close()
        index.close()

    app = create_app(
        service,
        auth,
        worker,
        poll_seconds=0.25,
        prepare=driver.prepare if isinstance(driver, HermesDriver) else None,
        release=release,
    )
    with socket(AF_INET, SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 20
            while not server.started and thread.is_alive() and monotonic() < deadline:
                sleep(0.04)
            assert server.started
            yield f"http://127.0.0.1:{listener.getsockname()[1]}", tokens, bool(real)
        finally:
            server.should_exit = True
            thread.join(timeout=125)
            assert not thread.is_alive()


def login(browser: Browser, base: str, tokens: dict[str, str], role: str) -> Page:
    """Open a separate authenticated browser session through the normal login."""
    page = browser.new_page()
    page.goto(f"{base}/console/cases")
    expect(page).to_have_url(f"{base}/console/sign-in")
    page.get_by_label("Application access grant").fill(tokens[role])
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible()
    return page


def submit_loan(page: Page, payload: dict[str, Any]) -> tuple[str, float]:
    """Enter the complete loan form and measure its visible acknowledgement."""
    values = fields_from_sample(LoanRequest.model_validate(payload))
    page.get_by_role("link", name="New loan", exact=True).click()
    page.get_by_label("Event title").fill(values["title"])
    page.get_by_label("Venue").select_option(values["venue_id"])
    for key in ("loan_start", "loan_end", "setup_deadline", "pickup_not_before"):
        page.locator(f"input[name='{key}']").fill(values[key])
    for index, item in enumerate(values["items"]):
        if index:
            page.get_by_role("button", name="Add equipment").click()
        row = page.locator("[data-equipment]").nth(index)
        row.get_by_label("Category").select_option(item["category"])
        row.get_by_label("Quantity").fill(str(item["quantity"]))
        row.get_by_label("Compatibility requirements").fill(item["requirements"])
    if values["pickup_preferences"]:
        page.get_by_label("Prefer morning pickup").check()
    if values["allow_substitutions"]:
        page.get_by_label("Allow compatible substitutions").check()
    if values["allow_partial"]:
        page.get_by_label("Allow partial fulfillment").check()
    start = monotonic()
    page.get_by_role("button", name="Submit request").click()
    expect(page.locator("#timeline-events li").first).to_contain_text("Request received")
    return page.url.split("/")[-1], round((monotonic() - start) * 1000, 1)


def read(db: Any, path: str) -> dict[str, Any]:
    """Check an independent Firestore snapshot."""
    record = db.document(path).get(timeout=10).to_dict()
    assert record is not None, path
    return dict(record)


def receipt(page: Page, db: Any, case_id: str, review: str, revision: str) -> dict[str, Any]:
    """Match confirmed browser results to the exact durable decision and reservations."""
    decision = read(db, f"review_decisions/{review}")
    result = dict(decision["result"]["receipt"])
    assert decision["result"]["revision_id"] == revision
    expect(page.locator("#case-loans")).to_contain_text(result["commit_id"])
    for loan in result["loan_ids"]:
        assert read(db, f"reservations/{loan}")["revision_id"] == revision
    assert read(db, f"cases/{case_id}")["state"] == "committed"
    return result


def record(page: Page, base: str, case_id: str, *, real: bool, scenario: str, **facts: Any) -> None:
    """Check real Hermes calls and optionally save redacted local results."""
    events = page.request.get(f"{base}/api/v1/cases/{case_id}/events").json()["events"]
    sessions = [
        event["data"]
        for event in events
        if event["kind"] == "model_turn_completed" and event["data"].get("scope") == "session"
    ]
    if real:
        assert any(session.get("api_calls", 0) > 0 for session in sessions), events[-10:]
    output = os.environ.get("CAPSTONE_TEST_CONSOLE_RESULTS")
    if output:
        directory = Path(output)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{scenario}.json").write_text(
            json.dumps(
                {
                    "scenario": scenario,
                    "case_id": case_id,
                    "environment": "local Firestore emulator and authenticated Chromium",
                    "model": "gpt-5.6-sol" if real else "scripted",
                    "sessions": sessions,
                    "browser_facts": facts,
                },
                indent=2,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )


def test_live_console_allocation(db: Any, chromium: Browser) -> None:
    """Exercise real intake and role-scoped contention, review, and duplicate approval."""
    with launch(db, demo=True) as (base, tokens, real):
        staff = login(chromium, base, tokens, "staff")
        staff.get_by_role("button", name="Load allocation").click()
        requester = login(chromium, base, tokens, "requester")
        case_id, acknowledgement_ms = submit_loan(
            requester, exchange("new_loan.json", "/loan-requests")
        )
        case = f"{base}/console/cases/{case_id}"
        reviewer = login(chromium, base, tokens, "reviewer")
        staff.goto(case)
        booking = staff.get_by_role("button", name="Book the 09:15 loading slot")
        expect(booking).to_be_visible(timeout=WAIT)
        expect(staff.locator("#revisions")).to_contain_text("annex-0915")
        booking.click()
        reviewer.goto(case)
        approve = reviewer.get_by_role("button", name="Approve revision")
        expect(approve).to_be_visible(timeout=WAIT)
        expect(reviewer.locator("#revisions")).to_contain_text("annex-0940")
        expect(reviewer.locator("#revisions")).to_contain_text("Ready 10:40")
        assert not db.document(f"reservations/loan-{case_id}").get().exists
        decision = reviewer.locator("[name=decision_id]").input_value()
        revision = reviewer.locator("[name=revision_id]").input_value()
        csrf = reviewer.locator("#case-controls [name=_csrf]").input_value()
        data = {"decision": "approve", "decision_id": decision, "revision_id": revision}
        assert reviewer.request.post(f"{case}/review", form=data).status == 403
        assert requester.request.get(f"{base}/api/v1/cases/{case_id}").status == 200
        other = login(chromium, base, tokens, "other")
        assert other.request.get(case).status == 404
        approve.click()
        result = receipt(reviewer, db, case_id, decision, revision)
        repeated = reviewer.request.post(f"{case}/review", form={**data, "_csrf": csrf})
        assert repeated.status == 200 and repeated.text().count(result["commit_id"]) == 1
        record(
            reviewer,
            base,
            case_id,
            real=real,
            scenario="allocation",
            acknowledgement_ms=acknowledgement_ms,
            receipt=result,
        )


def test_live_console_recovery(db: Any, chromium: Browser) -> None:
    """Keep both loans intact until an exact operator response and fresh approval."""
    with launch(db, demo=True) as (base, tokens, real):
        staff = login(chromium, base, tokens, "staff")
        staff.get_by_role("button", name="Load recovery").click()
        staff.get_by_role("link", name="Report disruption").click()
        staff.get_by_label("Site or asset ID").fill("north-hall")
        staff.get_by_label("Effective time (Pacific)").fill("2026-12-09T07:15")
        staff.get_by_label("Reason").fill("North Hall is closed for maintenance.")
        staff.get_by_role("button", name="Submit disruption").click()
        expect(staff.locator("#timeline-events")).to_contain_text("Disruption recorded")
        case = staff.url
        case_id = case.split("/")[-1]
        booking = staff.get_by_role("button", name="Book the USB-C adapter elsewhere")
        expect(booking).to_be_visible(timeout=WAIT)
        booking.click()
        reviewer = login(chromium, base, tokens, "reviewer")
        reviewer.goto(case)
        approve = reviewer.get_by_role("button", name="Approve revision")
        before = {key: read(db, f"reservations/{key}") for key in ("loan-event-a", "loan-event-b")}
        old_revision = reviewer.locator("[name=revision_id]").input_value()
        with reviewer.expect_response(lambda response: response.url.endswith("/review")) as stale:
            approve.click()
        assert stale.value.status == 409
        expect(reviewer.get_by_role("alert")).to_contain_text("STALE_REVISION")
        expect(reviewer.get_by_text("Awaiting operator confirmation")).to_be_visible(timeout=WAIT)
        assert all(read(db, f"reservations/{key}") == row for key, row in before.items())
        operator = login(chromium, base, tokens, "operator")
        expect(operator.get_by_role("button", name="Confirm handoff")).to_be_visible()
        expect(operator.get_by_text("09:30", exact=False)).to_be_visible()
        operator.get_by_role("button", name="Confirm handoff").click()
        expect(operator.get_by_text("Confirmed", exact=True)).to_be_visible()
        expect(approve).to_be_visible(timeout=WAIT)
        assert all(read(db, f"reservations/{key}") == row for key, row in before.items())
        expect(reviewer.locator("#revisions")).to_contain_text("Ready 09:58")
        revision = reviewer.locator("[name=revision_id]").input_value()
        assert revision != old_revision
        decision = reviewer.locator("[name=decision_id]").input_value()
        approve.click()
        result = receipt(reviewer, db, case_id, decision, revision)
        assert len(result["loan_ids"]) == 2
        assert any(
            use["resource_id"] == "chairs-unchanged" and use["quantity"] == 8
            for use in read(db, "reservations/loan-event-b")["uses"]
        )
        record(
            reviewer,
            base,
            case_id,
            real=real,
            scenario="recovery",
            stale_status=stale.value.status,
            event_b_ready="09:58",
            receipt=result,
        )


def test_live_console_viterbi(db: Any, chromium: Browser) -> None:
    """Exercise an independent named request with fixture actions disabled."""
    with launch(db, demo=False) as (base, tokens, real):
        staff = login(chromium, base, tokens, "staff")
        expect(staff.get_by_role("button", name="Load allocation")).to_have_count(0)
        csrf = staff.locator("[name=_csrf]").input_value()
        assert (
            staff.request.post(
                f"{base}/console/fixtures/actions",
                form={"action": "reset_fixture", "fixture_version": "new-loan-v1", "_csrf": csrf},
            ).status
            == 404
        )
        requester = login(chromium, base, tokens, "requester")
        supplied = os.environ.get("CAPSTONE_TEST_VITERBI_REQUEST")
        if supplied:
            payload = json.loads(Path(supplied).read_text(encoding="utf-8"))
        else:
            payload = exchange("new_loan.json", "/loan-requests")
            payload.update(
                title="Viterbi Club Showcase", setup_deadline="2026-12-09T11:30:00-08:00"
            )
        case_id, acknowledgement_ms = submit_loan(requester, payload)
        reviewer = login(chromium, base, tokens, "reviewer")
        reviewer.goto(f"{base}/console/cases/{case_id}")
        approve = reviewer.get_by_role("button", name="Approve revision")
        expect(approve).to_be_visible(timeout=WAIT)
        assert read(db, f"cases/{case_id}")["title"] == payload["title"]
        assert not db.document(f"reservations/loan-{case_id}").get().exists
        decision = reviewer.locator("[name=decision_id]").input_value()
        revision = reviewer.locator("[name=revision_id]").input_value()
        approve.click()
        result = receipt(reviewer, db, case_id, decision, revision)
        record(
            reviewer,
            base,
            case_id,
            real=real,
            scenario="viterbi",
            acknowledgement_ms=acknowledgement_ms,
            payload=payload,
            receipt=result,
        )
        requester.get_by_role("button", name="Sign out").click()
        expect(requester.get_by_role("heading", name="Sign in")).to_be_visible()
        assert requester.request.get(f"{base}/api/v1/session").status == 401
