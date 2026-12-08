"""Drive the local console with recorded responses and explicit staff actions."""

import json
from _thread import RLock
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any, Final
from urllib.parse import urlsplit
from uuid import uuid4

from campus_reuse_desk.console.gateway import CaseWorkspace
from campus_reuse_desk.contracts.api import (
    CaseView,
    DemoCommand,
    DemoResult,
    DisruptionRequest,
    ErrorEnvelope,
    FixtureVersion,
    Intake,
    InventoryView,
    LoanList,
    LoanRequest,
    LoanView,
    OperatorList,
    OperatorView,
    RevisionView,
    SessionView,
    Timeline,
)
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.workflow.models import (
    OperatorDecision,
    ReviewDecision,
    ReviewResult,
    Role,
    TimelineEvent,
    WorkflowError,
)

ALLOCATION: Final = "new-loan-v1"
RECOVERY: Final = "recovery-v1"


@dataclass(frozen=True)
class Milestone:
    """A recorded case projection and the greatest visible event sequence."""

    case: CaseView
    through: int


@dataclass(frozen=True)
class Scenario:
    """The snapshots, candidate revisions, and outcomes in one API recording."""

    version: FixtureVersion
    milestones: tuple[Milestone, ...]
    events: tuple[TimelineEvent, ...]
    revisions: dict[str, RevisionView]
    evidence: dict[str, Evidence]
    before: tuple[LoanView, ...]
    after: tuple[LoanView, ...]
    approval: ReviewResult
    contention: DemoResult
    inventory: InventoryView | None
    stale_error: ErrorEnvelope | None = None
    operator: OperatorView | None = None
    confirmed: OperatorView | None = None
    declined: OperatorView | None = None
    escalated: CaseView | None = None

    @property
    def case_id(self) -> str:
        """Return the case identifier published by fixture intake."""
        return self.milestones[0].case.case_id


@dataclass
class FixtureRun:
    """Track a browser's manual scenario progress and idempotent decisions."""

    stage: int = 0
    started: float = field(default_factory=monotonic)
    contended: bool = False
    decision: ReviewResult | None = None
    operator: OperatorView | None = None
    terminal: Milestone | None = None
    final_events: tuple[TimelineEvent, ...] = ()
    decisions: dict[str, ReviewDecision] = field(default_factory=dict)


@dataclass
class FixtureSession:
    """Keep practice submissions and scenario changes in one browser session."""

    role: Role = Role.REVIEWER
    runs: dict[str, FixtureRun] = field(default_factory=dict)
    drafts: dict[str, CaseWorkspace] = field(default_factory=dict)
    lock: RLock = field(default_factory=RLock)


@dataclass(frozen=True)
class FixtureData:
    """Load the two scenarios and scoped role projections."""

    allocation: Scenario
    recovery: Scenario
    sample: LoanRequest
    disruption: DisruptionRequest
    roles: dict[Role, SessionView]
    late_start: str
    late_ready: str
    late_deadline: str

    @classmethod
    def load(cls, directory: Path) -> "FixtureData":
        """Validate fixture responses against the unchanged v1 contracts."""
        allocation = _load(directory / "new_loan.json")
        recovery = _load(directory / "coordinated_recovery.json")
        late = _load(directory.parent.parent / "campus/v1/expectations.json")["recovery"]
        sample = _labeled(allocation, "Submit a new loan request")["request"]["body"]
        disturbance = _labeled(recovery, "Record North Hall closure")["request"]["body"]
        roles = {
            session.roles[0]: session
            for session in map(SessionView.model_validate, _reads(allocation, "/api/v1/session"))
        }
        return cls(
            _scenario(allocation, ALLOCATION),
            _scenario(recovery, RECOVERY),
            LoanRequest.model_validate(sample),
            DisruptionRequest.model_validate(disturbance),
            roles,
            late["engineering_late_start"],
            late["engineering_late_ready"],
            late["event_b_deadline"],
        )


def _load(path: Path) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return document


def _labeled(dataset: dict[str, Any], label: str) -> dict[str, Any]:
    return next(
        row for row in dataset["exchanges"] + dataset["alternatives"] if row["label"] == label
    )


