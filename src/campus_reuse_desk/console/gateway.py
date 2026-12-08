"""Define the data the console consumes from its request-scoped provider."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from campus_reuse_desk.contracts.api import CaseView, Intake, LoanRequest, LoanView, SessionView
from campus_reuse_desk.workflow.models import TimelineEvent


@dataclass(frozen=True)
class CaseWorkspace:
    """Combine a case projection with its ordered timeline delta and confirmed outcomes."""

    case: CaseView
    events: tuple[TimelineEvent, ...]
    next_after: int
    loans: tuple[LoanView, ...] = ()
    deadlines: tuple[tuple[str, datetime], ...] = ()
    scripted: bool = False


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
