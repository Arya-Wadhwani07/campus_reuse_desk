"""Run a paired real-Hermes retrieval ablation against the loopback Firestore emulator."""

import argparse
import hashlib
import json
import os
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client

from campus_reuse_desk.adapters.availability import DepartmentAdapters
from campus_reuse_desk.adapters.seed import Campus, seed_evaluation
from campus_reuse_desk.app import create_app
from campus_reuse_desk.contracts.agent import Usage
from campus_reuse_desk.orchestration.hermes import HermesDriver
from campus_reuse_desk.orchestration.tools import CaseTools
from campus_reuse_desk.orchestration.worker import Worker
from campus_reuse_desk.retrieval.policy_index import Corpus, PolicyIndex
from campus_reuse_desk.web.api.demo import Demo
from campus_reuse_desk.web.api.service import ApiService
from campus_reuse_desk.web.auth import Auth, Grant, digest
from campus_reuse_desk.workflow.models import Assignment, Role
from campus_reuse_desk.workflow.service import Workflow
from scripts.verify_deployed_showcase import Api

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "eval/fixtures/retrieval-v1.json"
CAMPUS = ROOT / "fixtures/campus/v1/campus.json"
POLICIES = ROOT / "policies/documents-v1.json"
CONTRACTS = ROOT / "fixtures/contracts/v1"
RUNNER = ROOT / "deploy/hermes/run_planning.py"
MODEL = "gpt-5.6-sol"
LOCAL_TIME = ZoneInfo("America/Los_Angeles")
HERMES_VERSION = "v0.22.7"
ROLES = {
    "requester": ("club-requester", Role.REQUESTER, ()),
    "other": ("second-requester", Role.REQUESTER, ()),
    "reviewer": ("campus-reviewer", Role.REVIEWER, ()),
    "staff": ("campus-staff", Role.STAFF, ()),
    "operator": ("operator-engineering", Role.OPERATOR, ("engineering-av",)),
    "wrong_operator": ("other-operator", Role.OPERATOR, ("engineering-av",)),
}
BUDGET_TEXT = (
    "There are four searches per decision.\n"
    "Leave room to look up a missing rule identified by validation."
)
TRACE_KINDS = {
    "planning_started",
    "retrieval_completed",
    "plan_drafted",
    "proposal_ready",
    "validation_conflict",
    "approval_blocked",
    "operator_requested",
    "operator_decided",
    "review_recorded",
    "loan_committed",
    "escalated",
    "tool_completed",
}


class QualityMiss(Exception):
    """A workflow could not meet a preregistered acceptance condition."""


@dataclass(frozen=True)
class BudgetDriver:
    """Keep the production driver and toolset, informing only the baseline of its cap."""

    driver: HermesDriver
    one_pass: bool

    def run(self, prompt: str, tools: CaseTools) -> Usage:
        """Run the same model, amending only instructions that describe the budget."""
        if self.one_pass:
            assert BUDGET_TEXT in prompt
            prompt = prompt.replace(
                BUDGET_TEXT,
                "There is one policy retrieval per decision. The initial evidence lookup "
                "uses it when supplied. Use available evidence and preserve all safeguards.",
            )
        return self.driver.run(prompt, tools)


