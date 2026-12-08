"""Validated inputs and progress records for the limited Hermes toolset."""

from typing import Annotated, Literal

from pydantic import Field

from campus_reuse_desk.adapters.availability import StockQuery
from campus_reuse_desk.adapters.directory import Channel
from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.contracts.policy import SearchQuery
from campus_reuse_desk.workflow.models import Label, Proposal, ProposalDraft


class CaseInput(Record):
    """Read the context already bound to the current run."""


class ReservationInput(Record):
    """Select one affected reservation from the bound recovery case."""

    reservation_id: Id


class PolicyInput(SearchQuery):
    """Explicitly identify the evidence gap that motivated a follow-up search."""

    missing_rule: Label | None = None
    exact_evidence_ids: tuple[Id, ...] = Field(default=(), max_length=5)


class StockLookup(StockQuery):
    """Route one read to a legitimate channel and pickup location."""

    channel: Channel


class StockBatch(Record):
    """Batch independent department reads within the same case."""

    lookups: tuple[StockLookup, ...] = Field(min_length=1, max_length=6)


class Inquiry(StockQuery):
    """Ask the authorized operator about a specific asset and pickup."""

    asset_id: Id


class ProposalInput(Record):
    """Accept a structured plan for a preview or exact review proposal."""

    proposal: ProposalDraft

    def to_proposal(self) -> Proposal:
        """Convert model output without accepting the application's legacy version pins."""
        return Proposal.model_validate(self.proposal.model_dump())


class Escalation(Record):
    """End a bounded run with a safe staff follow-up reason."""

    reason: Literal["no_feasible_plan", "missing_evidence", "department_unavailable"]


class Usage(Record):
    """Record observable model totals separately from wall-clock tool durations."""

    model: Id
    scope: Literal["model_turn", "session"] = "session"
    session_id: Id | None = None
    input_tokens: Annotated[int, Field(ge=0)] | None = None
    output_tokens: Annotated[int, Field(ge=0)] | None = None
    session_input_tokens: Annotated[int, Field(ge=0)] | None = None
    session_output_tokens: Annotated[int, Field(ge=0)] | None = None
    api_calls: Annotated[int, Field(ge=0)] | None = None
    duration_ms: Annotated[int, Field(ge=0)]
