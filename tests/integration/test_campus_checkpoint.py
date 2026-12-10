"""Prove the checkpoint against the versioned synthetic campus and local Firestore."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest
from google.cloud.firestore import Client

from campus_reuse_desk.adapters.availability import DepartmentAdapters, StockQuery
from campus_reuse_desk.adapters.seed import Campus, seed_evaluation
from campus_reuse_desk.contracts.policy import SearchQuery
from campus_reuse_desk.retrieval.policy_index import Corpus, PolicyIndex
from campus_reuse_desk.workflow.models import (
    Actor,
    Assignment,
    AvailabilityBlock,
    Case,
    Event,
    Need,
    OperatorDecision,
    Plan,
    PlanningRun,
    Proposal,
    Reservation,
    ReviewDecision,
    Role,
    Selection,
    Stop,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow

BRANCH_DATA = Path("fixtures/campus/v1")
LOCAL = timezone(timedelta(hours=-8))
REQUESTER = Actor("club-requester", frozenset({Role.REQUESTER}))
STAFF = Actor("campus-staff", frozenset({Role.STAFF}))
REVIEWER = Actor("campus-reviewer", frozenset({Role.REVIEWER}))
OPERATOR = Actor("operator-engineering", frozenset({Role.OPERATOR}), frozenset({"engineering-av"}))
ASSIGNMENT = Assignment(reviewer_id=REVIEWER.actor_id, staff_ids=(STAFF.actor_id,))
ALLOC_CITES = ("ev-elig", "ev-dock", "ev-fac-cart", "ev-media-pickup", "ev-av-bundle")
RECOVERY_CITES = (*ALLOC_CITES, "ev-priority")


def at(value: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-09T{value}:00-08:00")


def window(start: str, end: str) -> Window:
    return Window(start=at(start), end=at(end))


@dataclass
class Clock:
    now: datetime

    def __call__(self) -> datetime:
        return self.now


@dataclass(frozen=True)
class LocalCampus:
    campus: Campus
    index: PolicyIndex
    workflow: Workflow
    adapters: DepartmentAdapters
    clock: Clock

    def proposal(self, *plans: Plan, cites: tuple[str, ...]) -> Proposal:
        return Proposal(
            plans=plans, citations=tuple(self.campus.policy.evidence[key] for key in cites)
        )


@pytest.fixture()
def local(db: Client) -> Iterator[LocalCampus]:
    corpus = Corpus.load(Path("policies/documents-v1.json"))
    campus = Campus.load(BRANCH_DATA / "campus.json", corpus)
    seed_evaluation(db, campus)
    clock = Clock(at("06:00"))
    service = Workflow(db, clock)
    index = PolicyIndex(corpus)
    try:
        yield LocalCampus(
            campus, index, service, DepartmentAdapters(service, campus.directory), clock
        )
    finally:
        index.close()


def request_event(
    event_id: str,
    *,
    start: str = "09:00",
    deadline: str = "11:00",
    venue: str = "venue-student-center",
    source: str = "hdmi",
    compact: bool = False,
    chairs: bool = False,
    allow_partial: bool = False,
) -> Event:
    needs = [
        Need(
            need_id="tables",
            category="tables",
            quantity=4,
            capabilities=("compact",) if compact else (),
        ),
        Need(
            need_id="av",
            category="presentation_kit",
            quantity=1,
            source_connector=source,
            capabilities=("small-room",),
            alternatives=("portable-display",),
        ),
    ]
    if chairs:
        needs.append(Need(need_id="chairs", category="chairs", quantity=8))
    return Event(
        event_id=event_id,
        venue=venue,
        loan=window(start, "16:00"),
        setup_deadline=at(deadline),
        setup_minutes=10,
        needs=tuple(needs),
        allow_partial=allow_partial,
    )


def stock(local: LocalCampus, identifier: str) -> Window:
    match = next(row for row in local.campus.resources if row.resource_id == identifier)
    assert match.slot is not None
    return match.slot


def use(
    resource_id: str, need: str | None = None, quantity: int = 1, confirmation: str | None = None
) -> Selection:
    return Selection(
        resource_id=resource_id, need_id=need, quantity=quantity, confirmation_id=confirmation
    )


def pickup(local: LocalCampus, site: str, slot: str, *selections: Selection) -> Stop:
    return Stop(site=site, slot_id=slot, window=stock(local, slot), selections=selections)


def approve(local: LocalCampus, case: Case, plan: Plan, cites: tuple[str, ...]) -> Reservation:
    workflow = local.workflow
    revision = workflow.propose(workflow.start_run(case.case_id), local.proposal(plan, cites=cites))
    review = ReviewDecision(
        revision_id=revision.revision_id, decision_id=uuid4().hex, decision="approve"
    )
    outcome = workflow.review(REVIEWER, case.case_id, review)
    assert outcome.receipt is not None
    return workflow.store.require("reservations/" + outcome.receipt.loan_ids[0], Reservation)


def new_loan(local: LocalCampus, slot: str) -> Plan:
    return Plan(
        event_id="event-club",
        stops=(
            pickup(local, "operations-dock", "dock-0900", use("cart-01")),
            pickup(local, "athletics-annex", slot, use("table-standard-pool", "tables", 4)),
            pickup(
                local,
                "library-media-desk",
                "media-1010",
                use("projector-hdmi-01", "av"),
                use("screen-01", "av"),
                use("hdmi-cable-01", "av"),
            ),
        ),
    )


def expect_error(code: str, operation):
    with pytest.raises(WorkflowError) as caught:
        operation()
    assert caught.value.conflict.code == code
    return caught.value.conflict


def test_department_routes_availability_and_unavailable_channel(
    local: LocalCampus, monkeypatch
) -> None:
    workflow = local.workflow
    case = workflow.submit(REQUESTER, "Campus event", request_event("event-club"), ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    fixture = (
        (local.adapters.inventory, "facilities", "athletics-annex", "inventory_api", "available"),
        (
            local.adapters.media_portal,
            "media-services",
            "library-media-desk",
            "media_portal",
            "available",
        ),
        (
            local.adapters.logistics_portal,
            "event-logistics",
            "operations-dock",
            "logistics_portal",
            "available",
        ),
        (
            local.adapters.engineering,
            "engineering-av",
            "engineering-lab",
            "operator_queue",
            "pending",
        ),
    )
    for adapter, dept, site, channel, status in fixture:
        query = StockQuery(
            department=dept, site_id=site, event_id="event-club", pickup=window("08:30", "11:45")
        )
        stock_result = adapter(run, query)
        assert (
            stock_result.department,
            stock_result.site_id,
            stock_result.channel,
            stock_result.status,
        ) == (
            dept,
            site,
            channel,
            status,
        )
        assert stock_result.offers and stock_result.source_version == "1"
        if channel == "operator_queue":
            assert (
                next(
                    o for o in stock_result.offers if o.category == "portable-display"
                ).available_quantity
                is None
            )
        if channel == "inventory_api":
            quantities = {
                offer.resource_id: offer.available_quantity for offer in stock_result.offers
            }
            assert quantities["retired-table"] == 0 and quantities["annex-closed"] == 0
            expect_error("WRONG_CHANNEL", partial(local.adapters.media_portal, run, query))
        expect_error(
            "NOT_FOUND", partial(adapter, run, query.model_copy(update={"event_id": "unrelated"}))
        )

        def unavailable(*args, **kwargs):
            raise WorkflowError(503, "STORE_UNAVAILABLE", "Synthetic department failure.")

        with monkeypatch.context() as patch:
            patch.setattr(workflow, "read_for_run", unavailable)
            unavailable_result = adapter(run, query)
            assert (
                unavailable_result.status == "temporarily_unavailable"
                and not unavailable_result.offers
            )


@pytest.mark.parametrize("limit", [1, 4])
def test_policy_search_budget_and_scope_are_durable(local: LocalCampus, limit: int) -> None:
    workflow = Workflow(
        local.workflow.store.client, local.workflow.clock, policy_search_limit=limit
    )
    case = workflow.submit(REQUESTER, "Lookup", request_event("event-club"), ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    query = SearchQuery(query="campus loan eligibility for a club event", limit=1)
    for _ in range(limit):
        assert workflow.search_policy(run, query, local.index.search)[0].evidence_id == "ev-elig"
    resumed = Workflow(workflow.store.client, workflow.clock, policy_search_limit=limit)
    expect_error(
        "SEARCH_BUDGET_EXHAUSTED", lambda: resumed.search_policy(run, query, local.index.search)
    )
    searches = [
        row for row in workflow.events(REVIEWER, case.case_id) if row.kind == "retrieval_completed"
    ]
    assert len(searches) == limit and {row.run_id for row in searches} == {run.run_id}
    assert all(
        row.data == {"query": query.query, "evidence_ids": ["ev-elig"], "missing_rule": None}
        for row in searches
    )


def test_new_loan_rereads_citations_and_recovers_from_loading_conflict(local: LocalCampus) -> None:
    expected = json.loads((BRANCH_DATA / "expectations.json").read_bytes())["new_loan"]
    workflow = local.workflow
    case = workflow.submit(REQUESTER, "Robotics club", request_event("event-club"), ASSIGNMENT)
    run = workflow.start_run(case.case_id)
    first = workflow.search_policy(
        run, SearchQuery(query=expected["policy_queries"][0], limit=1), local.index.search
    )
    assert first[0].evidence_id == expected["expected_first"]
    early = new_loan(local, expected["initial_slot"])
    without_cart_rule = tuple(key for key in ALLOC_CITES if key != expected["expected_followup"])
    missing = expect_error(
        "MISSING_POLICY_EVIDENCE",
        lambda: workflow.propose(run, local.proposal(early, cites=without_cart_rule)),
    )
    assert missing.facts == {"evidence_ids": [expected["expected_followup"]]}
    extra = workflow.search_policy(
        run, SearchQuery(query=expected["policy_queries"][1], limit=1), local.index.search
    )
    assert extra[0].evidence_id == expected["expected_followup"]
    policy = local.proposal(early, cites=ALLOC_CITES)
    tampered = extra[0].citation().model_copy(update={"section": "Invented section"})
    expect_error(
        "INVALID_CITATION",
        lambda: workflow.preview(
            run,
            policy.model_copy(update={"citations": (*policy.citations[:-1], tampered)}),
        ),
    )
    no_cart = early.model_copy(update={"stops": early.stops[1:]})
    expect_error(
        "PICKUP_PRECEDENCE",
        lambda: workflow.preview(run, local.proposal(no_cart, cites=ALLOC_CITES)),
    )
    assert workflow.preview(run, policy).itineraries[0].stops[1].depends_on == (0,)

    competing_event = request_event("other-event", start="08:40").model_copy(
        update={
            "needs": (Need(need_id="table", category="tables", quantity=1),),
        }
    )
    competing_case = workflow.submit(
        REQUESTER, "Competing loading claim", competing_event, ASSIGNMENT
    )
    approve(
        local,
        competing_case,
        Plan(
            event_id="other-event",
            stops=(
                pickup(local, "operations-dock", "dock-0840", use("cart-02")),
                pickup(
                    local,
                    "athletics-annex",
                    expected["initial_slot"],
                    use("table-compact-pool", "table"),
                ),
            ),
        ),
        ("ev-elig", "ev-dock", "ev-fac-cart"),
    )
    conflict = expect_error("CAPACITY_EXCEEDED", lambda: workflow.preview(run, policy))
    assert conflict.resource_ids == (expected["initial_slot"],)
    query = StockQuery(
        department="facilities",
        site_id="athletics-annex",
        event_id="event-club",
        category="pickup",
        pickup=window("09:15", "10:00"),
    )
    assert (
        next(
            o
            for o in local.adapters.inventory(run, query).offers
            if o.resource_id == expected["initial_slot"]
        ).available_quantity
        == 0
    )
    revised = new_loan(local, expected["revised_slot"])
    revision = workflow.propose(run, local.proposal(revised, cites=ALLOC_CITES))
    assert (
        revision.itineraries[0].ready_at.astimezone(LOCAL).strftime("%H:%M")
        == expected["revised_ready"]
    )
    result = workflow.review(
        REVIEWER,
        case.case_id,
        ReviewDecision(
            revision_id=revision.revision_id,
            decision_id="new-loan-final",
            decision="approve",
        ),
    )
    assert result.receipt is not None
    booking = workflow.store.require("reservations/" + result.receipt.loan_ids[0], Reservation)
    assert expected["revised_slot"] in {row.resource_id for row in booking.uses}
    assert expected["initial_slot"] not in {row.resource_id for row in booking.uses}


@dataclass(frozen=True)
class Recovery:
    case: Case
    a: Plan
    b: Plan


def seed_recovery(local: LocalCampus, *, allow_partial: bool) -> Recovery:
    workflow = local.workflow
    original_a = request_event("event-a", start="10:15", deadline="12:30", venue="venue-hall-a")
    original_b = request_event(
        "event-b",
        start="08:40",
        deadline="10:00",
        venue="venue-hall-b",
        source="usb-c",
        compact=True,
        chairs=True,
        allow_partial=allow_partial,
    )
    existing = []
    for event, suffix in ((original_a, "a"), (original_b, "b")):
        case = workflow.submit(REQUESTER, "Existing event", event, ASSIGNMENT)
        north = Stop(
            site="north-hall",
            window=window("08:05", "08:15"),
            selections=(
                use(f"north-hall-tables-event-{suffix}", "tables", 4),
                use(f"north-hall-kit-event-{suffix}", "av"),
                use(f"north-screen-{suffix}", "av"),
                use(f"north-lead-{suffix}", "av"),
            ),
        )
        stops = (north,)
        if suffix == "b":
            stops = (
                Stop(
                    site="library-media-desk",
                    window=window("06:50", "06:55"),
                    selections=(use("chairs-unchanged", "chairs", 8),),
                ),
                north,
            )
        existing.append(
            approve(
                local,
                case,
                Plan(event_id=event.event_id, stops=stops),
                ("ev-elig", "ev-north-furniture", "ev-media-pickup", "ev-av-bundle"),
            )
        )
    local.clock.now = at("07:20")
    incident = workflow.report_disruption(
        STAFF,
        AvailabilityBlock(
            kind="site_closure",
            target_id="north-hall",
            effective_at=at("07:15"),
            reason="Maintenance",
        ),
        ASSIGNMENT,
    )
    assert {target.reservation_id for target in incident.targets} == {
        loan.reservation_id for loan in existing
    }
    a = Plan(
        event_id="event-a",
        reservation_id=existing[0].reservation_id,
        stops=(
            pickup(local, "operations-dock", "dock-1015", use("cart-02")),
            pickup(local, "athletics-annex", "annex-1035", use("table-standard-pool", "tables", 4)),
            pickup(
                local,
                "library-media-desk",
                "media-1110",
                use("projector-hdmi-02", "av"),
                use("screen-02", "av"),
                use("hdmi-cable-02", "av"),
            ),
        ),
    )
    b = Plan(
        event_id="event-b",
        reservation_id=existing[1].reservation_id,
        retain_collected=("chairs-unchanged",),
        stops=(
            pickup(local, "operations-dock", "dock-0840", use("cart-01")),
            pickup(local, "athletics-annex", "annex-0900", use("table-compact-pool", "tables", 4)),
            pickup(
                local,
                "library-media-desk",
                "media-0925",
                use("projector-01", "av"),
                use("screen-01", "av"),
                use("usb-c-adapter-01", "av"),
            ),
        ),
    )
    return Recovery(incident, a, b)


def opening_query(slot: str) -> StockQuery:
    times = {"engineering-0930": ("09:30", "09:33"), "engineering-0950": ("09:50", "09:53")}
    return StockQuery(
        department="engineering-av",
        site_id="engineering-lab",
        event_id="event-b",
        category="portable-display",
        pickup=window(*times[slot]),
    )


def confirmed_display(local: LocalCampus, run: PlanningRun, slot: str) -> str:
    query = opening_query(slot)
    av = local.adapters.inquire(run, query, "display-usb-c-01")
    assert av.status == "pending" and av.request_id and av.expires_at
    command = OperatorDecision(
        decision="confirm", asset_id="display-usb-c-01", window_start=query.pickup.start
    )
    operator_response = local.workflow.decide_operator(OPERATOR, av.request_id, command)
    assert operator_response.confirmation_id is not None
    return operator_response.confirmation_id


def test_recovery_joint_capacity_then_operator_alternative(local: LocalCampus) -> None:
    expected = json.loads((BRANCH_DATA / "expectations.json").read_bytes())["recovery"]
    workflow = local.workflow
    recovery = seed_recovery(local, allow_partial=False)
    run = workflow.start_run(recovery.case.case_id)
    event_a = next(
        target.event for target in recovery.case.targets if target.event.event_id == "event-a"
    )
    allocation = workflow.submit(REQUESTER, "A considered alone", event_a, ASSIGNMENT)
    alone = workflow.start_run(allocation.case_id)
    early_a = recovery.a.model_copy(
        update={
            "reservation_id": None,
            "stops": (
                pickup(local, "operations-dock", "dock-0840", use("cart-02")),
                pickup(
                    local,
                    "athletics-annex",
                    expected["early_slot"],
                    use(expected["scarce_asset"], "tables", 4),
                ),
                recovery.a.stops[-1],
            ),
        }
    )
    assert (
        workflow.preview(alone, local.proposal(early_a, cites=ALLOC_CITES)).score.complete_events
        == 1
    )
    greedy = early_a.model_copy(update={"reservation_id": recovery.a.reservation_id})
    result = expect_error(
        "CAPACITY_EXCEEDED",
        lambda: workflow.preview(
            run,
            local.proposal(greedy, recovery.b, cites=RECOVERY_CITES),
        ),
    )
    assert result.resource_ids == (expected["early_slot"],)
    greedy_stock = recovery.a.model_copy(
        update={
            "stops": (
                recovery.a.stops[0],
                pickup(
                    local,
                    "athletics-annex",
                    "annex-1035",
                    use(expected["scarce_asset"], "tables", 4),
                ),
                recovery.a.stops[-1],
            )
        }
    )
    result = expect_error(
        "CAPACITY_EXCEEDED",
        lambda: workflow.preview(
            run,
            local.proposal(greedy_stock, recovery.b, cites=RECOVERY_CITES),
        ),
    )
    assert result.resource_ids == (expected["scarce_asset"],)
    reviewed = workflow.propose(run, local.proposal(recovery.a, recovery.b, cites=RECOVERY_CITES))
    a, b = reviewed.itineraries
    assert a.ready_at.astimezone(LOCAL).strftime("%H:%M") == expected["event_a_ready"]
    assert b.ready_at.astimezone(LOCAL).strftime("%H:%M") == expected["event_b_library_ready"]
    assert [stop.site for stop in b.stops] == [
        "operations-dock",
        "athletics-annex",
        "library-media-desk",
    ]

    competitor_event = request_event("adapter-claim", start="08:20").model_copy(
        update={
            "needs": (Need(need_id="lead", category="adapter", quantity=1),),
        }
    )
    contender = workflow.submit(
        REQUESTER, "Independent USB-C adapter claim", competitor_event, ASSIGNMENT
    )
    approve(
        local,
        contender,
        Plan(
            event_id="adapter-claim",
            stops=(
                pickup(local, "library-media-desk", "media-0820", use("usb-c-adapter-01", "lead")),
            ),
        ),
        ("ev-elig", "ev-media-pickup"),
    )
    original_path = f"reservations/{recovery.b.reservation_id}"
    original = workflow.store.require(original_path, Reservation)
    rejected = workflow.review(
        REVIEWER,
        recovery.case.case_id,
        ReviewDecision(
            revision_id=reviewed.revision_id,
            decision_id="affected-stock",
            decision="approve",
        ),
    )
    assert rejected.conflict and rejected.conflict.resource_ids == ("usb-c-adapter-01",)
    assert workflow.store.require(original_path, Reservation) == original

    run = workflow.start_run(recovery.case.case_id)
    for query, hit in zip(
        expected["policy_queries"],
        (expected["expected_first"], expected["expected_followup"]),
        strict=True,
    ):
        results = workflow.search_policy(run, SearchQuery(query=query, limit=1), local.index.search)
        assert results[0].evidence_id == hit
    confirmation = confirmed_display(local, run, "engineering-0930")
    run = workflow.start_run(recovery.case.case_id)
    new_stop = pickup(
        local,
        "engineering-lab",
        "engineering-0930",
        use("display-usb-c-01", "av", confirmation=confirmation),
    )
    new_b = recovery.b.model_copy(update={"stops": (*recovery.b.stops[:-1], new_stop)})
    without_handoff_rule = (*RECOVERY_CITES, "ev-av-sub")
    missed = expect_error(
        "MISSING_POLICY_EVIDENCE",
        lambda: workflow.preview(
            run,
            local.proposal(recovery.a, new_b, cites=without_handoff_rule),
        ),
    )
    assert missed.facts == {"evidence_ids": ["ev-eng-early"]}
    final = workflow.propose(
        run, local.proposal(recovery.a, new_b, cites=(*without_handoff_rule, "ev-eng-early"))
    )
    timing = final.itineraries[1]
    assert timing.ready_at.astimezone(LOCAL).strftime("%H:%M") == expected["engineering_ready"]
    assert (
        timing.stops[-1].handoff_minutes,
        timing.travel_to_venue_minutes,
        timing.setup_minutes,
    ) == (3, 15, 10)
    assert final.previous_revision_id == reviewed.revision_id
    decision = ReviewDecision(
        revision_id=final.revision_id, decision_id="final-recovery", decision="approve"
    )
    outcome = workflow.review(REVIEWER, recovery.case.case_id, decision)
    assert outcome.receipt and workflow.review(REVIEWER, recovery.case.case_id, decision) == outcome
    current = workflow.store.require(original_path, Reservation)
    chair = expected["preserved_asset"]
    assert [row for row in current.uses if row.resource_id == chair] == [
        row for row in original.uses if row.resource_id == chair
    ]
    assert "display-usb-c-01" in {row.resource_id for row in current.uses}
    assert "usb-c-adapter-01" not in {row.resource_id for row in current.uses}


@pytest.mark.parametrize("state", ["declined", "timeout", "late"])
def test_no_display_path_preserves_only_authorized_partial_recovery(
    local: LocalCampus, state: str
) -> None:
    expected = json.loads((BRANCH_DATA / "expectations.json").read_bytes())["recovery"]
    workflow = local.workflow
    recovery = seed_recovery(local, allow_partial=True)
    run = workflow.start_run(recovery.case.case_id)
    if state == "late":
        confirmation = confirmed_display(local, run, "engineering-0950")
        run = workflow.start_run(recovery.case.case_id)
        late = recovery.b.model_copy(
            update={
                "stops": (
                    *recovery.b.stops[:-1],
                    pickup(
                        local,
                        "engineering-lab",
                        "engineering-0950",
                        use("display-usb-c-01", "av", confirmation=confirmation),
                    ),
                )
            }
        )
        problem = expect_error(
            "SETUP_DEADLINE",
            lambda: workflow.preview(
                run,
                local.proposal(
                    recovery.a, late, cites=(*RECOVERY_CITES, "ev-av-sub", "ev-eng-early")
                ),
            ),
        )
        ready = datetime.fromisoformat(problem.facts["ready_at"])
        assert ready.astimezone(LOCAL).strftime("%H:%M") == expected["engineering_late_ready"]
    else:
        query = opening_query("engineering-0930")
        av = local.adapters.inquire(run, query, "display-usb-c-01")
        assert av.request_id and av.expires_at
        if state == "declined":
            command = OperatorDecision(
                decision="decline",
                asset_id="display-usb-c-01",
                window_start=query.pickup.start,
            )
            assert workflow.decide_operator(OPERATOR, av.request_id, command).state == "declined"
        else:
            local.clock.now = av.expires_at
            assert workflow.expire_operator(av.request_id)
        run = workflow.start_run(recovery.case.case_id)
    partial = recovery.b.model_copy(update={"stops": recovery.b.stops[:-1]})
    option = local.proposal(recovery.a, partial, cites=(*RECOVERY_CITES, "ev-partial"))
    preview = workflow.preview(run, option)
    assert preview.score.complete_events == 1
    assert [
        (item.event_id, item.need_id, item.missing_quantity) for item in preview.shortfalls
    ] == [
        ("event-b", "av", 1),
    ]
    if state == "declined":
        active = workflow.store.require("policies/active", type(local.campus.policy))
        workflow.store.atomic(
            lambda tx: workflow.store.set(
                tx,
                "policies/active",
                active.model_copy(update={"version": "no-partial", "allow_partial": False}),
            )
        )
        expect_error("INCOMPLETE_BUNDLE", lambda: workflow.propose(run, option))
        prior_b = workflow.store.require(f"reservations/{recovery.b.reservation_id}", Reservation)
        candidate = local.proposal(recovery.a, cites=(*RECOVERY_CITES, "ev-partial")).model_copy(
            update={"escalated_event_ids": ("event-b",)},
        )
        result = workflow.preview(run, candidate)
        assert result.escalated_event_ids == ("event-b",)
        assert result.score.missing_quantity > preview.score.missing_quantity
    else:
        candidate = option
    revised = workflow.propose(run, candidate)
    outcome = workflow.review(
        REVIEWER,
        recovery.case.case_id,
        ReviewDecision(
            revision_id=revised.revision_id, decision_id="approved-remaining", decision="approve"
        ),
    )
    assert outcome.receipt is not None
    booking_b = workflow.store.require(f"reservations/{recovery.b.reservation_id}", Reservation)
    if state == "declined":
        assert outcome.receipt.loan_ids == (recovery.a.reservation_id,)
        assert booking_b == prior_b
    else:
        assert set(outcome.receipt.loan_ids) == {
            recovery.a.reservation_id,
            recovery.b.reservation_id,
        }
        assert {row.resource_id for row in booking_b.uses if row.need_id is not None} == {
            "table-compact-pool",
            "chairs-unchanged",
        }
    events = workflow.events(REVIEWER, recovery.case.case_id)
    assert events[-1].kind == "escalated" and events[-1].data["event_ids"] == ["event-b"]
