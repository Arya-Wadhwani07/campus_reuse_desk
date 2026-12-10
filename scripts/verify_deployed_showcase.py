"""Verify one synthetic showcase against the deployed API using operator-supplied grants."""

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep

import httpx

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/contracts/v1"


def at(value):
    return datetime.fromisoformat(f"2026-12-09T{value}:00-08:00")


class Api:
    def __init__(self, client, grants):
        self.client = client
        self.grants = grants

    def call(self, role, method, path, body=None, status=200):
        headers = {"Authorization": f"Bearer {self.grants[role]}"} if role else {}
        response = self.client.request(method, f"/api/v1{path}", headers=headers, json=body)
        data = response.json()
        assert response.status_code == status, (method, path, response.status_code, data)
        return data

    def wait_for(self, case, state, action=None):
        deadline = monotonic() + 240
        while monotonic() < deadline:
            row = self.call("staff", "GET", case)
            if row["state"] == state and (action is None or action in row["allowed_actions"]):
                return row
            if row["state"] in {"rejected", "escalated", "committed"}:
                break
            sleep(1)
        diagnostics = self.call("reviewer", "GET", case + "/events")["events"]
        summary = [
            (event["kind"], event["data"].get("code") or event["data"].get("reason"))
            for event in diagnostics[-16:]
        ]
        raise AssertionError((case, state, row["state"], summary))

    def fixture(self, version, action="reset_fixture", role="staff", case_id=None, status=200):
        body = {"fixture_version": version, "action": action}
        if case_id is not None:
            body["case_id"] = case_id
        return self.call(role, "POST", "/demo/actions", body, status)

    def review(self, case, revision, decision, role="reviewer", status=200):
        return self.call(
            role,
            "POST",
            case + "/review-decisions",
            {"revision_id": revision, "decision_id": decision, "decision": "approve"},
            status,
        )

    def loans(self, case, role="reviewer"):
        return self.call(role, "GET", case + "/loans")["loans"]


def intake(api, role, route, fixture):
    exchanges = json.loads((FIXTURES / fixture).read_bytes())["exchanges"]
    payload = next(
        item["request"]["body"]
        for item in exchanges
        if item["request"]["method"] == "POST" and item["request"]["path"] == "/api/v1" + route
    )
    return api.call(role, "POST", route, payload, 202)["case_id"]


def allocation(api, *, seeded=False):
    version = "new-loan-v1"
    assert api.call(None, "GET", "/session", status=401)["error"]["code"] == "SESSION_REQUIRED"
    api.fixture(version, role="requester", status=403)
    if not seeded:
        api.fixture(version)
    api.fixture(version, status=409)
    print("Allocation fixture is present and refused a duplicate load.", flush=True)
    case_id = intake(api, "requester", "/loan-requests", "new_loan.json")
    case = "/cases/" + case_id
    api.call("other", "GET", case, status=404)
    draft = api.wait_for(case, "planning", "take_loading_slot")["current_revision_id"]
    proposal = api.call("reviewer", "GET", case + "/revisions/" + draft)
    assert proposal["state"] == "draft"
    assert any(stop["slot_id"] == "annex-0915" for stop in proposal["plans"][0]["stops"])
    print("Initial 09:15 draft reached the contention checkpoint.", flush=True)
    api.fixture(version, "take_loading_slot", case_id=case_id)
    revision = api.wait_for(case, "awaiting_review")["current_revision_id"]
    proposal = api.call("reviewer", "GET", case + "/revisions/" + revision)
    assert revision != draft and datetime.fromisoformat(proposal["plans"][0]["ready_at"]) == at(
        "10:40"
    )
    assert api.call("reviewer", "GET", case + "/evidence/ev-fac-cart")["version"] == "1"
    api.review(case, revision, "allocation-approval", role="requester", status=403)
    assert api.loans(case, "requester") == []
    receipt = api.review(case, revision, "allocation-approval")["receipt"]
    assert receipt == api.review(case, revision, "allocation-approval")["receipt"]
    loans = api.loans(case, "requester")
    assert len(loans) == 1
    assert loans[0]["pickup_slot_ids"] == ["dock-0900", "annex-0940", "media-1010"]
    return case, receipt, "ev-fac-cart", "validation_conflict", loans


