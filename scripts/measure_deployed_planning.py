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


class TimedApi(Api):
    """Capture intake and reviewer round trips during the unchanged verifier."""

    def __init__(self, client, grants):
        super().__init__(client, grants)
        self.intake_ms = None
        self.review_times = []
        self.decision_ids = set()

    def call(self, role, method, path, body=None, status=200):
        started = monotonic()
        data = super().call(role, method, path, body, status)
        elapsed_ms = round((monotonic() - started) * 1000)
        if method == "POST" and path in {"/loan-requests", "/disruptions"}:
            self.intake_ms = elapsed_ms
        if method == "POST" and path.endswith("/review-decisions") and role == "reviewer":
            decision_id = body["decision_id"]
            self.review_times.append(
                {
                    "status": status,
                    "replay": decision_id in self.decision_ids,
                    "wall_ms": elapsed_ms,
                }
            )
            self.decision_ids.add(decision_id)
        return data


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
        "tool_reported_ms": sum(
            event["data"]["duration_ms"] for event in events if event["kind"] == "tool_completed"
        ),
    }


def first_progress_ms(events):
    intake = next(
        row for row in events if row["kind"] in {"request_submitted", "disruption_recorded"}
    )
    progress = next(row for row in events if row["kind"] == "planning_started")
    return round(
        (
            datetime.fromisoformat(progress["occurred_at"])
            - datetime.fromisoformat(intake["occurred_at"])
        ).total_seconds()
        * 1000
    )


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
        api = TimedApi(client, grants)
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
        response_ms={
            "intake_client": api.intake_ms,
            "first_progress_persisted": first_progress_ms(evidence["events"]),
            "review_client": api.review_times,
        },
        independent_ledger_check=True,
    )
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(
        f"{args.workflow} {args.database}: {evidence['timing']['planning_ms'] / 1000:.3f} s",
        flush=True,
    )


if __name__ == "__main__":
    main()
