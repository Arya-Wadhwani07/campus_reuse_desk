"""Request and response contracts for the authenticated v1 API."""

from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.contracts.policy import Citation
from campus_reuse_desk.workflow.models import (
    AvailabilityBlock,
    CaseState,
    Event,
    Label,
    Need,
    Quantity,
    Reason,
    Role,
    TimelineEvent,
    Window,
)

DemoAction = Literal["reset_fixture", "take_loading_slot", "take_usb_c_adapter"]
FixtureVersion = Literal["new-loan-v1", "recovery-v1"]
RevisionState = Literal[
    "draft", "needs_operator", "ready_for_review", "stale", "committed", "rejected"
]


class LoanItem(Record):
    """One supported equipment need and its capability identifiers."""

    category: Id
    quantity: Quantity
    requirements: tuple[Id, ...] = Field(max_length=12)


class LoanRequest(Record):
    """Collect requester constraints without accepting identity or authority fields."""

    title: Label
    venue_id: Id
    setup_deadline: AwareDatetime
    loan_start: AwareDatetime
    loan_end: AwareDatetime
    items: tuple[LoanItem, ...] = Field(min_length=1, max_length=24)
    allow_substitutions: bool
    allow_partial: bool
    pickup_preferences: tuple[Id, ...] = Field(max_length=8)
    pickup_not_before: AwareDatetime | None = None

    @model_validator(mode="after")
    def valid_window(self) -> Self:
        """Keep setup within the loan and require one supported AV input."""
        if not self.loan_start < self.loan_end or self.setup_deadline > self.loan_end:
            raise ValueError("Loan dates or setup deadline are out of order.")
        if self.pickup_not_before is not None and self.pickup_not_before >= self.setup_deadline:
            raise ValueError("Collection must be possible before setup is due.")
        for item in self.items:
            if item.category == "presentation_kit":
                connectors = set(item.requirements) & {"hdmi", "usb-c"}
                if len(connectors) != 1:
                    raise ValueError("Select exactly one presentation source: hdmi or usb-c.")
        return self

    def event(self, event_id: str, setup_minutes: int) -> Event:
        """Translate approved catalog inputs into the authoritative event."""
        needs = []
        for index, item in enumerate(self.items, 1):
            presentation = item.category == "presentation_kit"
            connector = (
                next((value for value in item.requirements if value in ("hdmi", "usb-c")), None)
                if presentation
                else None
            )
            needs.append(
                Need(
                    need_id=f"need-{index}",
                    category=item.category,
                    quantity=item.quantity,
                    source_connector=connector,
                    capabilities=tuple(
                        value
                        for value in item.requirements
                        if value not in {connector, "standard_or_compact"}
                    ),
                    alternatives=("portable-display",)
                    if presentation and self.allow_substitutions
                    else (),
                )
            )
        return Event(
            event_id=event_id,
            venue=self.venue_id,
            loan=Window(start=self.loan_start, end=self.loan_end),
            setup_deadline=self.setup_deadline,
            setup_minutes=setup_minutes,
            needs=tuple(needs),
            allow_partial=self.allow_partial,
            pickup_preferences=self.pickup_preferences,
            pickup_not_before=self.pickup_not_before,
        )


class DisruptionRequest(Record):
    """Identify exactly one catalog asset or site to block."""

    kind: Literal["site_closure", "asset_unavailable"]
    site_id: Id | None = None
    asset_id: Id | None = None
    effective_at: AwareDatetime
    reason: Reason = Field(min_length=1)

    @model_validator(mode="after")
    def valid_target(self) -> Self:
        """Reject ambiguous or absent target identifiers."""
        if self.kind == "site_closure":
            if self.site_id is None or self.asset_id is not None:
                raise ValueError("Supply a site_id for a site closure.")
        elif self.asset_id is None or self.site_id is not None:
            raise ValueError("Supply an asset_id for an asset disruption.")
        return self

    def block(self) -> AvailabilityBlock:
        """Translate the verified target without accepting reservation IDs."""
        target = self.site_id or self.asset_id
        assert target is not None
        return AvailabilityBlock(
            kind=self.kind, target_id=target, effective_at=self.effective_at, reason=self.reason
        )


class SessionView(Record):
    """Identity and actions resolved from a server-side grant."""

    actor_id: Id
    display_name: Label
    roles: tuple[Role, ...]
    allowed_demo_actions: tuple[DemoAction, ...] = ()
    csrf_token: str | None = None


