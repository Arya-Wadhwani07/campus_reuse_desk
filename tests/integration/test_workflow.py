"""Exercise application authority and atomic writes against a named Firestore emulator database."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from google.cloud.firestore import Client

from campus_reuse_desk.workflow.models import (
    Actor,
    Assignment,
    AvailabilityBlock,
    Case,
    DecisionRecord,
    Event,
    Hold,
    Need,
    OperatorDecision,
    Plan,
    Policy,
    Proposal,
    Reservation,
    Resource,
    ReviewDecision,
    Role,
    Selection,
    Stop,
    Travel,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow
from campus_reuse_desk.workflow.store import Store

REQUESTER = Actor("requester-a", frozenset({Role.REQUESTER}))
OTHER_REQUESTER = Actor("requester-b", frozenset({Role.REQUESTER}))
REVIEWER = Actor("reviewer-a", frozenset({Role.REVIEWER}))
OTHER_REVIEWER = Actor("reviewer-b", frozenset({Role.REVIEWER}))
STAFF = Actor("staff-a", frozenset({Role.STAFF}))
OPERATOR = Actor("operator-a", frozenset({Role.OPERATOR}), frozenset({"engineering"}))
ASSIGNMENT = Assignment(reviewer_id=REVIEWER.actor_id, staff_ids=(STAFF.actor_id,))
SOURCES = {"campus-rules": "v1"}


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 10, hour, minute, tzinfo=UTC)


def window(hour: int, minute: int = 0) -> Window:
    start = at(hour, minute)
    return Window(start=start, end=start + timedelta(minutes=10))


class Clock:
    now = at(8)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture()
def clock() -> Clock:
    return Clock()


@pytest.fixture()
def workflow(db: Client, clock: Clock) -> Workflow:
    service = Workflow(db, clock)
    policy = Policy(
        version="v1",
        sources=SOURCES,
        travel=tuple(
            Travel(origin=origin, destination=destination, minutes=5)
            for origin in ("annex", "north", "library", "engineering")
            for destination in ("venue", "library")
            if origin != destination
        ),
    )
    service.store.atomic(lambda tx: service.store.create(tx, "policies/active", policy))
    return service


def asset(
    workflow: Workflow,
    resource_id: str,
    *,
    site: str = "annex",
    category: str = "table",
    capacity: int = 1,
    **attributes: object,
) -> Resource:
    resource = Resource.model_validate(
        {
            "resource_id": resource_id,
            "kind": "equipment",
            "category": category,
            "department": "facilities",
            "site": site,
            "capacity": capacity,
            "handoff_minutes": 2,
            **attributes,
        }
    )
    workflow.store.atomic(
        lambda tx: workflow.store.create(tx, f"resources/{resource_id}", resource)
    )
    return resource


def slot(workflow: Workflow, slot_id: str, which: Window) -> Resource:
    return asset(workflow, slot_id, kind="pickup", category="pickup", slot=which)


def event(event_id: str, *, chairs: bool = False, connector: str | None = None) -> Event:
    need = Need(
        need_id="kit", category="table", quantity=1, capabilities=(connector,) if connector else ()
    )
    needs = (need, Need(need_id="chair", category="chair", quantity=1)) if chairs else (need,)
    return Event(
        event_id=event_id,
        venue="venue",
        loan=Window(start=at(10), end=at(11)),
        setup_deadline=at(10),
        setup_minutes=5,
        needs=needs,
    )


def stop(
    resource_id: str,
    *,
    site: str = "annex",
    when: Window | None = None,
    slot_id: str | None = None,
    need: str = "kit",
    confirmation_id: str | None = None,
) -> Stop:
    return Stop(
        site=site,
        window=when if when is not None else window(9),
        slot_id=slot_id,
        selections=(
            Selection(
                resource_id=resource_id, quantity=1, need_id=need, confirmation_id=confirmation_id
            ),
        ),
    )


def proposal(*plans: Plan) -> Proposal:
    return Proposal(plans=plans, cited_sources=SOURCES)


def draft(workflow: Workflow, identifier: str, pickup: Stop) -> tuple[Case, ReviewDecision]:
    case = workflow.submit(REQUESTER, "Equipment request", event(identifier), ASSIGNMENT)
    revision = workflow.propose(
        workflow.start_run(case.case_id), proposal(Plan(event_id=identifier, stops=(pickup,)))
    )
    return case, ReviewDecision(
        revision_id=revision.revision_id, decision_id=uuid4().hex, decision="approve"
    )


def book(
    workflow: Workflow, event_input: Event, stops: tuple[Stop, ...]
) -> tuple[Case, Reservation]:
    case = workflow.submit(REQUESTER, "Equipment request", event_input, ASSIGNMENT)
    revision = workflow.propose(
        workflow.start_run(case.case_id), proposal(Plan(event_id=event_input.event_id, stops=stops))
    )
    command = ReviewDecision(
        revision_id=revision.revision_id, decision_id=uuid4().hex, decision="approve"
    )
    result = workflow.review(REVIEWER, case.case_id, command)
    assert result.receipt is not None
    reservation = workflow.store.require(f"reservations/{result.receipt.loan_ids[0]}", Reservation)
    return case, reservation


def reservations(db: Client) -> dict[str, object]:
    return {row.id: row.to_dict() for row in db.collection("reservations").stream()}


def test_review_survives_new_service_and_only_assigned_reviewer_commits(
    workflow: Workflow,
    db: Client,
    clock: Clock,
) -> None:
    asset(workflow, "table")
    slot(workflow, "slot", window(9))
    case, decision = draft(workflow, "event-a", stop("table", slot_id="slot"))
    assert reservations(db) == {}
    assert list(db.collection_group("holds").stream()) == []
    resumed = Workflow(db, clock)
    pending = resumed.case(REQUESTER, case.case_id)
    assert pending.state == "awaiting_review"
    assert pending.active_run_id is None
    assert (
        resumed.revision(REVIEWER, case.case_id, decision.revision_id).revision_id
        == decision.revision_id
    )
    for stranger in (OTHER_REQUESTER, OTHER_REVIEWER, OPERATOR):
        with pytest.raises(WorkflowError) as failure:
            resumed.events(stranger, case.case_id)
        assert failure.value.status == 404
    for actor, status in ((REQUESTER, 403), (OPERATOR, 403), (OTHER_REVIEWER, 404)):
        with pytest.raises(WorkflowError) as failure:
            resumed.review(actor, case.case_id, decision)
        assert failure.value.status == status
    assert reservations(db) == {}

    result = resumed.review(REVIEWER, case.case_id, decision)
    assert result.outcome == "committed" and result.receipt is not None
    assert resumed.review(REVIEWER, case.case_id, decision) == result
    booking = resumed.store.require(f"reservations/{result.receipt.loan_ids[0]}", Reservation)
    assert booking.revision_id == decision.revision_id
    assert {use.resource_id for use in booking.uses} == {"table", "slot"}
    assert len(list(db.collection_group("holds").stream())) == 2
    assert (
        resumed.store.require(f"review_decisions/{decision.decision_id}", DecisionRecord).result
        == result
    )
    with pytest.raises(WorkflowError) as mismatch:
        resumed.review(REVIEWER, case.case_id, decision.model_copy(update={"decision": "reject"}))
    assert mismatch.value.conflict.code == "DECISION_ID_CONFLICT"
    events = resumed.events(STAFF, case.case_id, after=2)
    assert [entry.kind for entry in events] == [
        "proposal_ready",
        "review_recorded",
        "loan_committed",
    ]
    assert [entry.seq for entry in events] == [3, 4, 5]


def test_rejection_leaves_bookings_empty(workflow: Workflow, db: Client) -> None:
    asset(workflow, "table")
    case, decision = draft(workflow, "event-a", stop("table"))
    rejected = decision.model_copy(update={"decision": "reject", "reason": "Venue changed"})
    result = workflow.review(REVIEWER, case.case_id, rejected)
    assert result.outcome == "rejected"
    assert workflow.review(REVIEWER, case.case_id, rejected) == result
    assert reservations(db) == {}
    assert workflow.case(REVIEWER, case.case_id).state == "rejected"


def test_new_process_resumes_pending_review(workflow: Workflow, db: Client, clock: Clock) -> None:
    asset(workflow, "table")
    case, decision = draft(workflow, "event-a", stop("table"))
    assert reservations(db) == {}
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from datetime import datetime
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client
from campus_reuse_desk.workflow.models import Actor, ReviewDecision, Role
from campus_reuse_desk.workflow.service import Workflow

project, case_id, revision_id, decision_id, now = sys.argv[1:]
client = Client(project=project, database="checkpoint-tests", credentials=AnonymousCredentials())
workflow = Workflow(client, lambda: datetime.fromisoformat(now))
reviewer = Actor("reviewer-a", frozenset({Role.REVIEWER}))
assert workflow.case(reviewer, case_id).state == "awaiting_review"
assert workflow.revision(reviewer, case_id, revision_id).revision_id == revision_id
decision = ReviewDecision(revision_id=revision_id, decision_id=decision_id, decision="approve")
assert workflow.review(reviewer, case_id, decision).receipt is not None
client.close()
""",
            db.project,
            case.case_id,
            decision.revision_id,
            decision.decision_id,
            clock.now.isoformat(),
        ],
        check=True,
        timeout=15,
    )
    assert len(reservations(db)) == 1
    assert workflow.review(REVIEWER, case.case_id, decision).receipt is not None