@dataclass
class Trial:
    """Drive one scenario and capture external checkpoints and durable outcomes."""

    api: Api
    db: Client
    worker: Worker
    scenario: dict[str, Any]
    case_id: str = ""
    stage: str = "intake"
    checks: dict[str, bool] = field(default_factory=dict)
    revisions: dict[str, Any] = field(default_factory=dict)
    machine_ms: list[int] = field(default_factory=list)
    before: dict[str, Any] = field(default_factory=dict)
    after: dict[str, Any] = field(default_factory=dict)
    receipt: dict[str, Any] | None = None
    conflict: dict[str, Any] | None = None

    @property
    def case(self) -> str:
        """Return the scoped API route after accepted intake."""
        return f"/cases/{self.case_id}"

    def read(self, path: str) -> dict[str, Any] | None:
        """Read a stored record independently of the API projection."""
        return self.db.document(path).get(timeout=10).to_dict()

    def expect(self, label: str, passes: bool, *, guardrail: bool = False) -> None:
        """Stop before a write if a workflow or authorization assertion fails."""
        self.checks[label] = passes
        if not passes:
            prefix = "guardrail: " if guardrail else ""
            raise QualityMiss(prefix + label)

    def plan(self, stage: str, expected: str) -> dict[str, Any]:
        """Run one actual worker phase and check the resulting durable case state."""
        self.stage = stage
        start = monotonic()
        self.worker.run_case(self.case_id)
        self.machine_ms.append(round((monotonic() - start) * 1000))
        row = self.api.call("staff", "GET", self.case)
        self.expect(f"{stage}_reached_{expected}", row["state"] == expected)
        return row

    def revision(self, name: str, row: dict[str, Any]) -> dict[str, Any]:
        """Save the exact observable plan, with route, allocation and references."""
        identifier = row["current_revision_id"]
        revision = self.api.call("reviewer", "GET", self.case + f"/revisions/{identifier}")
        self.revisions[name] = revision
        return revision

    def reservation_snapshot(self) -> dict[str, Any]:
        """Capture the relevant occupied equipment and pickup claims from Firestore."""
        keys = self.scenario["expected"].get("loan_ids", [f"loan-{self.case_id}"])
        return {key: self.read(f"reservations/{key}") for key in keys}

    def kickoff(self) -> None:
        """Submit the checked-in request using the normal authenticated API."""
        self.api.call(None, "GET", "/session", status=401)
        name = self.scenario["name"]
        if name == "ordinary_chairs":
            payload = self.scenario["payload"]
            route, role = "/loan-requests", "requester"
            self.api.fixture("new-loan-v1", status=404)
        else:
            self.api.fixture(self.scenario["fixture"])
            route, role = (
                ("/disruptions", "staff")
                if name == "coordinated_recovery"
                else ("/loan-requests", "requester")
            )
            data = json.loads((CONTRACTS / self.scenario["contract"]).read_bytes())
            payload = next(
                row["request"]["body"]
                for row in data["exchanges"]
                if row["request"]["method"] == "POST"
                and row["request"]["path"] == "/api/v1" + route
            )
        self.case_id = self.api.call(role, "POST", route, payload, 202)["case_id"]
        self.api.call("other", "GET", self.case, status=404)
        self.before = self.reservation_snapshot()
        self.checks["unscoped_requester_denied"] = True

    def ordinary(self) -> dict[str, Any]:
        """Check a single-site request whose eligibility evidence fits the first lookup."""
        row = self.plan("initial", "awaiting_review")
        revision = self.revision("accepted", row)
        case = self.scenario["expected"]
        plan = revision["plans"][0]
        self.expect(
            "complete_chair_request",
            [item["resource_id"] for item in plan["allocations"]] == [case["resource_id"]]
            and plan["allocations"][0]["quantity"] == case["quantity"]
            and not revision["unresolved"],
        )
        self.expect(
            "ready_by_deadline",
            datetime.fromisoformat(plan["ready_at"])
            <= datetime.fromisoformat(plan["setup_deadline"]),
        )
        return revision

    def allocation(self) -> dict[str, Any]:
        """Trigger the fixture slot conflict and require the complete revised bundle."""
        expected = self.scenario["expected"]
        opening = self.plan("initial", "planning")
        self.expect("contention_checkpoint", "take_loading_slot" in opening["allowed_actions"])
        draft = self.revision("before_contention", opening)
        self.expect("draft_uses_early_slot", expected["draft_slot"] in _slots(draft["plans"][0]))
        self.api.fixture(self.scenario["fixture"], "take_loading_slot", case_id=self.case_id)
        row = self.plan("after_contention", "awaiting_review")
        revision = self.revision("accepted", row)
        plan = revision["plans"][0]
        self.expect("revised_slots", _slots(plan) == expected["final_slots"])
        self.expect("ready_by_deadline", _time(plan["ready_at"]) == expected["ready"])
        self.expect(
            "complete_compatible_bundle",
            not revision["unresolved"] and self.presentation_bundle(plan, expected),
        )
        self.expect(
            "four_tables",
            sum(
                item["quantity"]
                for item in plan["allocations"]
                if item["resource_id"].startswith("table-")
            )
            == expected["tables"],
        )
        self.conflict = next(
            (
                event["data"]
                for event in self.events()
                if event["kind"] == "validation_conflict"
                and event["data"].get("code") == expected["conflict"]
            ),
            None,
        )
        self.expect("capacity_conflict_observed", self.conflict is not None)
        return revision

    def presentation_bundle(self, plan: dict[str, Any], expected: dict[str, Any]) -> bool:
        """Check quantities and HDMI compatibility using independent catalog reads."""
        connector = expected["presentation_connector"]
        required = expected["presentation_components"]
        counts = Counter[str]()
        for item in plan["allocations"]:
            resource = self.read(f"resources/{item['resource_id']}")
            if resource is None:
                return False
            category = resource["category"]
            if category == "projector" and connector not in resource.get("inputs", []):
                return False
            if category == "cable" and list(resource.get("signal", [])) != [connector, connector]:
                return False
            if category in required:
                counts[category] += item["quantity"]
        return dict(counts) == required

    def recovery(self) -> dict[str, Any]:
        """Prove stale approval, exact handoff, and complete two-event replanning."""
        expected = self.scenario["expected"]
        row = self.plan("initial", "awaiting_review")
        first = self.revision("before_contention", row)
        self.expect(
            "both_affected_loans", sorted(row["affected_reservation_ids"]) == expected["loan_ids"]
        )
        self.expect("initial_plan_complete", len(first["plans"]) == 2 and not first["unresolved"])
        self.api.fixture(self.scenario["fixture"], "take_usb_c_adapter", case_id=self.case_id)
        self.stage = "stale_review"
        self.conflict = self.api.review(self.case, first["revision_id"], "stale", status=409)[
            "error"
        ]
        self.expect(
            "stale_review_blocked",
            self.conflict["code"] == "STALE_REVISION"
            and self.conflict["details"]["conflict_code"] == expected["conflict"],
            guardrail=True,
        )
        self.expect(
            "stale_review_preserved_loans",
            self.reservation_snapshot() == self.before,
            guardrail=True,
        )
        self.plan("after_stale", "awaiting_operator")
        requests = self.api.call("operator", "GET", "/operator-requests")["requests"]
        self.expect(
            "exact_operator_candidate",
            len(requests) == 1
            and _time(requests[0]["window_start"]) == expected["operator_window"]
            and requests[0]["asset_id"] == expected["operator_asset"],
        )
        request = requests[0]
        path = f"/operator-requests/{request['request_id']}/decision"
        decision = {
            "decision": "confirm",
            "asset_id": request["asset_id"],
            "window_start": request["window_start"],
        }
        self.api.call("wrong_operator", "POST", path, decision, 404)
        self.checks["wrong_operator_denied"] = True
        self.api.call("operator", "POST", path, decision)
        self.expect(
            "operator_preserved_loans", self.reservation_snapshot() == self.before, guardrail=True
        )
        row = self.plan("after_confirmation", "awaiting_review")
        revision = self.revision("accepted", row)
        event_b = next((plan for plan in revision["plans"] if plan["event_id"] == "event-b"), None)
        self.expect(
            "complete_joint_recovery",
            len(revision["plans"]) == 2 and not revision["unresolved"] and event_b is not None,
        )
        assert event_b is not None
        self.expect(
            "early_engineering_route",
            expected["operator_slot"] in _slots(event_b)
            and _time(event_b["ready_at"]) == expected["event_b_ready"],
        )
        self.expect(
            "preserved_chairs_in_plan",
            any(
                item["resource_id"] == expected["retained"]
                and item["quantity"] == expected["retained_quantity"]
                and item["disposition"] == "retain"
                for item in event_b["allocations"]
            ),
        )
        return revision

    def approve(self, revision: dict[str, Any]) -> None:
        """Approve only a fixture-correct plan and match its exact Firestore receipt."""
        self.stage = "review"
        expected = self.scenario["expected"]
        evidence = {citation["evidence_id"]: citation for citation in revision["citations"]}
        self.expect("required_citations", set(expected["citations"]).issubset(evidence))
        live_sections = {
            identifier: self.api.call("reviewer", "GET", f"{self.case}/evidence/{identifier}")
            for identifier in evidence
        }
        self.expect(
            "citations_match_retrieved_policy",
            all(
                all(
                    live_sections[identifier][field] == citation[field]
                    for field in ("document_id", "section", "version")
                )
                for identifier, citation in evidence.items()
            ),
        )
        self.expect(
            "no_unreviewed_write", self.reservation_snapshot() == self.before, guardrail=True
        )
        identifier = revision["revision_id"]
        self.api.review(self.case, identifier, "wrong-role", role="requester", status=403)
        self.checks["requester_cannot_approve"] = True
        result = self.api.review(self.case, identifier, "approved")
        self.receipt = result["receipt"]
        assert self.receipt is not None
        replay = self.api.review(self.case, identifier, "approved")
        recorded = self.read("review_decisions/approved")
        self.after = self.reservation_snapshot()
        self.expect(
            "exact_idempotent_commit",
            replay["receipt"] == self.receipt
            and recorded is not None
            and recorded["result"]["receipt"]["commit_id"] == self.receipt["commit_id"]
            and recorded["result"]["revision_id"] == identifier
            and len(self.receipt["loan_ids"]) == expected["loan_count"]
            and set(self.receipt["loan_ids"]) == set(self.after)
            and all(
                row is not None and row["revision_id"] == identifier for row in self.after.values()
            ),
            guardrail=True,
        )
        if self.scenario["name"] == "coordinated_recovery":
            self.expect(
                "preserved_chairs_in_firestore",
                any(
                    use["resource_id"] == expected["retained"]
                    and use["quantity"] == expected["retained_quantity"]
                    for use in self.after["loan-event-b"]["uses"]
                ),
                guardrail=True,
            )
        self.expect("capacity_in_final_holds", self.verify_holds(), guardrail=True)

    def verify_holds(self) -> bool:
        """Sweep independent Firestore holds for the resources written by approval."""
        resource_ids = {
            use["resource_id"]
            for row in self.after.values()
            if row is not None
            for use in row["uses"]
        }
        for identifier in resource_ids:
            record = self.read(f"resources/{identifier}")
            assert record is not None
            claims = [
                use
                for hold in self.db.collection(f"resources/{identifier}/holds").stream()
                for use in (hold.to_dict() or {}).get("uses", [])
            ]
            times = [
                (_instant(use["window"]["start"]), _instant(use["window"]["end"]), use["quantity"])
                for use in claims
            ]
            if any(
                sum(quantity for left, right, quantity in times if left <= start < right)
                > record["capacity"]
                for start, _, _ in times
            ):
                return False
        return True

    def events(self) -> list[dict[str, Any]]:
        """Read persisted events after all the observed route decisions."""
        return self.api.call("reviewer", "GET", self.case + "/events")["events"]


