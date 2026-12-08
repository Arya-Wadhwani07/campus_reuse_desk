"""Validated records exchanged by the workflow service and its trusted callers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, StringConstraints, model_validator

from campus_reuse_desk.contracts.common import Id as Id
from campus_reuse_desk.contracts.common import Record as Record
from campus_reuse_desk.contracts.policy import Citation, PresentationRule, Priority
from campus_reuse_desk.planning.itinerary import Itinerary, PlanScore

Quantity = Annotated[int, Field(strict=True, gt=0, le=10000)]
Minutes = Annotated[int, Field(strict=True, ge=0, le=1440)]
Version = Annotated[int, Field(strict=True, gt=0)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
ResourceKind = Literal["equipment", "transport", "pickup"]
CaseState = Literal[
    "planning",
    "replanning",
    "awaiting_operator",
    "awaiting_review",
    "committed",
    "rejected",
    "escalated",
]


class Role(StrEnum):
    """Role granted by the application identity layer."""

    REQUESTER = "requester"
    STAFF = "staff"
    REVIEWER = "reviewer"
    OPERATOR = "operator"


@dataclass(frozen=True)
class Actor:
    """Server-derived principal. HTTP payloads must never supply its roles or scopes."""

    actor_id: str
    roles: frozenset[Role]
    departments: frozenset[str] = frozenset()


class Window(Record):
    """Half-open interval with explicit timezone offsets."""

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def ordered(self) -> Self:
        """Reject empty and reversed windows."""
        if self.start >= self.end:
            raise ValueError("window end must follow start")
        return self


class Need(Record):
    """Equipment requirements and substitutions explicitly accepted by the requester."""

    need_id: Id
    category: Id
    quantity: Quantity
    capabilities: tuple[Id, ...] = ()
    alternatives: tuple[Id, ...] = ()
    source_connector: Id | None = None


class Event(Record):
    """Authoritative event constraints saved at intake."""

    event_id: Id
    venue: Id
    loan: Window
    setup_deadline: AwareDatetime
    setup_minutes: Minutes
    needs: Annotated[tuple[Need, ...], Field(min_length=1, max_length=24)]
    allow_partial: bool = False
    pickup_preferences: tuple[Id, ...] = ()
    pickup_not_before: AwareDatetime | None = None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        """Reject ambiguous needs and deadlines outside the loan."""
        if len({need.need_id for need in self.needs}) != len(self.needs):
            raise ValueError("need IDs must be unique within an event")
        if self.pickup_not_before is not None and self.pickup_not_before >= self.setup_deadline:
            raise ValueError("Collection must be possible before setup is due.")
        if self.setup_deadline > self.loan.end:
            raise ValueError("setup deadline cannot follow the loan end")
        return self


class Assignment(Record):
    """Human case assignments supplied by trusted application routing."""

    reviewer_id: Id
    staff_ids: tuple[Id, ...] = ()


class Target(Record):
    """Event and optional approved reservation resolved by the server."""

    event: Event
    reservation_id: Id | None = None


class Case(Record):
    """Durable case and the identifiers that define its authority boundary."""

    case_id: Id
    kind: Literal["allocation", "recovery"]
    title: Label
    owner_id: Id
    assignment: Assignment
    targets: tuple[Target, ...]
    state: CaseState = "planning"
    current_revision_id: Id | None = None
    previous_revision_id: Id | None = None
    active_run_id: Id | None = None
    active_run_until: AwareDatetime | None = None
    last_run_id: Id | None = None
    pending_operator_id: Id | None = None
    event_seq: int = 0
    search_count: int = 0
    retrieved_evidence_ids: tuple[Id, ...] = ()  # Legacy records kept IDs without version pins.
    retrieved_citations: dict[Id, Citation] = Field(default_factory=dict)
    last_operator_id: Id | None = None
    last_draft_id: Id | None = None
    first_draft_id: Id | None = None
    last_conflict: Conflict | None = None
    demo_checkpoint: Literal["armed", "paused", "released"] | None = None
    run_count: int = 0
    planning_queued_at: AwareDatetime | None = None

    @property
    def decision_search_count(self) -> int:
        """Allow an older ID-only case to retrieve verified citations for the first time."""
        return (
            0 if self.retrieved_evidence_ids and not self.retrieved_citations else self.search_count
        )


class PlanningRun(Record):
    """Case-bound handle issued by the application worker to its tool closures."""

    case_id: Id
    run_id: Id


class Resource(Record):
    """Authoritative stock, transport and pickup slot with a shared write boundary."""

    resource_id: Id
    kind: ResourceKind
    category: Id
    site: Id
    department: Id
    capacity: Annotated[int, Field(strict=True, ge=0, le=10000)]
    version: Version = 1
    available: bool = True
    condition: Literal["serviceable", "damaged", "maintenance"] = "serviceable"
    capabilities: tuple[Id, ...] = ()
    requires_prior: tuple[Id, ...] = ()
    handoff_minutes: Minutes = 0
    slot_required: bool = False
    slot: Window | None = None
    operator_id: Id | None = None
    evidence_ids: tuple[Id, ...] = ()
    pickup_address: Label | None = None
    inventory_note: Reason | None = None
    inputs: tuple[Id, ...] = ()
    signal: tuple[Id, Id] | None = None
    booking_epoch: Annotated[int, Field(strict=True, ge=0)] = 0

    @model_validator(mode="after")
    def slot_matches_kind(self) -> Self:
        """Require a window on pickup slots and operator scope on assets only."""
        if (self.kind == "pickup") != (self.slot is not None):
            raise ValueError("only pickup capacity has a slot window")
        if self.kind == "pickup" and self.operator_id is not None:
            raise ValueError("operator confirmations apply to assets")
        return self

    def fits(self, need: Need) -> bool:
        """Check the requested category or substitution and all required capabilities."""
        return self.category in (need.category, *need.alternatives) and set(
            need.capabilities
        ).issubset(self.capabilities)


class Travel(Record):
    """Authoritative, directed campus travel time."""

    origin: Id
    destination: Id
    minutes: Minutes


class Policy(Record):
    """Active structured rules and the exact source versions they were loaded from."""

    version: Id
    sources: dict[Id, Id] = Field(min_length=1)
    travel: tuple[Travel, ...] = ()
    allow_partial: bool = False
    evidence: dict[Id, Citation] = Field(default_factory=dict)
    required_evidence: tuple[Id, ...] = ()
    priority_evidence: Id | None = None
    partial_evidence: Id | None = None
    presentation: PresentationRule | None = None
    priorities: tuple[Priority, ...] = ("complete_events", "missing_quantity", "changed_pickups")

    @model_validator(mode="after")
    def unique_routes(self) -> Self:
        """Reject conflicting durations for a directed campus leg."""
        if len({(leg.origin, leg.destination) for leg in self.travel}) != len(self.travel):
            raise ValueError("travel legs must be unique")
        return self


class Selection(Record):
    """Proposed equipment or supporting transport at a stop."""

    resource_id: Id
    quantity: Quantity
    need_id: Id | None = None
    confirmation_id: Id | None = None


class Stop(Record):
    """Proposed pickup window and resources, with an optional managed slot."""

    site: Id
    window: Window
    slot_id: Id | None = None
    selections: Annotated[tuple[Selection, ...], Field(min_length=1, max_length=24)]


class Plan(Record):
    """Proposed ordered pickups for an exact event and reservation."""

    event_id: Id
    reservation_id: Id | None = None
    stops: Annotated[tuple[Stop, ...], Field(min_length=1, max_length=16)]
    retain_collected: tuple[Id, ...] = ()


class ProposalDraft(Record):
    """Untrusted proposed changes. The application derives all version pins."""

    plans: Annotated[tuple[Plan, ...], Field(min_length=1, max_length=12)]
    citations: tuple[Citation, ...] = Field(default=(), max_length=32)
    assumptions: tuple[Label, ...] = Field(default=(), max_length=16)
    escalated_event_ids: tuple[Id, ...] = Field(default=(), max_length=12)


class Proposal(ProposalDraft):
    """Persist proposals including legacy source-version pins from the workflow service."""

    cited_sources: dict[Id, Id] = Field(default_factory=dict, max_length=32)


class Use(Record):
    """A quantity held against a shared resource at a specific time."""

    resource_id: Id
    quantity: Quantity
    window: Window
    kind: ResourceKind
    site: Id
    pickup: Window
    need_id: Id | None = None
    blocked: bool = False


class Reservation(Record):
    """An approved booking whose claim rows are updated in the same transaction."""

    reservation_id: Id
    case_id: Id
    event: Event
    revision_id: Id
    version: Version
    active_until: AwareDatetime
    uses: tuple[Use, ...]


class Hold(Record):
    """Per-reservation occupancy in a resource's shared calendar."""

    reservation_id: Id
    end: AwareDatetime
    uses: tuple[Use, ...]


