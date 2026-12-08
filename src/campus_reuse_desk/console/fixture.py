"""Replay versioned API snapshots in the standalone, loopback-only console."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from campus_reuse_desk.console.gateway import CaseWorkspace
from campus_reuse_desk.contracts.api import (
    CaseView,
    Intake,
    LoanList,
    LoanRequest,
    RevisionView,
    SessionView,
    Timeline,
)
from campus_reuse_desk.workflow.models import Role, TimelineEvent


@dataclass(frozen=True)
class Milestone:
    """A recorded case projection and its last visible timeline event."""

    view: CaseView
    through: int


@dataclass(frozen=True)
class Replay:
    """An ordered sequence of case and event snapshots from one contract fixture."""

    milestones: tuple[Milestone, ...]
    events: tuple[TimelineEvent, ...]
    loans: LoanList
    deadlines: tuple[tuple[str, datetime], ...]

    @property
    def case_id(self) -> str:
        """Return the fixture's case identifier."""
        return self.milestones[0].view.case_id

    def current(self, start: float | None, interval: float) -> Milestone:
        """Select a playback milestone without consuming events on reads."""
        index = 0 if start is None else int((monotonic() - start) / interval)
        return self.milestones[min(index, len(self.milestones) - 1)]


@dataclass
class FixtureSession:
    """Track per-browser replay start times and requests in memory."""

    role: Role = Role.REVIEWER
    started: dict[str, float] = field(default_factory=dict)
    drafts: dict[str, CaseWorkspace] = field(default_factory=dict)


@dataclass(frozen=True)
class FixtureData:
    """Load both checked-in scenarios and fake role identities."""

    allocation: Replay
    recovery: Replay
    sample: LoanRequest
    roles: dict[Role, SessionView]

    @classmethod
    def load(cls, directory: Path) -> "FixtureData":
        """Validate fixture responses using the existing v1 contracts."""
        allocation = json.loads((directory / "new_loan.json").read_text(encoding="utf-8"))
        recovery = json.loads((directory / "coordinated_recovery.json").read_text(encoding="utf-8"))
        sample = next(
            row["request"]["body"]
            for row in allocation["exchanges"]
            if row["request"]["path"] == "/api/v1/loan-requests"
        )
        roles = {
            session.roles[0]: session
            for session in map(
                SessionView.model_validate, _responses(allocation, "/api/v1/session")
            )
        }
        return cls(
            _replay(allocation),
            _replay(recovery),
            LoanRequest.model_validate(sample),
            roles,
        )


def _responses(dataset: dict[str, Any], path: str) -> list[dict[str, Any]]:
    return [
        row["response"]["body"]
        for row in dataset["exchanges"]
        if row["request"]["method"] == "GET" and urlsplit(row["request"]["path"]).path == path
    ]


def _replay(dataset: dict[str, Any]) -> Replay:
    case_id = next(
        row["response"]["body"]["case_id"]
        for row in dataset["exchanges"]
        if row["response"]["status"] == 202
    )
    path = f"/api/v1/cases/{case_id}"
    cases = tuple(map(CaseView.model_validate, _responses(dataset, path)))
    batches = tuple(map(Timeline.model_validate, _responses(dataset, f"{path}/events")))
    loans = LoanList.model_validate(_responses(dataset, f"{path}/loans")[-1])
    revision = RevisionView.model_validate(
        _responses(dataset, f"{path}/revisions/{cases[-1].current_revision_id}")[-1]
    )
    milestones: tuple[Milestone, ...]
    if cases[0].kind == "allocation":
        intake, draft, review, committed = cases
        milestones = (
            Milestone(intake, 1),
            Milestone(draft, batches[0].next_after),
            Milestone(_replanning(draft), batches[1].events[0].seq),
            Milestone(review, batches[1].next_after),
            Milestone(committed, batches[2].next_after),
        )
    else:
        original, _, operator, review, committed = cases
        intake = original.model_copy(
            update={"state": "planning", "current_revision_id": None, "next_action": None}
        )
        milestones = (
            Milestone(intake, 1),
            Milestone(original, batches[0].next_after),
            Milestone(_replanning(original), batches[1].events[0].seq),
            Milestone(operator, batches[1].next_after),
            Milestone(review, batches[2].next_after),
            Milestone(committed, batches[3].next_after),
        )
    return Replay(
        milestones,
        tuple(event for batch in batches for event in batch.events),
        loans,
        tuple((plan.event_id, plan.setup_deadline) for plan in revision.plans),
    )