def _body(dataset: dict[str, Any], label: str) -> dict[str, Any]:
    body: dict[str, Any] = _labeled(dataset, label)["response"]["body"]
    return body


def _reads(dataset: dict[str, Any], path: str, *, prefix: bool = False) -> list[dict[str, Any]]:
    bodies = []
    for row in dataset["exchanges"]:
        request = row["request"]
        endpoint = urlsplit(request["path"]).path
        if request["method"] == "GET" and (
            endpoint.startswith(path) if prefix else endpoint == path
        ):
            bodies.append(row["response"]["body"])
    return bodies


def _scenario(dataset: dict[str, Any], version: FixtureVersion) -> Scenario:
    case_id = next(
        row["response"]["body"]["case_id"]
        for row in dataset["exchanges"]
        if row["response"]["status"] == 202
    )
    path = f"/api/v1/cases/{case_id}"
    cases = tuple(map(CaseView.model_validate, _reads(dataset, path)))
    batches = tuple(map(Timeline.model_validate, _reads(dataset, f"{path}/events")))
    loans = tuple(map(LoanList.model_validate, _reads(dataset, f"{path}/loans")))
    revisions: dict[str, RevisionView] = {}
    for revision in map(
        RevisionView.model_validate, _reads(dataset, f"{path}/revisions/", prefix=True)
    ):
        revisions.setdefault(revision.revision_id, revision)
    evidence = {
        item.evidence_id: item
        for item in map(Evidence.model_validate, _reads(dataset, f"{path}/evidence/", prefix=True))
    }
    if version == ALLOCATION:
        milestone_cases = cases
        approval = "Approve the exact new revision"
        contention = "Fill the early loading slot"
    else:
        original, _, operator, review, committed = cases
        intake = original.model_copy(
            update={"state": "planning", "current_revision_id": None, "next_action": None}
        )
        milestone_cases = (intake, original, operator, review, committed)
        approval = "Approve revision two"
        contention = "Book the only USB-C adapter elsewhere"
    cursors = (1, *(batch.next_after for batch in batches))
    return Scenario(
        version=version,
        milestones=tuple(
            Milestone(case, cursor) for case, cursor in zip(milestone_cases, cursors, strict=True)
        ),
        events=tuple(event for batch in batches for event in batch.events),
        revisions=revisions,
        evidence=evidence,
        before=loans[0].loans,
        after=loans[-1].loans,
        approval=ReviewResult.model_validate(_body(dataset, approval)),
        contention=DemoResult.model_validate(_body(dataset, contention)),
        inventory=(
            InventoryView.model_validate(_reads(dataset, f"{path}/inventory")[0])
            if version == RECOVERY
            else None
        ),
        stale_error=(
            ErrorEnvelope.model_validate(_body(dataset, "Attempt approval of the stale proposal"))
            if version == RECOVERY
            else None
        ),
        operator=(
            OperatorList.model_validate(_reads(dataset, "/api/v1/operator-requests")[0]).requests[0]
            if version == RECOVERY
            else None
        ),
        confirmed=_operator_result(dataset, version, "Confirm the Engineering handoff"),
        declined=_operator_result(dataset, version, "Operator declines the request"),
        escalated=(
            CaseView.model_validate(_body(dataset, "No viable handoff and the case escalates"))
            if version == RECOVERY
            else None
        ),
    )


def _operator_result(
    dataset: dict[str, Any], version: FixtureVersion, label: str
) -> OperatorView | None:
    return OperatorView.model_validate(_body(dataset, label)) if version == RECOVERY else None