class AvailabilityBlock(Record):
    """A staff-reported site closure or unsafe asset, effective from a recorded time."""

    kind: Literal["site_closure", "asset_unavailable"]
    target_id: Id
    effective_at: AwareDatetime
    reason: Reason

    def affects(self, use: Use) -> bool:
        """Test the pickup site or equipment claim against this disruption."""
        if self.kind == "site_closure":
            return use.site == self.target_id and use.pickup.end > self.effective_at
        return use.resource_id == self.target_id and use.window.end > self.effective_at


class OperatorRequest(Record):
    """Nonbinding availability request assigned to one department operator."""

    request_id: Id
    case_id: Id
    event_id: Id
    department: Id
    operator_id: Id
    asset_id: Id
    site: Id
    window: Window
    expires_at: AwareDatetime
    slot_id: Id | None = None
    state: Literal["pending", "confirmed", "declined", "expired"] = "pending"
    confirmation_id: Id | None = None
    reason: Reason | None = None


class OperatorDecision(Record):
    """Operator response for the asset and start time they were shown."""

    decision: Literal["confirm", "decline"]
    asset_id: Id
    window_start: AwareDatetime
    reason: Reason | None = None


class Shortfall(Record):
    """An explicitly permitted unmet quantity in a reviewed proposal."""

    event_id: Id
    need_id: Id
    missing_quantity: Quantity