class Intake(Record):
    """Acknowledge a durable case at its initial state."""

    case_id: Id
    state: CaseState


class CaseView(Intake):
    """A scoped case with action hints for the console."""

    kind: Literal["allocation", "recovery"]
    title: Label
    current_revision_id: Id | None
    previous_revision_id: Id | None
    affected_reservation_ids: tuple[Id, ...]
    next_action: str | None
    allowed_actions: tuple[str, ...]


class CaseList(Record):
    """First page of cases assigned to the current actor."""

    cases: tuple[CaseView, ...]


class Timeline(Record):
    """Cursor-based case timeline."""

    case_id: Id
    events: tuple[TimelineEvent, ...]
    next_after: int


class StopView(Record):
    """One computed or draft pickup and its dependencies."""

    stop_id: Id
    site: str
    address: str | None = None
    resource_ids: tuple[Id, ...]
    slot_id: Id | None
    window_start: AwareDatetime
    window_end: AwareDatetime
    handoff_minutes: int | None
    travel_from_previous_minutes: int | None
    depends_on: tuple[Id, ...]


class ItemView(Record):
    """Quantity of a catalog item."""

    resource_id: Id
    label: str
    quantity: int


class AllocationView(ItemView):
    """Item proposed for reservation or retained from the existing loan."""

    disposition: Literal["reserve", "retain"]


class PlanView(Record):
    """One event's proposed acquisitions and setup deadline."""

    event_id: Id
    reservation_id: Id | None
    venue_id: Id
    loan_start: AwareDatetime
    loan_end: AwareDatetime
    setup_deadline: AwareDatetime
    ready_at: AwareDatetime | None
    travel_to_venue_minutes: int | None
    setup_minutes: int
    stops: tuple[StopView, ...]
    allocations: tuple[AllocationView, ...]


class Unresolved(Record):
    """Remaining quantity or whole event needing staff follow-up."""

    event_id: Id
    need_id: Id | None = None
    missing_quantity: int | None = None
    reason: Id


class RevisionView(Record):
    """Immutable content and current disposition of one proposal."""

    case_id: Id
    revision_id: Id
    previous_revision_id: Id | None
    state: RevisionState
    assumptions: tuple[str, ...]
    plans: tuple[PlanView, ...]
    citations: tuple[Citation, ...]
    unresolved: tuple[Unresolved, ...]


class LoanView(Record):
    """Durable loan and the revision that authorized its current allocations."""

    loan_id: Id
    event_id: Id
    status: Literal["confirmed"] = "confirmed"
    committed_revision_id: Id
    items: tuple[ItemView, ...]
    pickup_slot_ids: tuple[Id, ...]


class LoanList(Record):
    """Loans visible to this case's audience."""

    case_id: Id
    loans: tuple[LoanView, ...]


class InventoryRow(Record):
    """Stock or pickup availability within a case's planning horizon."""

    resource_id: Id
    label: str
    department: Label
    site: Label
    status: Literal["available", "reserved", "blocked"]
    available_quantity: int


class InventoryView(Record):
    """Case-scoped live inventory projection."""

    case_id: Id
    items: tuple[InventoryRow, ...]


class OperatorView(Record):
    """Exact asset and window visible to the assigned department operator."""

    request_id: Id
    case_id: Id
    department: Label
    asset_id: Id
    site: Label
    window_start: AwareDatetime
    window_end: AwareDatetime
    expires_at: AwareDatetime
    state: Literal["pending", "confirmed", "declined", "expired"]
    confirmation_id: Id | None
    slot_id: Id | None = None


class OperatorList(Record):
    """Bounded queue for the current department operator."""

    requests: tuple[OperatorView, ...]


class DemoCommand(Record):
    """Staff-only synthetic fixture or ledger action."""

    action: DemoAction
    fixture_version: FixtureVersion
    case_id: Id | None = None

    @model_validator(mode="after")
    def valid_subject(self) -> Self:
        """Scope a contention action to exactly its displayed case."""
        if (self.action == "reset_fixture") != (self.case_id is None):
            raise ValueError("Competing bookings require one case_id.")
        return self


class DemoResult(DemoCommand):
    """Return the resulting synthetic booking when it exists."""

    booking_id: Id | None = None


class ErrorBody(Record):
    """Safe API failure details."""

    code: Id
    message: Label
    details: dict[str, object] = Field(default_factory=dict)


class ErrorEnvelope(Record):
    """Uniform shape for HTTP and workflow failures."""

    error: ErrorBody