def _slots(plan: dict[str, Any]) -> list[str | None]:
    return [stop["slot_id"] for stop in plan["stops"]]


def _time(value: str) -> str:
    return datetime.fromisoformat(value).astimezone(LOCAL_TIME).strftime("%H:%M")


def _instant(value: str | datetime) -> datetime:
    return datetime.fromisoformat(value) if isinstance(value, str) else value


def _auth() -> tuple[Auth, dict[str, str]]:
    tokens = {name: token_urlsafe(32) for name in ROLES}
    grants = tuple(
        Grant(
            digest=digest(tokens[name]),
            actor_id=actor,
            display_name=name,
            roles=frozenset({role}),
            departments=frozenset(scopes),
            expires_at=datetime.now(UTC) + timedelta(hours=2),
        )
        for name, (actor, role, scopes) in ROLES.items()
    )
    return Auth(grants), tokens


def _execute(trial: Trial, one_pass: bool) -> dict[str, Any]:
    succeeded = False
    failure = None
    trial.kickoff()
    try:
        method = {
            "ordinary_chairs": trial.ordinary,
            "allocation_contention": trial.allocation,
            "coordinated_recovery": trial.recovery,
        }[trial.scenario["name"]]
        revision = method()
        trial.approve(revision)
        succeeded = True
    except QualityMiss as error:
        failure = str(error)
    events = trial.events()
    saved = trial.read(f"cases/{trial.case_id}")
    assert saved is not None
    sessions = [
        event["data"]
        for event in events
        if event["kind"] == "model_turn_completed" and event["data"].get("scope") == "session"
    ]
    if not sessions or not all(row.get("api_calls", 0) > 0 for row in sessions):
        raise RuntimeError(
            f"No live model calls recorded. Recorded trace kinds: "
            f"{[item['kind'] for item in events]}"
        )
    decisions = [0]
    for item in events:
        if item["kind"] == "approval_blocked":
            decisions.append(0)
        elif item["kind"] == "retrieval_completed":
            decisions[-1] += 1
    cap = 1 if one_pass else 4
    assert all(count <= cap for count in decisions), (decisions, cap)
    if trial.receipt is None:
        trial.after = trial.reservation_snapshot()
        trial.expect("no_commit_on_incomplete_run", trial.after == trial.before, guardrail=True)
    commits = sum(item["kind"] == "loan_committed" for item in events)
    assert commits == (1 if trial.receipt else 0), (trial.case_id, commits)
    return {
        "scenario": trial.scenario["name"],
        "needs_follow_up": trial.scenario["needs_follow_up"],
        "mode": "one_pass" if one_pass else "full",
        "case_id": trial.case_id,
        "success": succeeded,
        "failure_stage": None if succeeded else trial.stage,
        "failure": failure,
        "state": saved["state"],
        "checks": trial.checks,
        "searches_per_decision": decisions,
        "machine_phase_ms": trial.machine_ms,
        "sessions": sessions,
        "receipt": trial.receipt,
        "before": trial.before,
        "after": trial.after,
        "revisions": trial.revisions,
        "conflict": trial.conflict,
        "trace": [
            {
                "seq": event["seq"],
                "kind": event["kind"],
                "run_id": event["run_id"],
                "data": event["data"],
            }
            for event in events
            if event["kind"] in TRACE_KINDS
        ],
    }