def _replanning(view: CaseView) -> CaseView:
    return view.model_copy(
        update={"state": "replanning", "next_action": "Check other pickup options."}
    )


class FixtureGateway:
    """Expose synthetic case views and intake for one browser and fixture role."""

    def __init__(self, data: FixtureData, browser: FixtureSession, interval: float) -> None:
        self.data = data
        self.browser = browser
        self.interval = interval
        self.session = data.roles[browser.role]

    def list_cases(self) -> tuple[CaseView, ...]:
        """List sample cases for the selected role and locally entered requests."""
        drafts = self.browser.drafts.values() if Role.OPERATOR not in self.session.roles else ()
        return (
            *(
                replay.current(self.browser.started.get(replay.case_id), self.interval).view
                for replay in self._visible_replays()
            ),
            *(draft.case for draft in reversed(tuple(drafts))),
        )

    def workspace(self, case_id: str, after: int = 0) -> CaseWorkspace | None:
        """Start or resume a case recording and return a cursor-based event delta."""
        for replay in self._visible_replays():
            if replay.case_id == case_id:
                start = self.browser.started.setdefault(case_id, monotonic())
                milestone = replay.current(start, self.interval)
                return CaseWorkspace(
                    case=milestone.view,
                    events=tuple(
                        event for event in replay.events if after < event.seq <= milestone.through
                    ),
                    next_after=max(after, milestone.through),
                    loans=replay.loans.loans if milestone.view.state == "committed" else (),
                    deadlines=replay.deadlines,
                    scripted=True,
                )
        draft = self.browser.drafts.get(case_id)
        if draft is None or Role.OPERATOR in self.session.roles:
            return None
        return CaseWorkspace(
            draft.case,
            draft.events if after == 0 else (),
            max(after, 1),
            deadlines=draft.deadlines,
        )

    def submit_loan(self, command: LoanRequest) -> Intake:
        """Replay the exact sample or acknowledge an independent local request."""
        if Role.REQUESTER not in self.session.roles:
            raise PermissionError("Switch to the Requester fixture role to submit a loan.")
        if command == self.data.sample:
            case_id = self.data.allocation.case_id
            self.browser.started.pop(case_id, None)
        else:
            case_id = f"local-{uuid4().hex[:12]}"
            case = CaseView(
                case_id=case_id,
                kind="allocation",
                title=command.title,
                state="planning",
                current_revision_id=None,
                previous_revision_id=None,
                affected_reservation_ids=(),
                next_action="Use the live backend to plan a new request.",
                allowed_actions=(),
            )
            event = TimelineEvent(
                event_id=f"{case_id}-received",
                seq=1,
                occurred_at=datetime.now(UTC),
                run_id=None,
                actor="requester",
                kind="request_submitted",
                summary="Request received.",
                data={"case_id": case_id},
            )
            self.browser.drafts[case_id] = CaseWorkspace(
                case, (event,), 1, deadlines=((command.title, command.setup_deadline),)
            )
        return Intake(case_id=case_id, state="planning")

    def _visible_replays(self) -> tuple[Replay, ...]:
        match self.session.roles[0]:
            case Role.REQUESTER:
                return (self.data.allocation,)
            case Role.OPERATOR:
                return ()
            case _:
                return (self.data.allocation, self.data.recovery)