class Revision(Record):
    """Immutable exact proposal and the state versions reviewed by a human."""

    revision_id: Id
    previous_revision_id: Id | None
    run_id: Id
    proposal: Proposal
    policy_version: Id
    resource_versions: dict[Id, Version]
    reservation_versions: dict[Id, Version]
    shortfalls: tuple[Shortfall, ...] = ()
    itineraries: tuple[Itinerary, ...] = ()


class Draft(Record):
    """Immutable candidate before authoritative proposal validation."""

    revision_id: Id
    previous_revision_id: Id | None
    proposal: Proposal


class ProposalPreview(Record):
    """Read-only result from the same validator used to submit and commit."""

    itineraries: tuple[Itinerary, ...]
    shortfalls: tuple[Shortfall, ...]
    escalated_event_ids: tuple[Id, ...] = ()
    score: PlanScore
    ordering_key: tuple[int, ...]


class ReviewDecision(Record):
    """Reviewer command whose decision ID can be retried safely."""

    revision_id: Id
    decision_id: Id
    decision: Literal["approve", "reject"]
    reason: Reason | None = None


class Conflict(Record):
    """Safe facts describing why a proposal cannot commit."""

    code: Id
    message: Label
    resource_ids: tuple[Id, ...] = ()
    facts: dict[str, object] = Field(default_factory=dict)


class WorkflowError(Exception):
    """Expected application failure with a safe API status and typed facts."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        resource_ids: tuple[str, ...] = (),
        *,
        facts: dict[str, object] | None = None,
    ) -> None:
        self.status = status
        self.conflict = Conflict(
            code=code,
            message=message,
            resource_ids=resource_ids,
            facts=facts if facts is not None else {},
        )
        super().__init__(message)


class Receipt(Record):
    """Atomic commit outcome saved alongside the changed reservations."""

    commit_id: Id
    committed_at: AwareDatetime
    loan_ids: tuple[Id, ...]


class ReviewResult(Record):
    """Recorded commit, rejection, or blocked review outcome."""

    case_id: Id
    revision_id: Id
    decision_id: Id
    outcome: Literal["committed", "rejected", "blocked"]
    receipt: Receipt | None = None
    conflict: Conflict | None = None


class DecisionRecord(Record):
    """Privacy and idempotency binding for an exact review submission."""

    actor_id: Id
    command: ReviewDecision
    result: ReviewResult


class TimelineEvent(Record):
    """Append-only safe audit event ordered within its case."""

    event_id: Id
    seq: int
    occurred_at: AwareDatetime
    run_id: Id | None
    actor: Literal["app", "requester", "staff", "operator", "reviewer", "hermes"]
    kind: Id
    summary: Label
    data: dict[str, object]


def add_minutes(timestamp: AwareDatetime, minutes: int) -> AwareDatetime:
    """Advance a scheduled pickup by a configured duration."""
    return timestamp + timedelta(minutes=minutes)