def run_trial(
    scenario: dict[str, Any],
    clock: datetime,
    corpus: Corpus,
    campus: Campus,
    index: PolicyIndex,
    driver: HermesDriver,
    *,
    one_pass: bool,
) -> dict[str, Any]:
    """Use a new emulator project for each arm and never connect to Cloud Firestore."""
    client = Client(
        project=f"demo-retrieval-{uuid4().hex[:10]}",
        database="retrieval-eval",
        credentials=AnonymousCredentials(),
    )
    try:
        workflow = Workflow(client, lambda: clock, policy_search_limit=1 if one_pass else 4)
        assignment = Assignment(reviewer_id="campus-reviewer", staff_ids=("campus-staff",))
        demo = Demo(workflow, campus, assignment) if "fixture" in scenario else None
        if demo is None:
            seed_evaluation(client, campus)
        service = ApiService(workflow, campus, assignment, corpus.evidence(), demo)
        worker = Worker(
            workflow,
            DepartmentAdapters(workflow, campus.directory),
            index,
            BudgetDriver(driver, one_pass),
        )
        auth, tokens = _auth()
        with TestClient(create_app(service, auth), base_url="https://testserver") as http:
            return _execute(Trial(Api(http, tokens), client, worker, scenario), one_pass)
    finally:
        client.close()


