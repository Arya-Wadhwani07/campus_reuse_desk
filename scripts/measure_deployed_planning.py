"""Warm one deployed fixture and record a full verified showcase timing sample."""

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep

import httpx
from google.cloud.firestore import Client
from google.oauth2.credentials import Credentials
from verify_deployed_ordinary import read
from verify_deployed_showcase import Api, verify


def timings(events):
    started = {
        event["run_id"]: event["data"]["queue_ms"]
        for event in events
        if event["kind"] == "planning_started"
    }
    completed = {
        event["run_id"]: event["data"]
        for event in events
        if event["kind"] == "model_turn_completed" and event["data"]["scope"] == "session"
    }
    assert started and started.keys() == completed.keys(), "Incomplete planning trace"
    turns = [
        event
        for event in events
        if event["kind"] == "model_turn_completed" and event["data"]["scope"] == "model_turn"
    ]
    queue_ms = sum(started.values())
    session_ms = sum(data["duration_ms"] for data in completed.values())
    return {
        "planning_ms": queue_ms + session_ms,
        "queue_ms": queue_ms,
        "session_ms": session_ms,
        "provider_ms": sum(event["data"]["duration_ms"] for event in turns),
        "model_calls": sum(data["api_calls"] for data in completed.values()),
        "input_tokens": sum(data["input_tokens"] for data in completed.values()),
        "output_tokens": sum(data["output_tokens"] for data in completed.values()),
        "sessions": len(completed),
    }


def verify_ledger(database, evidence):
    db = Client(
        project="project-1-511601",
        database=database,
        credentials=Credentials(os.environ["CAPSTONE_WARM_FIRESTORE_TOKEN"]),
    )
    try:
        case = read(db, evidence["case"].removeprefix("/"))
        decision_id = f"{evidence['workflow']}-approval"
        saved_receipt = read(db, f"review_decisions/{decision_id}")["result"]["receipt"]
        assert case["state"] == "committed"
        assert saved_receipt["commit_id"] == evidence["receipt"]["commit_id"]
        assert sorted(saved_receipt["loan_ids"]) == sorted(evidence["receipt"]["loan_ids"])
        for loan in evidence["loans"]:
            persisted = read(db, f"reservations/{loan['loan_id']}")
            assert persisted["revision_id"] == loan["committed_revision_id"]
            assert persisted["revision_id"] == case["current_revision_id"]
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", choices=("allocation", "recovery"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--grants", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    assert args.database.startswith("campus-reuse-eval-p95")
    fixture = "new-loan-v1" if args.workflow == "allocation" else "recovery-v1"
    grants = json.loads(args.grants.read_bytes())
    headers = {"X-Serverless-Authorization": f"Bearer {os.environ['CAPSTONE_RUN_ID_TOKEN']}"}
    warm_seconds = 45
    with httpx.Client(base_url=args.url, headers=headers, timeout=20) as client:
        assert client.get("/health").json() == {"status": "ok"}
        first_health = monotonic()
        api = Api(client, grants)
        api.call("staff", "GET", "/session")
        api.fixture(fixture)
        sleep(max(0, warm_seconds - (monotonic() - first_health)))
        assert client.get("/health").json() == {"status": "ok"}
        started_at = datetime.now(UTC).isoformat()
        evidence = verify(api, args.workflow, seeded=True)
    verify_ledger(args.database, evidence)
    evidence.update(
        database=args.database,
        warm_wait_seconds=warm_seconds,
        started_at_utc=started_at,
        timing=timings(evidence["events"]),
        independent_ledger_check=True,
    )
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(
        f"{args.workflow} {args.database}: {evidence['timing']['planning_ms'] / 1000:.3f} s",
        flush=True,
    )


if __name__ == "__main__":
    main()