def test_planning_run_is_bound_to_a_case_and_expires(workflow: Workflow, clock: Clock) -> None:
    asset(workflow, "table")
    first = workflow.submit(REQUESTER, "First", event("event-a"), ASSIGNMENT)
    second = workflow.submit(OTHER_REQUESTER, "Second", event("event-b"), ASSIGNMENT)
    old_run = workflow.start_run(first.case_id)
    forged = old_run.model_copy(update={"case_id": second.case_id})
    candidate = proposal(Plan(event_id="event-b", stops=(stop("table"),)))
    with pytest.raises(WorkflowError) as blocked:
        workflow.propose(forged, candidate)
    assert blocked.value.conflict.code == "RUN_INACTIVE"
    clock.now += timedelta(minutes=5)
    new_run = workflow.start_run(first.case_id)
    with pytest.raises(WorkflowError) as expired:
        workflow.propose(old_run, proposal(Plan(event_id="event-a", stops=(stop("table"),))))
    assert expired.value.conflict.code == "RUN_INACTIVE"
    assert workflow.propose(new_run, proposal(Plan(event_id="event-a", stops=(stop("table"),))))


def test_operator_is_scoped_and_confirmation_expires_before_final_approval(
    workflow: Workflow,
    db: Client,
    clock: Clock,
) -> None:
    asset(
        workflow,
        "owned-display",
        site="engineering",
        department="engineering",
        operator_id=OPERATOR.actor_id,
        capabilities=("usb-c",),
    )
    asset(
        workflow,
        "another-display",
        site="engineering",
        department="engineering",
        operator_id=OPERATOR.actor_id,
        capabilities=("usb-c",),
    )
    event_input = event("event-a", connector="usb-c")
    case = workflow.submit(REQUESTER, "Equipment request", event_input, ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    with pytest.raises(WorkflowError) as missing:
        workflow.propose(
            run,
            proposal(
                Plan(
                    event_id=event_input.event_id,
                    stops=(stop("owned-display", site="engineering"),),
                )
            ),
        )
    assert missing.value.conflict.code == "OPERATOR_CONFIRMATION_REQUIRED"
    req = workflow.request_operator(run, event_input.event_id, "owned-display", window(9))
    assert workflow.case(REVIEWER, case.case_id).state == "awaiting_operator"
    command = OperatorDecision(
        decision="confirm", asset_id=req.asset_id, window_start=req.window.start
    )
    wrong_department = Actor(OPERATOR.actor_id, OPERATOR.roles, frozenset({"media"}))
    wrong_assignment = Actor("another-operator", OPERATOR.roles, OPERATOR.departments)
    for actor in (wrong_department, wrong_assignment):
        with pytest.raises(WorkflowError) as failure:
            workflow.decide_operator(actor, req.request_id, command)
        assert failure.value.status == 404
    wrong_commands = (
        command.model_copy(update={"asset_id": "table"}),
        command.model_copy(update={"window_start": at(9, 1)}),
    )
    for wrong in wrong_commands:
        with pytest.raises(WorkflowError) as mismatch:
            workflow.decide_operator(OPERATOR, req.request_id, wrong)
        assert mismatch.value.conflict.code == "OPERATOR_REQUEST_CHANGED"
    confirmed = workflow.decide_operator(OPERATOR, req.request_id, command)
    assert confirmed.state == "confirmed" and confirmed.confirmation_id is not None
    assert reservations(db) == {}
    resumed = workflow.start_run(case.case_id)
    for invalid_stop in (
        stop("another-display", site="engineering", confirmation_id=confirmed.confirmation_id),
        stop(
            "owned-display",
            site="engineering",
            when=window(9, 1),
            confirmation_id=confirmed.confirmation_id,
        ),
    ):
        with pytest.raises(WorkflowError) as mismatch:
            workflow.propose(
                resumed, proposal(Plan(event_id=event_input.event_id, stops=(invalid_stop,)))
            )
        assert mismatch.value.conflict.code == "OPERATOR_CONFIRMATION_REQUIRED"
    valid_stop = stop(
        "owned-display", site="engineering", confirmation_id=confirmed.confirmation_id
    )
    revision = workflow.propose(
        resumed, proposal(Plan(event_id=event_input.event_id, stops=(valid_stop,)))
    )
    clock.now = req.expires_at
    review = ReviewDecision(
        revision_id=revision.revision_id, decision_id="expired", decision="approve"
    )
    result = workflow.review(REVIEWER, case.case_id, review)
    assert result.conflict and result.conflict.code == "OPERATOR_CONFIRMATION_REQUIRED"
    assert workflow.case(REVIEWER, case.case_id).state == "replanning"
    assert reservations(db) == {}


def test_stale_capacity_requires_a_new_exact_revision(workflow: Workflow, db: Client) -> None:
    asset(workflow, "table")
    asset(workflow, "spare")
    case, decision = draft(workflow, "event-a", stop("table"))
    book(workflow, event("event-b"), (stop("table"),))
    before = reservations(db)
    blocked = workflow.review(REVIEWER, case.case_id, decision)
    assert blocked.conflict and blocked.conflict.code == "CAPACITY_EXCEEDED"
    assert blocked.conflict.resource_ids == ("table",)
    assert reservations(db) == before
    assert workflow.review(REVIEWER, case.case_id, decision) == blocked
    run = workflow.start_run(case.case_id)
    next_revision = workflow.propose(
        run, proposal(Plan(event_id="event-a", stops=(stop("spare"),)))
    )
    assert next_revision.previous_revision_id == decision.revision_id
    old = workflow.review(
        REVIEWER, case.case_id, decision.model_copy(update={"decision_id": "old-retry"})
    )
    assert old.conflict and old.conflict.code == "STALE_REVISION"
    assert workflow.case(REVIEWER, case.case_id).state == "awaiting_review"
    assert reservations(db) == before
    new_review = ReviewDecision(
        revision_id=next_revision.revision_id, decision_id="fresh", decision="approve"
    )
    outcome = workflow.review(REVIEWER, case.case_id, new_review)
    assert outcome.receipt is not None
    assert set(reservations(db)) == {*before, *outcome.receipt.loan_ids}


def test_policy_and_inventory_versions_are_rechecked(workflow: Workflow, db: Client) -> None:
    table = asset(workflow, "table")
    case, decision = draft(workflow, "event-a", stop("table"))
    workflow.store.atomic(
        lambda tx: workflow.store.set(
            tx,
            "resources/table",
            table.model_copy(update={"version": 2}),
        )
    )
    stale = workflow.review(REVIEWER, case.case_id, decision)
    assert stale.conflict and stale.conflict.code == "RESOURCE_CHANGED"
    run = workflow.start_run(case.case_id)
    revision = workflow.propose(run, proposal(Plan(event_id="event-a", stops=(stop("table"),))))
    policy = workflow.store.require("policies/active", Policy)
    workflow.store.atomic(
        lambda tx: workflow.store.set(
            tx,
            "policies/active",
            policy.model_copy(update={"version": "v2"}),
        )
    )
    stale = workflow.review(
        REVIEWER,
        case.case_id,
        ReviewDecision(revision_id=revision.revision_id, decision_id="policy", decision="approve"),
    )
    assert stale.conflict and stale.conflict.code == "POLICY_CHANGED"
    assert reservations(db) == {}


def test_recovery_aggregates_equipment_and_pickup_capacity_and_preserves_unaffected_lines(
    workflow: Workflow,
    db: Client,
) -> None:
    asset(workflow, "north-tables", site="north", capacity=2)
    asset(workflow, "chairs", site="library", category="chair", capacity=2)
    asset(workflow, "spare-a", slot_required=True)
    asset(workflow, "spare-b", slot_required=True)
    asset(workflow, "unrelated")
    slot(workflow, "annex-slot-a", window(9))
    slot(workflow, "annex-slot-b", window(9, 12))
    chair_stop = stop("chairs", site="library", when=window(9, 30), need="chair")
    original_pickup = stop("north-tables", site="north")
    _, first = book(workflow, event("event-a", chairs=True), (original_pickup, chair_stop))
    _, second = book(workflow, event("event-b", chairs=True), (original_pickup, chair_stop))
    _, unrelated = book(workflow, event("unrelated"), (stop("unrelated"),))
    unaffected_hold_path = f"resources/chairs/holds/{first.reservation_id}"
    unaffected_before = workflow.store.require(unaffected_hold_path, Hold)
    recovery = workflow.report_disruption(
        STAFF,
        AvailabilityBlock(
            kind="site_closure",
            target_id="north",
            effective_at=at(8, 30),
            reason="Storage cage closed",
        ),
        ASSIGNMENT,
    )
    assert {target.reservation_id for target in recovery.targets} == {
        first.reservation_id,
        second.reservation_id,
    }
    run = workflow.start_run(recovery.case_id)
    with pytest.raises(WorkflowError) as outside:
        workflow.affected_reservation(run, unrelated.reservation_id)
    assert outside.value.status == 404
    with pytest.raises(WorkflowError) as privacy:
        workflow.case(REQUESTER, recovery.case_id)
    assert privacy.value.status == 404
    blocked_first = workflow.affected_reservation(run, first.reservation_id)
    assert {use.resource_id for use in blocked_first.uses if use.blocked} == {"north-tables"}
    assert (
        workflow.store.require(f"reservations/{unrelated.reservation_id}", Reservation) == unrelated
    )

    plan_a = Plan(
        event_id="event-a",
        reservation_id=first.reservation_id,
        stops=(stop("spare-a", slot_id="annex-slot-a"), chair_stop),
    )
    plan_b = Plan(
        event_id="event-b",
        reservation_id=second.reservation_id,
        stops=(stop("spare-a", slot_id="annex-slot-b", when=window(9, 12)), chair_stop),
    )
    with pytest.raises(WorkflowError) as aggregate_assets:
        workflow.propose(run, proposal(plan_a, plan_b))
    assert aggregate_assets.value.conflict.resource_ids == ("spare-a",)
    plan_b = plan_b.model_copy(
        update={"stops": (stop("spare-b", slot_id="annex-slot-a"), chair_stop)}
    )
    with pytest.raises(WorkflowError) as aggregate_slots:
        workflow.propose(run, proposal(plan_a, plan_b))
    assert aggregate_slots.value.conflict.resource_ids == ("annex-slot-a",)

    b_stop = stop("spare-b", slot_id="annex-slot-b", when=window(9, 12))
    plan_b = plan_b.model_copy(update={"stops": (b_stop, chair_stop)})
    revised_a = plan_a.model_copy(
        update={"stops": (plan_a.stops[0], chair_stop.model_copy(update={"window": window(9, 31)}))}
    )
    with pytest.raises(WorkflowError) as retained:
        workflow.propose(run, proposal(revised_a, plan_b))
    assert retained.value.conflict.code == "UNAFFECTED_BOOKING_CHANGED"
    revision = workflow.propose(run, proposal(plan_a, plan_b))
    before = reservations(db)
    assert workflow.case(REVIEWER, recovery.case_id).state == "awaiting_review"
    review = ReviewDecision(
        revision_id=revision.revision_id, decision_id="recovery", decision="approve"
    )
    outcome = workflow.review(REVIEWER, recovery.case_id, review)
    assert outcome.receipt and set(outcome.receipt.loan_ids) == {
        first.reservation_id,
        second.reservation_id,
    }
    assert workflow.review(REVIEWER, recovery.case_id, review) == outcome
    assert workflow.store.require(unaffected_hold_path, Hold) == unaffected_before
    assert (
        workflow.store.require(f"reservations/{first.reservation_id}", Reservation).version
        == first.version + 2
    )
    assert reservations(db)[unrelated.reservation_id] == before[unrelated.reservation_id]
    assert list(db.collection("resources/north-tables/holds").stream()) == []


def test_transaction_failure_rolls_back_queued_bookings(
    workflow: Workflow,
    db: Client,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asset(workflow, "table")
    case, decision = draft(workflow, "event-a", stop("table"))
    checkpoint = workflow.events(REVIEWER, case.case_id)
    original_create = Store.create

    def fail_after_queued_booking(
        store: Store, transaction: object, path: str, record: object
    ) -> None:
        if path.startswith("review_decisions/"):
            raise RuntimeError("injected fault before final decision write")
        original_create(store, transaction, path, record)

    with monkeypatch.context() as patch:
        patch.setattr(Store, "create", fail_after_queued_booking)
        with pytest.raises(RuntimeError, match="injected fault"):
            workflow.review(REVIEWER, case.case_id, decision)
    assert reservations(db) == {}
    assert list(db.collection_group("holds").stream()) == []
    assert workflow.events(REVIEWER, case.case_id) == checkpoint
    assert workflow.case(REVIEWER, case.case_id).state == "awaiting_review"
    assert workflow.review(REVIEWER, case.case_id, decision).outcome == "committed"


@pytest.mark.parametrize("same_decision", [False, True], ids=["competing-cases", "matching-replay"])
def test_concurrent_approvals_write_one_booking(
    workflow: Workflow,
    db: Client,
    same_decision: bool,
) -> None:
    asset(workflow, "table")
    first = draft(workflow, "event-a", stop("table"))
    second = first if same_decision else draft(workflow, "event-b", stop("table"))
    barrier = Barrier(2)

    def approve(item: tuple[Case, ReviewDecision]):
        barrier.wait(timeout=10)
        return workflow.review(REVIEWER, item[0].case_id, item[1])

    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(approve, item) for item in (first, second)]
        outcomes = [task.result(timeout=70) for task in tasks]
    if same_decision:
        assert outcomes[0] == outcomes[1] and outcomes[0].receipt is not None
        assert len(list(db.collection("review_decisions").stream())) == 1
    else:
        assert sorted(result.outcome for result in outcomes) == ["blocked", "committed"]
    assert len(reservations(db)) == 1
    assert len(list(db.collection_group("holds").stream())) == 1


def test_unanswered_operator_request_releases_case_without_booking(
    workflow: Workflow,
    db: Client,
    clock: Clock,
) -> None:
    asset(
        workflow,
        "display",
        site="engineering",
        department="engineering",
        operator_id=OPERATOR.actor_id,
    )
    case = workflow.submit(REQUESTER, "Equipment request", event("event-a"), ASSIGNMENT)
    request = workflow.request_operator(
        workflow.start_run(case.case_id), "event-a", "display", window(9)
    )
    assert not workflow.expire_operator(request.request_id)
    clock.now = request.expires_at
    assert workflow.expire_operator(request.request_id)
    assert not workflow.expire_operator(request.request_id)
    assert workflow.operator_request(OPERATOR, request.request_id).state == "expired"
    assert workflow.case(REVIEWER, case.case_id).state == "replanning"
    assert reservations(db) == {}


def test_authoritative_compatibility_and_route_rules(workflow: Workflow, db: Client) -> None:
    asset(workflow, "wrong-display", capabilities=("hdmi",))
    asset(workflow, "right-display", capabilities=("usb-c",), requires_prior=("cart",))
    asset(workflow, "cart", kind="transport", category="cart")
    case = workflow.submit(
        REQUESTER, "Equipment request", event("event-a", connector="usb-c"), ASSIGNMENT
    )
    run = workflow.start_run(case.case_id)
    cart = Stop(
        site="annex", window=window(9), selections=(Selection(resource_id="cart", quantity=1),)
    )
    checks = (
        ((stop("wrong-display"),), "INCOMPATIBLE_EQUIPMENT"),
        ((stop("right-display"),), "PICKUP_PRECEDENCE"),
        ((cart, stop("right-display", when=window(9, 1))), "ROUTE_TIMING"),
        ((cart, stop("right-display", when=window(9, 49))), "SETUP_DEADLINE"),
    )
    for stops, code in checks:
        with pytest.raises(WorkflowError) as error:
            workflow.propose(run, proposal(Plan(event_id="event-a", stops=stops)))
        assert error.value.conflict.code == code
    ready_at_deadline = Plan(
        event_id="event-a", stops=(cart, stop("right-display", when=window(9, 48)))
    )
    revision = workflow.propose(run, proposal(ready_at_deadline))
    assert reservations(db) == {}
    approval = ReviewDecision(
        revision_id=revision.revision_id, decision_id="exact-deadline", decision="approve"
    )
    assert workflow.review(REVIEWER, case.case_id, approval).outcome == "committed"


def test_existing_reservation_change_prevents_recovery_commit(
    workflow: Workflow,
    db: Client,
) -> None:
    asset(workflow, "old-table", site="north")
    asset(workflow, "spare")
    asset(workflow, "chairs", site="library", category="chair")
    chairs = stop("chairs", site="library", when=window(9, 30), need="chair")
    _, booked = book(
        workflow, event("event-a", chairs=True), (stop("old-table", site="north"), chairs)
    )
    closure = AvailabilityBlock(
        kind="site_closure", target_id="north", effective_at=at(8, 30), reason="Closed"
    )
    case = workflow.report_disruption(STAFF, closure, ASSIGNMENT)
    revision = workflow.propose(
        workflow.start_run(case.case_id),
        proposal(
            Plan(
                event_id="event-a",
                reservation_id=booked.reservation_id,
                stops=(stop("spare"), chairs),
            )
        ),
    )
    # A second authorized disruption changes the booked reservation after the first review opened.
    workflow.report_disruption(
        STAFF,
        AvailabilityBlock(
            kind="asset_unavailable", target_id="chairs", effective_at=at(8, 40), reason="Damaged"
        ),
        ASSIGNMENT,
    )
    before = reservations(db)
    review = ReviewDecision(
        revision_id=revision.revision_id, decision_id="outdated-booking", decision="approve"
    )
    result = workflow.review(REVIEWER, case.case_id, review)
    assert result.conflict and result.conflict.code == "RESERVATION_CHANGED"
    assert reservations(db) == before
    assert workflow.case(REVIEWER, case.case_id).state == "replanning"


def test_back_to_back_reservations_can_share_one_asset(workflow: Workflow, db: Client) -> None:
    asset(workflow, "table")
    _, early = book(workflow, event("early"), (stop("table"),))
    late_event = event("late").model_copy(
        update={
            "loan": Window(start=at(11, 30), end=at(12)),
            "setup_deadline": at(11, 30),
        }
    )
    _, late = book(workflow, late_event, (stop("table", when=window(11)),))
    assert early.uses[0].window.end == late.uses[0].window.start
    assert len(reservations(db)) == 2


def test_partial_review_requires_dual_permission_and_lists_shortfalls(
    workflow: Workflow,
    db: Client,
) -> None:
    asset(workflow, "table")
    request = event("event-a", chairs=True).model_copy(update={"allow_partial": True})
    case = workflow.submit(REQUESTER, "Equipment request", request, ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    proposed = proposal(Plan(event_id="event-a", stops=(stop("table"),)))
    with pytest.raises(WorkflowError) as blocked:
        workflow.propose(run, proposed)
    assert blocked.value.conflict.code == "INCOMPLETE_BUNDLE"
    original = workflow.store.require("policies/active", Policy)
    workflow.store.atomic(
        lambda tx: workflow.store.set(
            tx,
            "policies/active",
            original.model_copy(update={"version": "v2", "allow_partial": True}),
        )
    )
    revision = workflow.propose(run, proposed)
    assert [(gap.need_id, gap.missing_quantity) for gap in revision.shortfalls] == [("chair", 1)]
    assert reservations(db) == {}


# Regression guards added Dec 9 after a mutation run showed these checks had no test.
# Each test pairs the refused input with a passing control that differs in one value.


def _preview_error(workflow: Workflow, case: Case, pickup: Stop) -> str | None:
    run = workflow.start_run(case.case_id)
    plan = Plan(event_id=case.targets[0].event.event_id, stops=(pickup,))
    try:
        workflow.preview(run, proposal(plan))
    except WorkflowError as error:
        return error.conflict.code
    finally:
        workflow.finish_run(run, "regression_preview")
    return None


def test_handoff_longer_than_its_pickup_window_is_refused(workflow: Workflow) -> None:
    asset(workflow, "quick-table")
    asset(workflow, "slow-table", handoff_minutes=15)
    quick = workflow.submit(REQUESTER, "Quick handoff", event("event-quick"), ASSIGNMENT)
    slow = workflow.submit(REQUESTER, "Slow handoff", event("event-slow"), ASSIGNMENT)
    assert _preview_error(workflow, quick, stop("quick-table")) is None
    assert _preview_error(workflow, slow, stop("slow-table")) == "ROUTE_TIMING"


def test_selection_above_the_requested_quantity_is_refused(workflow: Workflow) -> None:
    asset(workflow, "table-pair", capacity=2)
    exact = workflow.submit(REQUESTER, "Exact quantity", event("event-exact"), ASSIGNMENT)
    excess = workflow.submit(REQUESTER, "Excess quantity", event("event-excess"), ASSIGNMENT)

    def pickup(quantity: int) -> Stop:
        selection = Selection(resource_id="table-pair", quantity=quantity, need_id="kit")
        return Stop(site="annex", window=window(9), selections=(selection,))

    assert _preview_error(workflow, exact, pickup(1)) is None
    assert _preview_error(workflow, excess, pickup(2)) == "EXCESS_QUANTITY"


def test_pickup_that_has_already_started_is_refused(workflow: Workflow, clock: Clock) -> None:
    asset(workflow, "table")
    timely = workflow.submit(REQUESTER, "Timely planning", event("event-timely"), ASSIGNMENT)
    late = workflow.submit(REQUESTER, "Late planning", event("event-late"), ASSIGNMENT)
    assert _preview_error(workflow, timely, stop("table")) is None
    clock.now = at(9, 1)
    assert _preview_error(workflow, late, stop("table")) == "PICKUP_PASSED"


def test_operator_confirmation_after_expiry_records_expired(
    workflow: Workflow, db: Client, clock: Clock
) -> None:
    asset(
        workflow,
        "owned-display",
        site="engineering",
        department="engineering",
        operator_id=OPERATOR.actor_id,
        capabilities=("usb-c",),
    )
    event_input = event("event-expiry", connector="usb-c")
    case = workflow.submit(REQUESTER, "Equipment request", event_input, ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    req = workflow.request_operator(run, event_input.event_id, "owned-display", window(9))
    command = OperatorDecision(
        decision="confirm", asset_id=req.asset_id, window_start=req.window.start
    )
    clock.now = req.expires_at
    with pytest.raises(WorkflowError) as late:
        workflow.decide_operator(OPERATOR, req.request_id, command)
    assert late.value.conflict.code == "OPERATOR_REQUEST_EXPIRED"
    stored = db.document(f"operator_requests/{req.request_id}").get().to_dict()
    assert stored is not None and stored["state"] == "expired"
    assert list(db.collection("confirmations").stream()) == []
