"""Application-owned case transitions and durable human booking authorization."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Literal, TypeVar
from uuid import uuid4

from google.cloud.firestore import Client, Transaction

from campus_reuse_desk.contracts.policy import Evidence, SearchQuery
from campus_reuse_desk.workflow.bookings import write_bookings
from campus_reuse_desk.workflow.models import (
    Actor,
    Assignment,
    AvailabilityBlock,
    Case,
    DecisionRecord,
    Event,
    OperatorDecision,
    OperatorRequest,
    PlanningRun,
    Policy,
    Proposal,
    ProposalPreview,
    Receipt,
    Reservation,
    Resource,
    ReviewDecision,
    ReviewResult,
    Revision,
    Role,
    Target,
    TimelineEvent,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.store import Store, key
from campus_reuse_desk.workflow.validation import conflict, validate

_RELEASE_RUN = {"active_run_id": None, "active_run_until": None}
_PLANNING = ("planning", "replanning")
_MAX_POLICY_SEARCHES = 4
T = TypeVar("T")


def _role(actor: Actor, role: Role) -> None:
    if not isinstance(actor, Actor) or role not in actor.roles:
        raise WorkflowError(403, "FORBIDDEN_ROLE", "This action requires an assigned human role.")


def _missing() -> WorkflowError:
    return WorkflowError(404, "NOT_FOUND", "Workflow record is unavailable.")


def _can_view(actor: Actor, case: Case) -> bool:
    return isinstance(actor, Actor) and (
        (
            Role.REQUESTER in actor.roles
            and case.kind == "allocation"
            and actor.actor_id == case.owner_id
        )
        or (Role.REVIEWER in actor.roles and actor.actor_id == case.assignment.reviewer_id)
        or (Role.STAFF in actor.roles and actor.actor_id in case.assignment.staff_ids)
    )


class Workflow:
    """Shared service called with identities and assignments from trusted application code."""

    def __init__(self, client: Client, clock: Callable[[], datetime] | None = None) -> None:
        self.store = Store(client)
        self.clock = clock if clock is not None else lambda: datetime.now(UTC)

    def submit(self, actor: Actor, title: str, event: Event, assignment: Assignment) -> Case:
        """Persist the request in the planning queue before acknowledging it."""
        _role(actor, Role.REQUESTER)
        case = Case(
            case_id=uuid4().hex,
            kind="allocation",
            title=title,
            owner_id=actor.actor_id,
            assignment=assignment,
            targets=(Target(event=event),),
        )

        def operation(tx: Transaction) -> Case:
            return self._event(
                tx,
                case,
                "requester",
                "request_submitted",
                "Loan request saved.",
                {"case_id": case.case_id},
                new=True,
            )

        return self.store.atomic(operation)

    def report_disruption(
        self, actor: Actor, report: AvailabilityBlock, assignment: Assignment
    ) -> Case:
        """Block impacted pickups and derive recovery scope from approved reservations."""
        _role(actor, Role.STAFF)
        prefix = "site" if report.kind == "site_closure" else "asset"
        path = f"blocks/{prefix}:{report.target_id}"
        case_id = uuid4().hex
        assignment = Assignment(
            reviewer_id=assignment.reviewer_id,
            staff_ids=tuple(dict.fromkeys((*assignment.staff_ids, actor.actor_id))),
        )

        def operation(tx: Transaction) -> Case:
            if self.store.read(path, AvailabilityBlock, tx) is not None:
                raise conflict("ALREADY_BLOCKED", "This resource or site already has a disruption.")
            reservations = self.store.recent(
                "reservations", "active_until", report.effective_at, Reservation, tx
            )
            affected = [row for row in reservations if any(report.affects(use) for use in row.uses)]
            targets = tuple(
                Target(event=row.event, reservation_id=row.reservation_id) for row in affected
            )
            case = Case(
                case_id=case_id,
                title="Disruption recovery",
                kind="recovery",
                owner_id=actor.actor_id,
                assignment=assignment,
                targets=targets,
                state="planning" if 0 < len(targets) <= 12 else "escalated",
            )
            self.store.create(tx, path, report)
            for row in affected:
                uses = tuple(
                    use.model_copy(update={"blocked": True}) if report.affects(use) else use
                    for use in row.uses
                )
                self.store.set(
                    tx,
                    f"reservations/{row.reservation_id}",
                    row.model_copy(
                        update={"uses": uses, "version": row.version + 1},
                    ),
                )
            return self._event(
                tx,
                case,
                "staff",
                "disruption_recorded",
                "Disruption and affected pickups saved.",
                {
                    "case_id": case_id,
                    "affected_reservation_ids": [row.reservation_id for row in affected],
                },
                new=True,
            )

        return self.store.atomic(operation)

    def case(self, actor: Actor, case_id: str) -> Case:
        """Load one case only for an owner or assigned staff or reviewer."""
        case = self.store.require(f"cases/{key(case_id)}", Case)
        if not _can_view(actor, case):
            raise _missing()
        return case

    def events(self, actor: Actor, case_id: str, after: int = 0) -> list[TimelineEvent]:
        """Read a bounded timeline page after the given cursor."""
        case = self.case(actor, case_id)
        if after < 0:
            raise WorkflowError(422, "INVALID_CURSOR", "Timeline cursor cannot be negative.")
        return self.store.page_events(f"cases/{case.case_id}/events", after, TimelineEvent, 100)

    def revision(self, actor: Actor, case_id: str, revision_id: str) -> Revision:
        """Read the exact immutable proposal from a case the actor can see."""
        case = self.case(actor, case_id)
        return self.store.require(f"cases/{case.case_id}/revisions/{key(revision_id)}", Revision)

    def start_run(self, case_id: str) -> PlanningRun:
        """Worker-only entry point issuing a lease to one queued case."""
        run = PlanningRun(case_id=key(case_id), run_id=uuid4().hex)

        def operation(tx: Transaction) -> PlanningRun:
            case = self.store.require(f"cases/{run.case_id}", Case, tx)
            now = self.clock()
            if case.state not in _PLANNING or (
                case.active_run_until is not None and case.active_run_until > now
            ):
                raise conflict("CASE_NOT_PLANNING", "This case has no available planning run.")
            case = case.model_copy(
                update={
                    "active_run_id": run.run_id,
                    "last_run_id": run.run_id,
                    "active_run_until": now + timedelta(minutes=5),
                }
            )
            self._event(tx, case, "app", "planning_started", "Planning worker started.", {})
            return run

        return self.store.atomic(operation)

    def affected_reservation(self, run: PlanningRun, reservation_id: str) -> Reservation:
        """Read only a reservation enumerated by the server for this active recovery run."""
        reservation_id = key(reservation_id)

        def operation(tx: Transaction) -> Reservation:
            case = self._active_case(tx, run)
            if case.kind != "recovery" or reservation_id not in {
                target.reservation_id for target in case.targets
            }:
                raise _missing()
            return self.store.require(f"reservations/{reservation_id}", Reservation, tx)

        return self.store.atomic(operation)

    def request_operator(
        self,
        run: PlanningRun,
        event_id: str,
        asset_id: str,
        window: Window,
        *,
        site_scope: tuple[str, str] | None = None,
    ) -> OperatorRequest:
        """Release the planning run while a scoped operator checks availability."""
        event_id, asset_id = key(event_id), key(asset_id)
        request_id = uuid4().hex

        def operation(tx: Transaction) -> OperatorRequest:
            case = self._active_case(tx, run)
            event = next(
                (target.event for target in case.targets if target.event.event_id == event_id), None
            )
            if event is None:
                raise _missing()
            asset = self.store.require(f"resources/{asset_id}", Resource, tx)
            if site_scope is not None and (asset.department, asset.site) != site_scope:
                raise _missing()
            policy = self.store.require("policies/active", Policy, tx)
            bundle = policy.presentation
            fits = any(
                asset.fits(need)
                if bundle is None or need.category != bundle.request_category
                else (
                    asset.category == bundle.substitute
                    and bundle.allow_substitution
                    and bundle.substitute in need.alternatives
                    and need.source_connector in asset.inputs
                    and set(need.capabilities).issubset(asset.capabilities)
                )
                for need in event.needs
            )
            blocks = self.store.read_many(
                (f"blocks/asset:{asset_id}", f"blocks/site:{asset.site}"),
                AvailabilityBlock,
                tx,
            )
            now = self.clock()
            if (
                asset.operator_id is None
                or not asset.available
                or asset.condition != "serviceable"
                or not now < window.start <= event.setup_deadline
                or window.end > event.loan.end
                or (asset.kind != "transport" and not fits)
                or any(
                    (window.end if block.kind == "site_closure" else event.loan.end)
                    > block.effective_at
                    for block in blocks.values()
                )
            ):
                raise conflict(
                    "INVALID_OPERATOR_REQUEST",
                    "This asset cannot be checked for that pickup window.",
                    asset_id,
                )
            row = OperatorRequest(
                request_id=request_id,
                case_id=case.case_id,
                event_id=event_id,
                department=asset.department,
                operator_id=asset.operator_id,
                asset_id=asset_id,
                site=asset.site,
                window=window,
                expires_at=min(window.start, now + timedelta(minutes=30)),
            )
            self.store.create(tx, f"operator_requests/{request_id}", row)
            case = case.model_copy(
                update={
                    **_RELEASE_RUN,
                    "state": "awaiting_operator",
                    "pending_operator_id": request_id,
                }
            )
            self._event(
                tx,
                case,
                "app",
                "operator_requested",
                "Waiting for operator availability.",
                {"request_id": request_id, "state": row.state, "confirmation_id": None},
            )
            return row

        return self.store.atomic(operation)

    def operator_request(self, actor: Actor, request_id: str) -> OperatorRequest:
        """Read an availability request only for its assigned department operator."""
        return self._operator(actor, request_id)

    def decide_operator(
        self, actor: Actor, request_id: str, command: OperatorDecision
    ) -> OperatorRequest:
        """Record one operator response without changing allocations or approving a loan."""
        confirmation_id = uuid4().hex

        def operation(tx: Transaction) -> OperatorRequest:
            row = self._operator(actor, request_id, tx)
            case = self.store.require(f"cases/{row.case_id}", Case, tx)
            now = self.clock()
            if (command.asset_id, command.window_start) != (row.asset_id, row.window.start):
                raise conflict(
                    "OPERATOR_REQUEST_CHANGED", "Respond to the exact requested asset and window."
                )
            if not self._pending_operator(case, row):
                raise conflict(
                    "OPERATOR_REQUEST_CLOSED", "This operator request has already ended."
                )
            if now >= row.expires_at:
                row = row.model_copy(update={"state": "expired"})
            elif command.decision == "confirm":
                asset = self.store.require(f"resources/{row.asset_id}", Resource, tx)
                if not asset.available or (asset.operator_id, asset.department, asset.site) != (
                    row.operator_id,
                    row.department,
                    row.site,
                ):
                    raise conflict(
                        "OPERATOR_REQUEST_CHANGED",
                        "The asset availability or operator assignment changed.",
                    )
                row = row.model_copy(
                    update={
                        "state": "confirmed",
                        "confirmation_id": confirmation_id,
                        "reason": command.reason,
                    }
                )
                self.store.create(tx, f"confirmations/{confirmation_id}", row)
            else:
                row = row.model_copy(update={"state": "declined", "reason": command.reason})
            self._finish_operator(tx, case, row, "operator")
            return row

        row = self.store.atomic(operation)
        if row.state == "expired":
            raise conflict(
                "OPERATOR_REQUEST_EXPIRED", "The operator response arrived after expiry."
            )
        return row

    def expire_operator(self, request_id: str) -> bool:
        """Worker-only timeout transition, safe to repeat after the operator responds."""
        request_id = key(request_id)

        def operation(tx: Transaction) -> bool:
            row = self.store.require(f"operator_requests/{request_id}", OperatorRequest, tx)
            case = self.store.require(f"cases/{row.case_id}", Case, tx)
            if not self._pending_operator(case, row) or self.clock() < row.expires_at:
                return False
            self._finish_operator(tx, case, row.model_copy(update={"state": "expired"}), "app")
            return True

        return self.store.atomic(operation)

    @staticmethod
    def _pending_operator(case: Case, row: OperatorRequest) -> bool:
        return (
            row.state == "pending"
            and case.state == "awaiting_operator"
            and case.pending_operator_id == row.request_id
        )

    def _finish_operator(
        self,
        tx: Transaction,
        case: Case,
        row: OperatorRequest,
        actor: Literal["app", "operator"],
    ) -> None:
        self.store.set(tx, f"operator_requests/{row.request_id}", row)
        case = case.model_copy(update={"state": "replanning", "pending_operator_id": None})
        self._event(
            tx,
            case,
            actor,
            "operator_decided",
            "Operator availability outcome recorded.",
            {
                "request_id": row.request_id,
                "state": row.state,
                "confirmation_id": row.confirmation_id,
            },
        )

    def read_for_run(self, run: PlanningRun, read: Callable[[Transaction, Case], T]) -> T:
        """Run an internal read adapter against the active case in one transaction."""
        return self.store.atomic(lambda tx: read(tx, self._active_case(tx, run)))

    def search_policy(
        self,
        run: PlanningRun,
        request: SearchQuery,
        search: Callable[[SearchQuery], list[Evidence]],
    ) -> list[Evidence]:
        """Consume the case decision's search budget and record exact retrieved evidence."""

        def operation(tx: Transaction) -> list[Evidence]:
            case = self._active_case(tx, run)
            if case.search_count >= _MAX_POLICY_SEARCHES:
                raise WorkflowError(
                    429,
                    "SEARCH_BUDGET_EXHAUSTED",
                    "This planning decision used its policy-search allowance.",
                )
            active = self.store.require("policies/active", Policy, tx)
            evidence = search(request)
            if any(active.evidence.get(row.evidence_id) != row.citation() for row in evidence):
                raise WorkflowError(
                    503, "POLICY_INDEX_STALE", "The local index does not match the active policy."
                )
            case = case.model_copy(update={"search_count": case.search_count + 1})
            self._event(
                tx,
                case,
                "app",
                "retrieval_completed",
                "Versioned policy sections retrieved.",
                {"query": request.query, "evidence_ids": [row.evidence_id for row in evidence]},
            )
            return evidence

        return self.store.atomic(operation)

    def preview(self, run: PlanningRun, proposal: Proposal) -> ProposalPreview:
        """Compute an itinerary and capacity result without submitting a revision."""
        return self.read_for_run(
            run,
            lambda tx, case: validate(self.store, tx, case, proposal, self.clock()).preview(),
        )

    def propose(self, run: PlanningRun, proposal: Proposal) -> Revision:
        """Validate and persist a new immutable revision, then release the run at human review."""
        revision_id = uuid4().hex

        def operation(tx: Transaction) -> Revision:
            case = self._active_case(tx, run)
            facts = validate(self.store, tx, case, proposal, self.clock())
            revision = Revision(
                revision_id=revision_id,
                previous_revision_id=case.current_revision_id,
                run_id=run.run_id,
                proposal=proposal,
                policy_version=facts.policy.version,
                resource_versions={
                    identifier: row.version for identifier, row in facts.resources.items()
                },
                reservation_versions={
                    row.reservation_id: row.version for row in facts.originals.values()
                },
                shortfalls=tuple(facts.shortfalls),
                itineraries=tuple(facts.itineraries),
            )
            self.store.create(tx, f"cases/{case.case_id}/revisions/{revision_id}", revision)
            case = case.model_copy(
                update={
                    **_RELEASE_RUN,
                    "state": "awaiting_review",
                    "current_revision_id": revision_id,
                    "previous_revision_id": revision.previous_revision_id,
                }
            )
            self._event(
                tx,
                case,
                "app",
                "proposal_ready",
                "Exact proposal saved for human review.",
                {"revision_id": revision_id, "previous_revision_id": revision.previous_revision_id},
            )
            return revision

        return self.store.atomic(operation)

    def review(self, actor: Actor, case_id: str, command: ReviewDecision) -> ReviewResult:
        """Accept an exact authorized reviewer decision and atomically record its outcome."""
        _role(actor, Role.REVIEWER)
        case_id = key(case_id)
        result_base = ReviewResult(
            case_id=case_id,
            revision_id=command.revision_id,
            decision_id=command.decision_id,
            outcome="rejected",
        )
        commit_id = uuid4().hex

        def operation(tx: Transaction) -> ReviewResult:
            case = self.store.require(f"cases/{case_id}", Case, tx)
            if actor.actor_id != case.assignment.reviewer_id:
                raise _missing()
            path = f"review_decisions/{command.decision_id}"
            existing = self.store.read(path, DecisionRecord, tx)
            if existing is not None:
                if (
                    existing.actor_id,
                    existing.result.case_id,
                    existing.command.revision_id,
                    existing.command.decision,
                ) != (
                    actor.actor_id,
                    case_id,
                    command.revision_id,
                    command.decision,
                ):
                    raise conflict(
                        "DECISION_ID_CONFLICT", "This decision ID is bound to a different action."
                    )
                return existing.result

            revision = self.store.require(
                f"cases/{case_id}/revisions/{command.revision_id}", Revision, tx
            )
            current = (
                case.state == "awaiting_review" and case.current_revision_id == revision.revision_id
            )
            try:
                if not current:
                    raise conflict("STALE_REVISION", "This revision is no longer awaiting review.")
                result = self._apply_review(tx, case, revision, command, result_base, commit_id)
            except WorkflowError as error:
                if error.status != 409:
                    raise
                result = result_base.model_copy(
                    update={"outcome": "blocked", "conflict": error.conflict}
                )
                if current:
                    case = case.model_copy(update={"state": "replanning", "search_count": 0})
                self._event(
                    tx,
                    case,
                    "reviewer",
                    "approval_blocked",
                    error.conflict.message,
                    {
                        "revision_id": revision.revision_id,
                        "decision_id": command.decision_id,
                        **error.conflict.model_dump(),
                    },
                )
            self.store.create(
                tx, path, DecisionRecord(actor_id=actor.actor_id, command=command, result=result)
            )
            return result

        return self.store.atomic(operation)

    def _apply_review(
        self,
        tx: Transaction,
        case: Case,
        revision: Revision,
        command: ReviewDecision,
        result: ReviewResult,
        commit_id: str,
    ) -> ReviewResult:
        if command.decision == "approve":
            now = self.clock()
            facts = validate(self.store, tx, case, revision.proposal, now, revision)
            loan_ids = write_bookings(self.store, tx, case, revision, facts)
            result = result.model_copy(
                update={
                    "outcome": "committed",
                    "receipt": Receipt(
                        commit_id=commit_id,
                        committed_at=now,
                        loan_ids=loan_ids,
                    ),
                }
            )
        case = case.model_copy(update={"state": result.outcome})
        case = self._event(
            tx,
            case,
            "reviewer",
            "review_recorded",
            "Reviewer decision saved.",
            {
                "revision_id": revision.revision_id,
                "decision_id": command.decision_id,
                "decision": command.decision,
            },
        )
        if result.receipt is not None:
            case = self._event(
                tx,
                case,
                "app",
                "loan_committed",
                "Booking committed atomically.",
                {
                    "revision_id": revision.revision_id,
                    "commit_id": commit_id,
                    "loan_ids": result.receipt.loan_ids,
                },
            )
            escalations = sorted(
                set(revision.proposal.escalated_event_ids)
                | {entry.event_id for entry in revision.shortfalls}
            )
            if escalations:
                self._event(
                    tx,
                    case,
                    "app",
                    "escalated",
                    "Unresolved commitments require staff follow-up.",
                    {
                        "revision_id": revision.revision_id,
                        "event_ids": escalations,
                        "reason": "unresolved_commitments",
                    },
                )
        return result

    def _active_case(self, tx: Transaction, run: PlanningRun) -> Case:
        case = self.store.require(f"cases/{run.case_id}", Case, tx)
        if (
            case.active_run_id != run.run_id
            or case.state not in _PLANNING
            or case.active_run_until is None
            or case.active_run_until <= self.clock()
        ):
            raise conflict("RUN_INACTIVE", "This planning run is no longer active for its case.")
        return case

    def _operator(
        self, actor: Actor, request_id: str, tx: Transaction | None = None
    ) -> OperatorRequest:
        _role(actor, Role.OPERATOR)
        request = self.store.require(f"operator_requests/{key(request_id)}", OperatorRequest, tx)
        if request.operator_id != actor.actor_id or request.department not in actor.departments:
            raise _missing()
        return request

    def _event(
        self,
        tx: Transaction,
        case: Case,
        actor: Literal["app", "requester", "staff", "operator", "reviewer"],
        kind: str,
        summary: str,
        data: dict[str, object],
        *,
        new: bool = False,
    ) -> Case:
        seq = case.event_seq + 1
        event = TimelineEvent(
            event_id=f"{case.case_id}-{seq}",
            seq=seq,
            occurred_at=self.clock(),
            run_id=case.last_run_id,
            actor=actor,
            kind=kind,
            summary=summary,
            data=data,
        )
        path = f"cases/{case.case_id}"
        case = case.model_copy(update={"event_seq": seq})
        if new:
            self.store.create(tx, path, case)
        else:
            self.store.set(tx, path, case)
        self.store.create(tx, f"{path}/events/{seq:09d}", event)
        return case
