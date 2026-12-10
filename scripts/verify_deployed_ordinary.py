"""Run ordinary intake and verify one pending review across deployment changes."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from time import monotonic, sleep

import httpx
from google.cloud.firestore import Client
from google.oauth2.credentials import Credentials
from verify_deployed_showcase import Api

PROJECT = "project-1-511601"
DATABASE = "campus-reuse-eval-ordinary"
LOAN_DECISION = "ordinary-loan-approval"
RECOVERY_DECISION = "ordinary-recovery-approval"


def read(store, path):
    data = store.document(path).get(timeout=15).to_dict()
    assert data is not None, f"Missing Firestore record {path}"
    return data


def fingerprint(data):
    content = json.dumps(data, default=str, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(content.encode()).hexdigest()


def finished_planning(api, case):
    current = api.wait_for(case, "awaiting_review")
    deadline = monotonic() + 12
    while monotonic() < deadline:
        events = api.call("reviewer", "GET", case + "/events")["events"]
        if any(
            e["kind"] == "model_turn_completed"
            and e["data"].get("scope") == "session"
            and e["data"].get("api_calls")
            for e in events
        ):
            return current
        sleep(0.5)
    raise AssertionError(f"No recorded Hermes planning session for {case}.")


def pending_snapshot(api, store, proof):
    case = proof["recovery_case"]
    revision_id = proof["pending_revision"]
    loan_id = proof["loan_id"]
    current = api.call("reviewer", "GET", case)
    assert current["state"] == "awaiting_review" and current["current_revision_id"] == revision_id
    revision = api.call("reviewer", "GET", f"{case}/revisions/{revision_id}")
    assert revision["state"] == "ready_for_review" and revision["citations"]
    assert {plan["reservation_id"] for plan in revision["plans"]} == {loan_id}
    reservation = read(store, f"reservations/{loan_id}")
    assert reservation["revision_id"] == proof["loan_revision"]
    assert any(
        use["resource_id"] == proof["unavailable_asset"] and use["blocked"]
        for use in reservation["uses"]
    )
    decision = read(store, f"review_decisions/{LOAN_DECISION}")
    assert decision["result"]["receipt"]["commit_id"] == proof["loan_receipt"]["commit_id"]
    assert not store.document(f"review_decisions/{RECOVERY_DECISION}").get(timeout=15).exists
    stored_case = read(store, case.removeprefix("/"))
    assert stored_case["state"] == "awaiting_review"
    assert stored_case["current_revision_id"] == revision_id
    assert stored_case.get("active_run_id") is None
    holds = {
        use["resource_id"]: read(store, f"resources/{use['resource_id']}/holds/{loan_id}")
        for use in reservation["uses"]
    }
    events = api.call("reviewer", "GET", case + "/events")["events"]
    return {
        "state": current["state"],
        "revision_id": revision_id,
        "proposal_digest": fingerprint(revision),
        "stored_revision_digest": fingerprint(
            read(store, f"{case.removeprefix('/')}/revisions/{revision_id}")
        ),
        "timeline_digest": fingerprint(events),
        "timeline_events": len(events),
        "reservation_digest": fingerprint(reservation),
        "hold_digest": fingerprint(holds),
        "original_decision_digest": fingerprint(decision),
        "recovery_decision_absent": True,
    }


def start(api, store):
    assert not list(store.collection("reservations").limit(1).stream(timeout=15))
    assert read(store, "policies/active")["version"] == "campus-v1"
    assert not store.document("evaluation/fixture").get(timeout=15).exists
    staff = api.call("staff", "GET", "/session")
    assert staff["allowed_demo_actions"] == []
    disabled = api.fixture("new-loan-v1", status=404)
    assert disabled["error"]["code"] == "NOT_FOUND"
    assert "Fixture controls are unavailable." in disabled["error"]["message"]

    loan_request = {
        "title": "Student mentor workshop tables",
        "venue_id": "venue-hall-b",
        "setup_deadline": "2026-12-09T12:40:00-08:00",
        "loan_start": "2026-12-09T13:00:00-08:00",
        "loan_end": "2026-12-09T15:00:00-08:00",
        "pickup_not_before": "2026-12-09T08:30:00-08:00",
        "items": [{"category": "tables", "quantity": 2, "requirements": ["standard"]}],
        "allow_substitutions": False,
        "allow_partial": False,
        "pickup_preferences": [],
    }
    loan = api.call("requester", "POST", "/loan-requests", loan_request, 202)
    loan_case = "/cases/" + loan["case_id"]
    api.call("other", "GET", loan_case, status=404)
    first = finished_planning(api, loan_case)["current_revision_id"]
    assert api.loans(loan_case, "requester") == []
    assert not list(store.collection("reservations").limit(1).stream(timeout=15))
    receipt = api.review(loan_case, first, LOAN_DECISION)["receipt"]
    assert receipt == api.review(loan_case, first, LOAN_DECISION)["receipt"]
    (loan_id,) = receipt["loan_ids"]
    original = read(store, f"reservations/{loan_id}")
    assert original["revision_id"] == first
    (equipment,) = [use for use in original["uses"] if use["kind"] == "equipment"]
    assert equipment["quantity"] == 2
    assert api.wait_for(loan_case, "committed")
    print(
        "Ordinary two-table loan approved. Its Firestore reservation and receipt match.", flush=True
    )

    disruption = {
        "kind": "asset_unavailable",
        "asset_id": equipment["resource_id"],
        "effective_at": "2026-12-09T08:00:00-08:00",
        "reason": "The equipment group is unavailable for a scheduled inspection.",
    }
    recovery = api.call("staff", "POST", "/disruptions", disruption, 202)
    recovery_case = "/cases/" + recovery["case_id"]
    pending = finished_planning(api, recovery_case)
    assert pending["affected_reservation_ids"] == [loan_id]
    revision_id = pending["current_revision_id"]
    api.review(recovery_case, revision_id, RECOVERY_DECISION, role="requester", status=403)
    proof = {
        "database": DATABASE,
        "loan_request": loan_request,
        "loan_case": loan_case,
        "loan_revision": first,
        "loan_id": loan_id,
        "loan_receipt": receipt,
        "disruption_request": disruption,
        "unavailable_asset": equipment["resource_id"],
        "recovery_case": recovery_case,
        "pending_revision": revision_id,
        "demo_controls_disabled": True,
    }
    proof["before_restart"] = pending_snapshot(api, store, proof)
    print("Ordinary disruption arrived at a durable pending review.", flush=True)
    return proof


def approve(api, store, proof):
    case = proof["recovery_case"]
    revision = proof["pending_revision"]
    loan_id = proof["loan_id"]
    assert proof["before_restart"] == proof["after_stop_start"] == proof["after_redeploy"]
    assert pending_snapshot(api, store, proof) == proof["before_restart"]
    receipt = api.review(case, revision, RECOVERY_DECISION)["receipt"]
    assert receipt == api.review(case, revision, RECOVERY_DECISION)["receipt"]
    assert receipt["loan_ids"] == [loan_id]
    assert api.wait_for(case, "committed")
    reservation = read(store, f"reservations/{loan_id}")
    assert reservation["revision_id"] == revision
    (replacement,) = [use for use in reservation["uses"] if use["kind"] == "equipment"]
    assert replacement["quantity"] == 2 and not replacement["blocked"]
    assert replacement["resource_id"] != proof["unavailable_asset"]
    replacement_hold = read(store, f"resources/{replacement['resource_id']}/holds/{loan_id}")
    assert replacement_hold["uses"] == [replacement]
    removed_hold = store.document(f"resources/{proof['unavailable_asset']}/holds/{loan_id}")
    assert not removed_hold.get(timeout=15).exists
    stored = read(store, f"review_decisions/{RECOVERY_DECISION}")["result"]
    assert stored["receipt"]["commit_id"] == receipt["commit_id"]
    assert stored["revision_id"] == revision
    events = api.call("reviewer", "GET", case + "/events")["events"]
    assert sum(e["kind"] == "loan_committed" for e in events) == 1
    proof["recovery_receipt"] = receipt
    proof["replacement_asset"] = replacement["resource_id"]
    proof["replacement_hold_verified"] = True
    proof["unavailable_hold_released"] = True
    proof["recovery_commit_events"] = 1
    print(
        "The original pending revision committed once. Replaying approval returned its receipt.",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("start", "after_stop_start", "after_redeploy", "approve"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--grants", type=Path, required=True)
    parser.add_argument("--proof", type=Path, required=True)
    args = parser.parse_args()
    assert not os.environ.get("FIRESTORE_EMULATOR_HOST")
    store = Client(
        project=PROJECT,
        database=DATABASE,
        credentials=Credentials(os.environ["CAPSTONE_ORDINARY_FIRESTORE_TOKEN"]),
    )
    headers = {"X-Serverless-Authorization": f"Bearer {os.environ['CAPSTONE_RUN_ID_TOKEN']}"}
    try:
        with httpx.Client(base_url=args.url, headers=headers, timeout=20) as client:
            api = Api(client, json.loads(args.grants.read_bytes()))
            assert client.get("/health").json() == {"status": "ok"}
            if args.stage == "start":
                proof = start(api, store)
            else:
                proof = json.loads(args.proof.read_bytes())
                if args.stage == "approve":
                    approve(api, store, proof)
                else:
                    snapshot = pending_snapshot(api, store, proof)
                    assert snapshot == proof["before_restart"], "Pending state changed unexpectedly"
                    proof[args.stage] = snapshot
                    print(
                        f"{args.stage}: pending proposal, timeline, receipt, and holds matched.",
                        flush=True,
                    )
        args.proof.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    finally:
        store.close()


if __name__ == "__main__":
    main()
