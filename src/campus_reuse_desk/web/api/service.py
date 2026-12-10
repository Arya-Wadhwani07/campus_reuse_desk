"""Apply HTTP-independent authentication scopes to workflow reads and writes."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4

from google.cloud.firestore import Transaction

from campus_reuse_desk.adapters.availability import _peak
from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.contracts.api import (
    CaseList,
    CaseView,
    DisruptionRequest,
    Intake,
    InventoryRow,
    InventoryView,
    LoanList,
    LoanRequest,
    OperatorList,
    Timeline,
)
from campus_reuse_desk.contracts.common import Record
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.web.api.demo import Demo
from campus_reuse_desk.web.api.views import Views
from campus_reuse_desk.workflow.models import (
    Actor,
    Assignment,
    AvailabilityBlock,
    Case,
    CaseState,
    Hold,
    OperatorRequest,
    Policy,
    Resource,
    ReviewDecision,
    ReviewResult,
    Revision,
    Role,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow, _can_view, _role
from campus_reuse_desk.workflow.store import key


class IntakeRate(Record):
    """A fixed-duration, durable per-actor intake budget."""

    minute: int
    count: int


class ApiService:
    """Share case authorization and console projections across application surfaces."""

    def __init__(
        self,
        workflow: Workflow,
        campus: Campus,
        assignment: Assignment,
        evidence: dict[str, Evidence],
        demo: Demo | None = None,
        arrival_clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.workflow = workflow
        self.campus = campus
        self.assignment = assignment
        self.evidence = evidence
        self.demo = demo
        self.views = Views(workflow, campus)
        self.arrival_clock = arrival_clock or (lambda: datetime.now(UTC))
        self.venues = {
            row.destination
            for row in campus.policy.travel
            if row.destination not in self.views.sites
        }
        self.categories = {row.category for row in campus.resources if row.kind == "equipment"}
        self.capabilities = {
            category: {
                capability
                for row in campus.resources
                if row.category == category
                for capability in row.capabilities
            }
            for category in self.categories
        }
        rule = campus.policy.presentation
        if rule:
            self.categories.add(rule.request_category)
            self.capabilities[rule.request_category] = {
                capability
                for row in campus.resources
                if row.category in {rule.projector, rule.substitute}
                for capability in row.capabilities
            } | {"hdmi", "usb-c"}
        self.capabilities.setdefault("tables", set()).add("standard_or_compact")

    def request_loan(self, actor: Actor, command: LoanRequest) -> Intake:
        """Validate supported inputs and persist requester intake before returning."""
        _role(actor, Role.REQUESTER)
        if (
            command.venue_id not in self.venues
            or any(
                row.category not in self.categories
                or not set(row.requirements).issubset(self.capabilities[row.category])
                for row in command.items
            )
            or not set(command.pickup_preferences).issubset({"morning_pickup"})
        ):
            raise WorkflowError(
                422, "UNSUPPORTED_REQUEST", "Choose a supported venue and equipment."
            )
        if command.setup_deadline <= self.workflow.clock():
            raise WorkflowError(422, "PAST_DEADLINE", "The setup deadline must be in the future.")
        self._rate_limit(actor)
        paused = bool(
            self.demo
            and self.demo.selected() == "new-loan-v1"
            and command.venue_id == "venue-student-center"
            and command.setup_deadline == datetime.fromisoformat("2026-12-09T11:00:00-08:00")
            and {item.category for item in command.items} == {"tables", "presentation_kit"}
        )
        event = command.event(uuid4().hex, setup_minutes=10)
        case = self.workflow.submit(
            actor, command.title, event, self.assignment, pause_first_draft=paused
        )
        return Intake(case_id=case.case_id, state=case.state)

    def report(self, actor: Actor, command: DisruptionRequest) -> Intake:
        """Queue a disruption by real site or resource, deriving scope from bookings."""
        _role(actor, Role.STAFF)
        if (
            command.site_id is not None
            and command.site_id not in self.views.sites
            or command.asset_id is not None
            and self.workflow.store.read(f"resources/{key(command.asset_id)}", Resource) is None
        ):
            raise WorkflowError(422, "UNSUPPORTED_TARGET", "Select a catalog site or asset.")
        self._rate_limit(actor)
        case = self.workflow.report_disruption(actor, command.block(), self.assignment)
        return Intake(case_id=case.case_id, state=case.state)

    def _rate_limit(self, actor: Actor) -> None:
        store = self.workflow.store
        minute = int(self.arrival_clock().timestamp()) // 60
        path = f"intake_limits/{key(actor.actor_id)}"

        def operation(tx: Transaction) -> None:
            previous = store.read(path, IntakeRate, tx)
            count = previous.count if previous and previous.minute == minute else 0
            if count >= 12:
                raise WorkflowError(429, "INTAKE_LIMIT", "The intake rate limit has been reached.")
            store.set(tx, path, IntakeRate(minute=minute, count=count + 1))

        store.atomic(operation)

    def case_view(self, actor: Actor, case: Case) -> CaseView:
        """Show current human actions and isolated fixture controls when applicable."""
        return self.views.case(
            actor, case, self.demo.action_for(actor, case) if self.demo else None
        )

    def cases(self, actor: Actor, state: CaseState | None) -> CaseList:
        """List only owned or explicitly assigned cases."""
        selectors: list[tuple[str, str]] = []
        if Role.REQUESTER in actor.roles:
            selectors.append(("owner_id", actor.actor_id))
        if Role.REVIEWER in actor.roles:
            selectors.append(("assignment.reviewer_id", actor.actor_id))
        if Role.STAFF in actor.roles:
            selectors.append(("assignment.staff_ids", actor.actor_id))
        if not selectors:
            raise WorkflowError(403, "FORBIDDEN_ROLE", "This role uses the department queue.")
        store = self.workflow.store
        rows = store.atomic(
            lambda tx: {
                case.case_id: case
                for field, value in selectors
                for case in store.lookup(
                    "cases",
                    field,
                    value,
                    Case,
                    tx,
                    operator="array_contains" if field.endswith("staff_ids") else "==",
                )
                if _can_view(actor, case) and (state is None or state == case.state)
            }
        )
        return CaseList(cases=tuple(self.case_view(actor, case) for case in rows.values()))

    def timeline(self, actor: Actor, case_id: str, after: int) -> Timeline:
        """Read an authorized cursor page and omit internal tool facts from requesters."""
        events = self.workflow.events(actor, case_id, after)
        if not actor.roles.intersection({Role.REVIEWER, Role.STAFF}):
            filtered = tuple(
                event
                for event in events
                if event.kind
                not in {"tool_completed", "model_turn_completed", "fixture_booking_created"}
            )
        else:
            filtered = tuple(events)
        return Timeline(
            case_id=case_id, events=filtered, next_after=events[-1].seq if events else after
        )

    def section(self, actor: Actor, case_id: str, evidence_id: str) -> Evidence:
        """Read only exact public citations observed in the caller's case."""
        case = self.workflow.case(actor, case_id)
        evidence = self.evidence.get(evidence_id)
        if evidence is not None:
            active = self.workflow.store.require("policies/active", Policy)
            if active.evidence.get(evidence_id) == evidence.citation():
                if case.retrieved_citations.get(evidence_id) == evidence.citation():
                    return evidence
                if case.current_revision_id:
                    revision = self.workflow.store.require(
                        f"cases/{case_id}/revisions/{case.current_revision_id}", Revision
                    )
                    if evidence.citation() in revision.proposal.citations:
                        return evidence
        raise WorkflowError(404, "NOT_FOUND", "That evidence is unavailable for this case.")

    def review(self, actor: Actor, case_id: str, command: ReviewDecision) -> ReviewResult:
        """Share the authorized transaction and stale response across API and console."""
        result = self.workflow.review(actor, case_id, command)
        if result.outcome == "blocked":
            assert result.conflict is not None
            raise WorkflowError(
                409,
                "STALE_REVISION",
                result.conflict.message,
                result.conflict.resource_ids,
                facts={
                    "revision_id": result.revision_id,
                    "conflict_code": result.conflict.code,
                    **result.conflict.facts,
                },
            )
        return result

    def loans(self, actor: Actor, case_id: str) -> LoanList:
        """Return durable, role-scoped loan records."""
        case = self.workflow.case(actor, case_id)
        return LoanList(
            case_id=case_id,
            loans=tuple(self.views.loan(row) for row in self.views.reservations(case)),
        )

    def inventory(self, actor: Actor, case_id: str) -> InventoryView:
        """Read scoped stock and current shared calendar quantities."""
        self.views.staff(actor, reviewer_allowed=True)
        case = self.workflow.case(actor, case_id)
        if not case.targets:
            return InventoryView(case_id=case_id, items=())
        requested = {need.category for target in case.targets for need in target.event.needs}
        alternatives = {
            item
            for target in case.targets
            for need in target.event.needs
            for item in need.alternatives
        }
        rule = self.campus.policy.presentation
        if rule and rule.request_category in requested:
            requested |= {rule.projector, rule.screen, rule.cable, rule.adapter}
        candidates = [
            row
            for row in self.campus.resources
            if row.kind != "equipment" or row.category in requested | alternatives
        ][:60]
        start = min(row.event.loan.start for row in case.targets)
        end = max(row.event.loan.end for row in case.targets)
        horizon = Window(start=start, end=end)
        store = self.workflow.store

        def operation(tx: Transaction) -> tuple[InventoryRow, ...]:
            resources = store.read_many(
                (f"resources/{row.resource_id}" for row in candidates), Resource, tx
            )
            blocks = store.read_many(
                {
                    path
                    for row in resources.values()
                    for path in (f"blocks/site:{row.site}", f"blocks/asset:{row.resource_id}")
                },
                AvailabilityBlock,
                tx,
            )
            result = []
            for row in resources.values():
                window = row.slot or horizon
                blocked = (
                    not row.available
                    or row.condition != "serviceable"
                    or any(
                        blocks[path].effective_at < window.end
                        for path in (f"blocks/site:{row.site}", f"blocks/asset:{row.resource_id}")
                        if path in blocks
                    )
                )
                holds = (
                    store.recent(
                        f"resources/{row.resource_id}/holds", "end", window.start, Hold, tx
                    )
                    if not blocked
                    else []
                )
                remaining = 0 if blocked else max(0, row.capacity - _peak(window, holds, set()))
                result.append(
                    InventoryRow(
                        resource_id=row.resource_id,
                        label=self.views.label(row.resource_id),
                        department=self.views.departments.get(row.department, row.department),
                        site=self.views.sites.get(row.site, row.site),
                        available_quantity=remaining,
                        status="blocked" if blocked else ("available" if remaining else "reserved"),
                    )
                )
            return tuple(sorted(result, key=lambda item: item.resource_id))

        return InventoryView(case_id=case_id, items=store.atomic(operation))

    def operators(self, actor: Actor) -> OperatorList:
        """List availability requests only for this assigned operator and department."""
        _role(actor, Role.OPERATOR)
        store = self.workflow.store
        rows = store.atomic(
            lambda tx: store.lookup(
                "operator_requests",
                "operator_id",
                actor.actor_id,
                OperatorRequest,
                tx,
            )
        )
        return OperatorList(
            requests=tuple(
                self.views.operator(row) for row in rows if row.department in actor.departments
            )
        )