class FixtureGateway:
    """Apply exact-role actions to one browser's in-memory scenario state."""

    def __init__(self, data: FixtureData, browser: FixtureSession, interval: float) -> None:
        self.data = data
        self.browser = browser
        self.interval = interval
        self.session = data.roles[browser.role]
        self.role = self.session.roles[0]

    def list_cases(self) -> tuple[CaseView, ...]:
        """Return only the cases in the selected role's view."""
        with self.browser.lock:
            drafts = (
                case.case
                for case in reversed(tuple(self.browser.drafts.values()))
                if self.role in {Role.STAFF, Role.REVIEWER}
                or self.role == Role.REQUESTER
                and case.case.kind == "allocation"
            )
            return (
                *(self._milestone(scenario).case for scenario in self._visible()),
                *drafts,
            )

    def workspace(self, case_id: str, after: int = 0) -> CaseWorkspace | None:
        """Read currently available evidence, exact revisions and timeline deltas."""
        with self.browser.lock:
            scenario = next((item for item in self._visible() if item.case_id == case_id), None)
            if scenario is not None:
                return self._workspace(scenario, after)
            draft = self.browser.drafts.get(case_id)
            if (
                draft is None
                or self.role == Role.OPERATOR
                or (self.role == Role.REQUESTER and draft.case.kind == "recovery")
            ):
                return None
            return CaseWorkspace(
                draft.case,
                draft.events if after == 0 else (),
                max(after, 1),
                deadlines=draft.deadlines,
            )

    def submit_loan(self, command: LoanRequest) -> Intake:
        """Start the exact recorded loan or acknowledge arbitrary local input."""
        self._require(Role.REQUESTER)
        with self.browser.lock:
            if command == self.data.sample:
                scenario = self.data.allocation
                self.browser.runs[scenario.case_id] = FixtureRun()
                return Intake(case_id=scenario.case_id, state="planning")
            return self._practice("allocation", command.title, command.setup_deadline)

    def report_disruption(self, command: DisruptionRequest) -> Intake:
        """Start the recorded closure or acknowledge a custom staff report."""
        self._require(Role.STAFF)
        with self.browser.lock:
            if command == self.data.disruption:
                scenario = self.data.recovery
                self.browser.runs[scenario.case_id] = FixtureRun()
                return Intake(case_id=scenario.case_id, state="planning")
            return self._practice("recovery", command.reason, command.effective_at)

    def review(self, case_id: str, command: ReviewDecision) -> ReviewResult:
        """Bind each decision to an exact revision and preserve prior loans on conflict."""
        self._require(Role.REVIEWER)
        with self.browser.lock:
            scenario = self._scenario_for_case(case_id)
            if scenario is None:
                raise WorkflowError(404, "CASE_NOT_FOUND", "No review is available for this case.")
            run = self._run(scenario)
            case = self._milestone(scenario).case
            if command.decision_id in run.decisions:
                if run.decisions[command.decision_id] == command and run.decision is not None:
                    return run.decision
                raise WorkflowError(
                    409,
                    "DECISION_ID_REUSED",
                    "This decision ID already has a different submission.",
                )
            if command.revision_id != case.current_revision_id or case.state != "awaiting_review":
                raise WorkflowError(409, "STALE_REVISION", "Open the current reviewable revision.")
            if command.decision == "approve" and scenario.version == RECOVERY and run.stage == 1:
                if not run.contended:
                    raise WorkflowError(
                        409, "FIXTURE_STEP_REQUIRED", "Place the competing booking as Staff first."
                    )
                run.stage = 2
                run.operator = scenario.operator
                assert scenario.stale_error is not None
                blocked = scenario.stale_error.error
                raise WorkflowError(409, blocked.code, blocked.message)
            if command.decision == "reject":
                run.decision = ReviewResult(
                    case_id=case_id,
                    revision_id=command.revision_id,
                    decision_id=command.decision_id,
                    outcome="rejected",
                )
                self._terminal(
                    scenario,
                    run,
                    case,
                    "rejected",
                    "review_recorded",
                    ("Reviewer declined this revision. " + (command.reason or "")).strip(),
                    actor="reviewer",
                )
            else:
                run.decision = scenario.approval.model_copy(
                    update={"decision_id": command.decision_id}
                )
                run.stage = len(scenario.milestones) - 1
            run.decisions[command.decision_id] = command
            return run.decision

    def operator_queue(self) -> tuple[OperatorView, ...]:
        """Return only the Engineering operator's current assignment."""
        self._require(Role.OPERATOR)
        with self.browser.lock:
            run = self.browser.runs.get(self.data.recovery.case_id)
            return (run.operator,) if run is not None and run.operator is not None else ()

    def decide_handoff(self, request_id: str, command: OperatorDecision) -> OperatorView:
        """Validate the exact asset and window before updating the recorded case."""
        self._require(Role.OPERATOR)
        with self.browser.lock:
            scenario = self.data.recovery
            run = self.browser.runs.get(scenario.case_id)
            if run is None or run.operator is None or run.operator.request_id != request_id:
                raise WorkflowError(404, "REQUEST_NOT_FOUND", "No such handoff is assigned to you.")
            operator = run.operator
            if operator.state == "expired":
                raise WorkflowError(
                    409, "OPERATOR_REQUEST_EXPIRED", "The handoff confirmation window has expired."
                )
            if (
                operator.state != "pending"
                or operator.asset_id != command.asset_id
                or operator.window_start != command.window_start
            ):
                raise WorkflowError(
                    409, "OPERATOR_REQUEST_CHANGED", "Refresh for the current asset and window."
                )
            result = scenario.confirmed if command.decision == "confirm" else scenario.declined
            assert result is not None
            run.operator = result
            if command.decision == "confirm":
                run.stage = 3
            else:
                self._escalate(run, "Engineering declined the requested handoff.")
            return result

    def demo_action(self, command: DemoCommand) -> DemoResult:
        """Apply a reset or competing booking within the current browser's fixture."""
        self._require(Role.STAFF)
        with self.browser.lock:
            scenario = (
                self.data.allocation
                if command.fixture_version == ALLOCATION
                else self.data.recovery
            )
            if command.action == "reset_fixture":
                self.browser.runs[scenario.case_id] = FixtureRun()
                return DemoResult(action=command.action, fixture_version=command.fixture_version)
            if command.case_id != scenario.case_id or command.action != scenario.contention.action:
                raise WorkflowError(
                    404, "FIXTURE_ACTION_NOT_FOUND", "This action does not match the case."
                )
            run = self._run(scenario)
            milestone = self._milestone(scenario)
            if run.terminal is not None or run.stage != 1 or run.contended or milestone.through < 2:
                raise WorkflowError(
                    409, "FIXTURE_STEP_CHANGED", "The competing booking is no longer available."
                )
            run.contended = True
            if scenario.version == ALLOCATION:
                run.stage = 2
            return scenario.contention

    def expire_handoff(self) -> None:
        """Simulate advancing the test clock beyond the operator deadline."""
        self._require(Role.STAFF)
        with self.browser.lock:
            run = self.browser.runs.get(self.data.recovery.case_id)
            if run is None or run.operator is None or run.operator.state != "pending":
                raise WorkflowError(409, "FIXTURE_STEP_CHANGED", "No handoff is waiting to expire.")
            run.operator = run.operator.model_copy(update={"state": "expired"})
            self._escalate(run, "The Engineering handoff expired.")

    def _workspace(self, scenario: Scenario, after: int) -> CaseWorkspace:
        run = self._run(scenario)
        milestone = self._milestone(scenario)
        case = milestone.case
        visible = (
            *(
                event
                for event in scenario.events
                if event.seq <= (run.terminal.through - 1 if run.terminal else milestone.through)
            ),
            *run.final_events,
        )
        current = scenario.revisions.get(case.current_revision_id or "")
        previous = scenario.revisions.get(case.previous_revision_id or "")
        if scenario.version == RECOVERY and run.stage >= 2:
            if current and current.revision_id == scenario.milestones[1].case.current_revision_id:
                current = current.model_copy(update={"state": "stale"})
            if previous:
                previous = previous.model_copy(update={"state": "stale"})
        if current and case.state in {"committed", "rejected"}:
            current = current.model_copy(update={"state": case.state})
        references = _evidence_ids(visible, current)
        target = current or scenario.revisions[scenario.approval.revision_id]
        return CaseWorkspace(
            case=case.model_copy(update={"allowed_actions": self._actions(scenario, run, case)}),
            events=tuple(event for event in visible if after < event.seq),
            next_after=max(after, milestone.through),
            loans=scenario.after if case.state == "committed" else scenario.before,
            deadlines=tuple((plan.event_id, plan.setup_deadline) for plan in target.plans),
            scripted=True,
            fixture_version=scenario.version,
            current=current,
            previous=previous,
            evidence=tuple(item for key, item in scenario.evidence.items() if key in references),
            inventory=(
                scenario.inventory.items
                if scenario.inventory
                and self.role in {Role.REVIEWER, Role.STAFF}
                and case.state == "committed"
                else ()
            ),
            receipt=run.decision.receipt if run.decision else None,
            operator=run.operator,
        )

    def _actions(self, scenario: Scenario, run: FixtureRun, case: CaseView) -> tuple[str, ...]:
        if (
            self.role == Role.STAFF
            and run.stage == 1
            and run.terminal is None
            and not run.contended
        ):
            return (scenario.contention.action,)
        if self.role == Role.REVIEWER and case.state == "awaiting_review":
            return (
                ("approve", "reject")
                if scenario.version == ALLOCATION or run.contended
                else ("reject",)
            )
        return ()

    def _terminal(
        self,
        scenario: Scenario,
        run: FixtureRun,
        case: CaseView,
        state: str,
        kind: str,
        summary: str,
        *,
        actor: str,
    ) -> None:
        seq = scenario.milestones[run.stage].through + 1
        run.terminal = Milestone(case.model_copy(update={"state": state, "next_action": None}), seq)
        run.final_events = (
            TimelineEvent.model_validate(
                {
                    "event_id": f"{case.case_id}-event-{seq}",
                    "seq": seq,
                    "occurred_at": scenario.events[seq - 2].occurred_at,
                    "run_id": scenario.events[0].run_id,
                    "actor": actor,
                    "kind": kind,
                    "summary": summary[:160],
                    "data": {"revision_id": case.current_revision_id},
                }
            ),
        )

    def _escalate(self, run: FixtureRun, reason: str) -> None:
        scenario = self.data.recovery
        assert scenario.escalated is not None
        summary = (
            f"{reason} The {self.data.late_start} fallback is ready at {self.data.late_ready}, "
            f"after Event B's {self.data.late_deadline} deadline. Existing loans remain in place."
        )
        self._terminal(
            scenario, run, scenario.escalated, "escalated", "escalated", summary, actor="app"
        )

    def _practice(self, kind: str, title: str, when: datetime) -> Intake:
        case_id = f"local-{uuid4().hex[:12]}"
        case = CaseView.model_validate(
            {
                "case_id": case_id,
                "kind": kind,
                "title": title[:160],
                "state": "planning",
                "current_revision_id": None,
                "previous_revision_id": None,
                "affected_reservation_ids": [],
                "next_action": "Use the live backend to plan this request.",
                "allowed_actions": [],
            }
        )
        event = TimelineEvent(
            event_id=f"{case_id}-received",
            seq=1,
            occurred_at=datetime.now(UTC),
            run_id=None,
            actor="requester" if kind == "allocation" else "staff",
            kind="request_submitted" if kind == "allocation" else "disruption_recorded",
            summary="Request received." if kind == "allocation" else "Disruption received.",
            data={"case_id": case_id},
        )
        self.browser.drafts[case_id] = CaseWorkspace(case, (event,), 1, deadlines=((title, when),))
        return Intake(case_id=case_id, state="planning")

    def _run(self, scenario: Scenario) -> FixtureRun:
        return self.browser.runs.setdefault(scenario.case_id, FixtureRun())

    def _milestone(self, scenario: Scenario) -> Milestone:
        run = self.browser.runs.get(scenario.case_id)
        if run is None:
            return scenario.milestones[0]
        if run.stage == 0 and monotonic() - run.started >= self.interval:
            run.stage = 1
        return run.terminal or scenario.milestones[run.stage]

    def _visible(self) -> tuple[Scenario, ...]:
        if self.role == Role.OPERATOR:
            return ()
        return (
            (self.data.allocation,)
            if self.role == Role.REQUESTER
            else (self.data.allocation, self.data.recovery)
        )

    def _scenario_for_case(self, case_id: str) -> Scenario | None:
        return next((item for item in self._visible() if item.case_id == case_id), None)

    def _require(self, role: Role) -> None:
        if self.role != role:
            raise WorkflowError(403, "ROLE_FORBIDDEN", f"The {role.value} role is required.")


def _evidence_ids(events: tuple[TimelineEvent, ...], revision: RevisionView | None) -> set[str]:
    references = {citation.evidence_id for citation in revision.citations} if revision else set()
    for event in events:
        ids = event.data.get("evidence_ids")
        if isinstance(ids, list):
            references.update(item for item in ids if isinstance(item, str))
    return references