def recovery(api, *, seeded=False):
    version = "recovery-v1"
    if not seeded:
        api.fixture(version)
    print("Recovery fixture seeded.", flush=True)
    case_id = intake(api, "staff", "/disruptions", "coordinated_recovery.json")
    case = "/cases/" + case_id
    opening = api.wait_for(case, "awaiting_review")
    first = opening["current_revision_id"]
    expected = ["loan-event-a", "loan-event-b"]
    assert sorted(opening["affected_reservation_ids"]) == expected
    before = api.loans(case)
    assert sorted(row["loan_id"] for row in before) == expected
    api.fixture(version, "take_usb_c_adapter", case_id=case_id)
    blocked = api.review(case, first, "stale", status=409)["error"]
    assert blocked["code"] == "STALE_REVISION"
    assert blocked["details"]["conflict_code"] == "CAPACITY_EXCEEDED"
    assert api.loans(case) == before
    print("Stale approval was blocked with both original loans intact.", flush=True)
    api.wait_for(case, "awaiting_operator")
    request = api.call("operator", "GET", "/operator-requests")["requests"][0]
    assert datetime.fromisoformat(request["window_start"]) == at("09:30")
    assert api.call("wrong_operator", "GET", "/operator-requests")["requests"] == []
    path = f"/operator-requests/{request['request_id']}/decision"
    response = {
        "decision": "confirm",
        "asset_id": request["asset_id"],
        "window_start": request["window_start"],
    }
    api.call("wrong_operator", "POST", path, response, 404)
    api.call("operator", "POST", path, response)
    assert api.loans(case) == before
    print("Engineering confirmed its exact window. The reviewer gate still holds.", flush=True)
    revision = api.wait_for(case, "awaiting_review")["current_revision_id"]
    proposal = api.call("reviewer", "GET", case + "/revisions/" + revision)
    plan = next(plan for plan in proposal["plans"] if plan["event_id"] == "event-b")
    assert revision != first and datetime.fromisoformat(plan["ready_at"]) == at("09:58")
    receipt = api.review(case, revision, "recovery-approval")["receipt"]
    assert receipt == api.review(case, revision, "recovery-approval")["receipt"]
    loans = api.loans(case)
    assert sorted(receipt["loan_ids"]) == expected
    assert all(item["committed_revision_id"] == revision for item in loans)
    event_b = next(loan for loan in loans if loan["event_id"] == "event-b")
    assert any(
        item["resource_id"] == "chairs-unchanged" and item["quantity"] == 8
        for item in event_b["items"]
    )
    return case, receipt, "ev-eng-early", "approval_blocked", loans


def verify(api, workflow, *, seeded=False):
    walkthrough = allocation if workflow == "allocation" else recovery
    case, receipt, rule, conflict, loans = walkthrough(api, seeded=seeded)
    assert api.wait_for(case, "committed")
    events = api.call("reviewer", "GET", case + "/events")["events"]
    assert sum(event["kind"] == "loan_committed" for event in events) == 1
    assert any(event["kind"] == conflict for event in events)
    assert any(
        event["kind"] == "retrieval_completed"
        and event["data"]["missing_rule"]
        and rule in event["data"]["evidence_ids"]
        for event in events
    )
    assert any(
        event["kind"] == "model_turn_completed" and event["data"]["input_tokens"]
        for event in events
    )
    return {
        "workflow": workflow,
        "case": case,
        "receipt": receipt,
        "loans": loans,
        "events": events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", choices=("allocation", "recovery"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--grants", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeded", action="store_true", help="Reuse the isolated allocation seed.")
    args = parser.parse_args()
    if args.seeded and args.workflow != "allocation":
        parser.error("--seeded applies only to allocation")
    grants = json.loads(args.grants.read_bytes())
    identity = os.environ["CAPSTONE_RUN_ID_TOKEN"]
    headers = {"X-Serverless-Authorization": f"Bearer {identity}"}
    with httpx.Client(
        base_url=args.url, headers=headers, timeout=20, follow_redirects=False
    ) as client:
        api = Api(client, grants)
        assert client.get("/health").json() == {"status": "ok"}
        evidence = verify(api, args.workflow, seeded=args.seeded)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"{args.workflow} passed. Receipt: {evidence['receipt']['commit_id']}", flush=True)


if __name__ == "__main__":
    main()