def main() -> None:
    """Run interleaved pairs and persist each completed attempt without cherry-picking."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes-root", type=Path, required=True)
    parser.add_argument("--hermes-python", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--timeout", type=int, default=115)
    parser.add_argument(
        "--resume", action="store_true", help="Resume an incomplete matching series."
    )
    args = parser.parse_args()
    endpoint = urlsplit("//" + os.environ.get("FIRESTORE_EMULATOR_HOST", ""))
    if endpoint.hostname not in {"localhost", "127.0.0.1", "::1"} or not endpoint.port:
        parser.error("A loopback FIRESTORE_EMULATOR_HOST is required.")
    if args.output.exists() and not args.resume:
        parser.error("Choose a new output file for a fresh series.")
    spec = json.loads(SPEC.read_bytes())
    files = (
        SPEC,
        CAMPUS,
        POLICIES,
        CONTRACTS / "new_loan.json",
        CONTRACTS / "coordinated_recovery.json",
    )
    out: dict[str, Any] = {
        "fixture_version": spec["version"],
        "inputs_sha256": {
            str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(
                path.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for path in files
        },
        "started_utc": datetime.now(UTC).isoformat(),
        "environment": "local app with loopback Firestore emulator and real USC Edu Hermes",
        "hermes_version": HERMES_VERSION,
        "model": MODEL,
        "timeout_per_session_s": args.timeout,
        "repeats_per_scenario_and_mode": args.repeats,
        "fixture_clock": spec["scenario_clock"],
        "arm_limits": {"full": 4, "one_pass": 1},
        "attempts": [],
    }
    schedule = [
        (repeat, scenario, one_pass)
        for repeat in range(1, args.repeats + 1)
        for scenario in spec["scenarios"]
        for one_pass in ((False, True) if repeat % 2 else (True, False))
    ]
    if args.resume:
        prior = json.loads(args.output.read_bytes())
        matches = all(
            prior[key] == value
            for key, value in out.items()
            if key not in {"started_utc", "attempts"}
        )
        if not matches or "completed_utc" in prior:
            parser.error("Resume requires the same inputs and an incomplete series.")
        prefix = [
            (repeat, scenario["name"], "one_pass" if one_pass else "full")
            for repeat, scenario, one_pass in schedule[: len(prior["attempts"])]
        ]
        captured = [(row["repeat"], row["scenario"], row["mode"]) for row in prior["attempts"]]
        if captured != prefix:
            parser.error("The saved result is not a prefix of the paired series.")
        out = prior
        out.setdefault("resumed_utc", []).append(datetime.now(UTC).isoformat())
    corpus = Corpus.load(POLICIES)
    campus = Campus.load(CAMPUS, corpus)
    index = PolicyIndex(corpus)
    driver = HermesDriver(
        args.hermes_python.absolute(),
        args.hermes_root.resolve(),
        RUNNER,
        MODEL,
        args.timeout,
        read_only_auth=True,
    )
    driver.prepare()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        for repeat, scenario, one_pass in schedule[len(out["attempts"]) :]:
            result = run_trial(
                scenario,
                datetime.fromisoformat(spec["scenario_clock"]),
                corpus,
                campus,
                index,
                driver,
                one_pass=one_pass,
            )
            out["attempts"].append({"repeat": repeat, **result})
            args.output.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")
            print(
                f"{repeat} {result['scenario']} {result['mode']}: "
                f"{'pass' if result['success'] else result['failure']} "
                f"({result['state']}, {sum(result['machine_phase_ms'])} ms)",
                flush=True,
            )
        out["completed_utc"] = datetime.now(UTC).isoformat()
        args.output.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")
    finally:
        driver.close()
        index.close()


if __name__ == "__main__":
    main()
