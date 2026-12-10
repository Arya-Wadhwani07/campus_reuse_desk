"""Define the data the console consumes from its request-scoped provider."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from campus_reuse_desk.contracts.api import (
    CaseView,
    DemoCommand,
    DemoResult,
    DisruptionRequest,
    FixtureVersion,
    Intake,
    InventoryRow,
    LoanRequest,
    LoanView,
    OperatorView,
    RevisionView,
    SessionView,
)
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.workflow.models import (
    OperatorDecision,
    Receipt,
    ReviewDecision,
    ReviewResult,
    TimelineEvent,
)


@dataclass(frozen=True)
class CaseWorkspace:
    """Combine a case projection with its ordered timeline delta and confirmed outcomes."""

    case: CaseView
    events: tuple[TimelineEvent, ...]
    next_after: int
    loans: tuple[LoanView, ...] = ()
    deadlines: tuple[tuple[str, datetime], ...] = ()
    scripted: bool = False
    fixture_version: FixtureVersion | None = None
    current: RevisionView | None = None
    previous: RevisionView | None = None
    evidence: tuple[Evidence, ...] = ()
    inventory: tuple[InventoryRow, ...] = ()
    receipt: Receipt | None = None
    operator: OperatorView | None = None


class ConsoleGateway(Protocol):
    """Case reads and requester intake scoped to the current session."""

    session: SessionView

    def list_cases(self) -> tuple[CaseView, ...]:
        """Return the cases the current actor can see."""
        ...

    def workspace(self, case_id: str, after: int = 0) -> CaseWorkspace | None:
        """Read a scoped case and only the events after the supplied cursor."""
        ...

    def submit_loan(self, command: LoanRequest) -> Intake:
        """Accept a new loan request for planning."""
        ...

    def report_disruption(self, command: DisruptionRequest) -> Intake:
        """Accept a staff disruption report for recovery planning."""
        ...

    def review(self, case_id: str, command: ReviewDecision) -> ReviewResult:
        """Submit a decision for one exact revision."""
        ...

    def operator_queue(self) -> tuple[OperatorView, ...]:
        """Return the current operator's assigned requests."""
        ...

    def decide_handoff(self, request_id: str, command: OperatorDecision) -> OperatorView:
        """Confirm or decline one exact operator request."""
        ...

    def demo_action(self, command: DemoCommand) -> DemoResult:
        """Apply a staff-authorized isolated scenario action."""
        ...
