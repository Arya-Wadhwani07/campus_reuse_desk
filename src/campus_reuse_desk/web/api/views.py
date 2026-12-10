"""Translate durable workflow records into stable console data shapes."""

from collections import Counter

from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.contracts.api import (
    AllocationView,
    CaseView,
    ItemView,
    LoanView,
    OperatorView,
    PlanView,
    RevisionState,
    RevisionView,
    StopView,
    Unresolved,
)
from campus_reuse_desk.planning.itinerary import Itinerary
from campus_reuse_desk.workflow.models import (
    Actor,
    Case,
    Draft,
    Event,
    OperatorRequest,
    Plan,
    Reservation,
    Revision,
    Role,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow
from campus_reuse_desk.workflow.store import key

_NEXT = {
    "planning": "Planning pickups",
    "replanning": "Rechecking availability and the route",
    "awaiting_operator": "Waiting for the assigned department operator",
    "awaiting_review": "Waiting for the assigned reviewer",
    "escalated": "Staff follow-up required",
}


class Views:
    """Produce the same role-scoped projections for JSON and the future console."""

    def __init__(self, workflow: Workflow, campus: Campus) -> None:
        self.workflow = workflow
        self.departments = {row.department: row.name for row in campus.directory.departments}
        self.sites = {
            site.site_id: site.label
            for department in campus.directory.departments
            for site in department.locations
        }

    @staticmethod
    def case(actor: Actor, case: Case, demo_action: str | None = None) -> CaseView:
        """Project case details and current human action hints."""
        actions: list[str] = []
        if (
            case.state == "awaiting_review"
            and Role.REVIEWER in actor.roles
            and actor.actor_id == case.assignment.reviewer_id
        ):
            actions.extend(("approve", "reject"))
        if demo_action is not None:
            actions.append(demo_action)
        return CaseView(
            case_id=case.case_id,
            title=case.title,
            kind=case.kind,
            state=case.state,
            current_revision_id=case.current_revision_id or case.last_draft_id,
            previous_revision_id=case.previous_revision_id,
            affected_reservation_ids=tuple(
                row.reservation_id for row in case.targets if row.reservation_id is not None
            ),
            next_action=_NEXT.get(case.state),
            allowed_actions=tuple(actions),
        )

    @staticmethod
    def label(identifier: str) -> str:
        """Present readable labels for identifiers in the versioned catalog."""
        return identifier.replace("-", " ").replace("_", " ").capitalize()

    def reservations(self, case: Case) -> tuple[Reservation, ...]:
        """Read loan records enumerated from a case already authorized for this actor."""
        ids = (
            {f"loan-{case.case_id}"}
            if case.kind == "allocation"
            else {
                target.reservation_id
                for target in case.targets
                if target.reservation_id is not None
            }
        )
        records = self.workflow.store.atomic(
            lambda tx: self.workflow.store.read_many(
                (f"reservations/{identifier}" for identifier in ids), Reservation, tx
            )
        )
        return tuple(records[path] for path in sorted(records))

    def loan(self, row: Reservation) -> LoanView:
        """Project confirmed equipment, keeping pickup capacity in a separate field."""
        items: Counter[str] = Counter()
        for use in row.uses:
            if use.kind == "equipment" and not use.blocked:
                items[use.resource_id] += use.quantity
        return LoanView(
            loan_id=row.reservation_id,
            event_id=row.event.event_id,
            committed_revision_id=row.revision_id,
            items=tuple(
                ItemView(resource_id=name, label=self.label(name), quantity=quantity)
                for name, quantity in sorted(items.items())
            ),
            pickup_slot_ids=tuple(
                use.resource_id for use in row.uses if use.kind == "pickup" and not use.blocked
            ),
        )

    def operator(self, row: OperatorRequest) -> OperatorView:
        """Remove assignment identity and free text from the operator payload."""
        return OperatorView(
            request_id=row.request_id,
            case_id=row.case_id,
            department=self.departments.get(row.department, row.department),
            asset_id=row.asset_id,
            site=self.sites.get(row.site, row.site),
            window_start=row.window.start,
            window_end=row.window.end,
            expires_at=row.expires_at,
            state=row.state,
            confirmation_id=row.confirmation_id,
            slot_id=row.slot_id,
        )

    def revision(self, case: Case, revision_id: str) -> RevisionView:
        """Read an immutable draft or revision within this authorized case."""
        prefix = f"cases/{case.case_id}"
        revision_id = key(revision_id)
        revision = self.workflow.store.read(f"{prefix}/revisions/{revision_id}", Revision)
        item: Revision | Draft
        state: RevisionState
        unresolved: list[Unresolved] = []
        if revision is None:
            item = self.workflow.store.require(f"{prefix}/drafts/{revision_id}", Draft)
            state = (
                "needs_operator"
                if case.state == "awaiting_operator" and revision_id == case.last_draft_id
                else "draft"
            )
        else:
            item = revision
            state = "stale"
            if case.current_revision_id == revision_id:
                if case.state == "awaiting_review":
                    state = "ready_for_review"
                elif case.state == "committed":
                    state = "committed"
                elif case.state == "rejected":
                    state = "rejected"
            unresolved.extend(
                Unresolved(
                    event_id=row.event_id,
                    need_id=row.need_id,
                    missing_quantity=row.missing_quantity,
                    reason="missing_quantity",
                )
                for row in revision.shortfalls
            )
        unresolved.extend(
            Unresolved(event_id=identifier, reason="staff_follow_up")
            for identifier in item.proposal.escalated_event_ids
        )
        targets = {target.event.event_id: target.event for target in case.targets}
        timings = {row.event_id: row for row in revision.itineraries} if revision else {}
        reservations = (
            {row.reservation_id: row for row in self.reservations(case)}
            if any(plan.retain_collected for plan in item.proposal.plans)
            else {}
        )
        return RevisionView(
            case_id=case.case_id,
            revision_id=item.revision_id,
            previous_revision_id=item.previous_revision_id,
            state=state,
            assumptions=item.proposal.assumptions,
            citations=item.proposal.citations,
            plans=tuple(
                self._plan(
                    plan,
                    targets[plan.event_id],
                    timings.get(plan.event_id),
                    reservations.get(plan.reservation_id or ""),
                )
                for plan in item.proposal.plans
                if plan.event_id in targets
            ),
            unresolved=tuple(unresolved),
        )

    def _plan(
        self, plan: Plan, event: Event, timing: Itinerary | None, original: Reservation | None
    ) -> PlanView:
        stops = []
        allocations: list[AllocationView] = []
        for index, stop in enumerate(plan.stops):
            computed = timing.stops[index] if timing else None
            ids = tuple(selection.resource_id for selection in stop.selections)
            stops.append(
                StopView(
                    stop_id=f"stop-{index + 1}",
                    site=self.sites.get(stop.site, stop.site),
                    address=computed.address if computed else None,
                    resource_ids=ids,
                    slot_id=stop.slot_id,
                    window_start=stop.window.start,
                    window_end=stop.window.end,
                    handoff_minutes=computed.handoff_minutes if computed else None,
                    travel_from_previous_minutes=computed.travel_from_previous_minutes
                    if computed
                    else None,
                    depends_on=tuple(f"stop-{position + 1}" for position in computed.depends_on)
                    if computed
                    else (),
                )
            )
            allocations.extend(
                AllocationView(
                    resource_id=row.resource_id,
                    label=self.label(row.resource_id),
                    quantity=row.quantity,
                    disposition="reserve",
                )
                for row in stop.selections
            )
        if original is not None:
            allocations.extend(
                AllocationView(
                    resource_id=row.resource_id,
                    label=self.label(row.resource_id),
                    quantity=row.quantity,
                    disposition="retain",
                )
                for row in original.uses
                if row.resource_id in plan.retain_collected
            )
        return PlanView(
            event_id=plan.event_id,
            reservation_id=plan.reservation_id,
            venue_id=event.venue,
            loan_start=event.loan.start,
            loan_end=event.loan.end,
            setup_deadline=event.setup_deadline,
            ready_at=timing.ready_at if timing else None,
            travel_to_venue_minutes=timing.travel_to_venue_minutes if timing else None,
            setup_minutes=event.setup_minutes,
            stops=tuple(stops),
            allocations=tuple(allocations),
        )

    @staticmethod
    def staff(actor: Actor, *, reviewer_allowed: bool = False) -> None:
        """Check the route role before reading staff-visible fields."""
        if Role.STAFF not in actor.roles and not (
            reviewer_allowed and Role.REVIEWER in actor.roles
        ):
            raise WorkflowError(403, "FORBIDDEN_ROLE", "This action requires a staff role.")
