"""Isolated evaluation setup and contention using the shared Firestore ledger."""

from datetime import UTC, datetime
from urllib.parse import urlsplit

from google.cloud.firestore import Transaction

from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.contracts.api import DemoAction, DemoCommand, DemoResult, FixtureVersion
from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.workflow.models import (
    Actor,
    Assignment,
    Case,
    Event,
    Hold,
    Need,
    Reservation,
    Resource,
    Revision,
    Role,
    Use,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow
from campus_reuse_desk.workflow.validation import conflict

EVALUATION_DATABASE_PREFIX = "campus-reuse-eval-"


class DemoFixture(Record):
    """One active dataset for an isolated evaluation database."""

    version: FixtureVersion


class Demo:
    """Allow synthetic control writes only in an isolated evaluation database."""

    def __init__(self, workflow: Workflow, campus: Campus, assignment: Assignment) -> None:
        client = workflow.store.client
        endpoint = urlsplit("//" + (client._emulator_host or ""))
        local_demo = (
            endpoint.hostname in {"localhost", "127.0.0.1", "::1"}
            and endpoint.port is not None
            and client.project.startswith("demo-")
            and client._database != "(default)"
        )
        cloud_evaluation = not client._emulator_host and client._database.startswith(
            EVALUATION_DATABASE_PREFIX
        )
        if not (local_demo or cloud_evaluation):
            raise ValueError("Demo actions require a named, isolated evaluation database.")
        self.workflow = workflow
        self.campus = campus
        self.assignment = assignment

    def selected(self) -> FixtureVersion | None:
        """Return the initialized fixture, if one has been selected."""
        fixture = self.workflow.store.read("evaluation/fixture", DemoFixture)
        return fixture.version if fixture else None

    def action_for(self, actor: Actor, case: Case) -> DemoAction | None:
        """Show a scripted collision only when that checkpoint is visible."""
        if Role.STAFF not in actor.roles or actor.actor_id not in case.assignment.staff_ids:
            return None
        version = self.selected()
        if version == "new-loan-v1" and case.demo_checkpoint == "paused":
            return "take_loading_slot"
        if version == "recovery-v1" and case.kind == "recovery" and case.state == "awaiting_review":
            if self.workflow.store.read(f"demo_bookings/{case.case_id}", DemoBooking) is None:
                return "take_usb_c_adapter"
        return None

    def execute(self, actor: Actor, command: DemoCommand) -> DemoResult:
        """Require a staff action scoped to the active scenario and case."""
        if Role.STAFF not in actor.roles or actor.actor_id not in self.assignment.staff_ids:
            raise WorkflowError(403, "FORBIDDEN_ROLE", "Fixture controls require assigned staff.")
        if command.action == "reset_fixture":
            self._load(command.fixture_version)
            return DemoResult(action=command.action, fixture_version=command.fixture_version)
        assert command.case_id is not None
        case = self.workflow.case(actor, command.case_id)
        if (
            self.selected() != command.fixture_version
            or self.action_for(actor, case) != command.action
        ):
            raise conflict(
                "DEMO_ACTION_UNAVAILABLE", "This case is not at that fixture checkpoint."
            )
        booking_id = self._compete(case, command.action)
        return DemoResult(
            action=command.action,
            fixture_version=command.fixture_version,
            case_id=case.case_id,
            booking_id=booking_id,
        )

    def _load(self, version: FixtureVersion) -> None:
        store = self.workflow.store
        originals = _baseline()

        def operation(tx: Transaction) -> None:
            if (
                store.read("evaluation/fixture", DemoFixture, tx) is not None
                or store.read("policies/active", type(self.campus.policy), tx) is not None
            ):
                raise conflict(
                    "FIXTURE_ALREADY_LOADED", "Start each walkthrough in a fresh demo database."
                )
            store.create(tx, "evaluation/fixture", DemoFixture(version=version))
            store.create(tx, "policies/active", self.campus.policy)
            for row in self.campus.resources:
                store.create(tx, f"resources/{row.resource_id}", row)
            for reservation in originals:
                store.create(tx, f"reservations/{reservation.reservation_id}", reservation)
                for claim in reservation.uses:
                    store.create(
                        tx,
                        f"resources/{claim.resource_id}/holds/{reservation.reservation_id}",
                        Hold(
                            reservation_id=reservation.reservation_id,
                            end=claim.window.end,
                            uses=(claim,),
                        ),
                    )

        store.atomic(operation)

    def _compete(self, visible_case: Case, action: DemoAction) -> str:
        store = self.workflow.store
        booking_id = f"fixture-{visible_case.case_id}"
        resource_id = "annex-0915" if action == "take_loading_slot" else "usb-c-adapter-01"

        def operation(tx: Transaction) -> str:
            case_path = f"cases/{visible_case.case_id}"
            case = store.require(case_path, Case, tx)
            resource = store.require(f"resources/{resource_id}", Resource, tx)
            if action == "take_loading_slot" and case.demo_checkpoint == "paused":
                assert resource.slot is not None
                pickup = occupancy = resource.slot
                case = case.model_copy(
                    update={"demo_checkpoint": "released", "planning_queued_at": datetime.now(UTC)}
                )
            elif (
                action == "take_usb_c_adapter"
                and case.state == "awaiting_review"
                and case.current_revision_id == visible_case.current_revision_id
                and case.current_revision_id is not None
            ):
                current = store.require(
                    f"{case_path}/revisions/{case.current_revision_id}", Revision, tx
                )
                if not any(
                    choice.resource_id == resource_id
                    for plan in current.proposal.plans
                    for stop in plan.stops
                    for choice in stop.selections
                ):
                    raise conflict(
                        "DEMO_ACTION_UNAVAILABLE", "This proposal does not use the fixture adapter."
                    )
                pickup = Window(start=_at("08:00"), end=_at("08:05"))
                occupancy = Window(start=pickup.start, end=_at("16:00"))
            else:
                raise conflict(
                    "DEMO_ACTION_UNAVAILABLE", "The case changed before the fixture action."
                )
            holds = store.recent(f"resources/{resource_id}/holds", "end", occupancy.start, Hold, tx)
            if any(use.window.start < occupancy.end for hold in holds for use in hold.uses):
                raise conflict("DEMO_ACTION_UNAVAILABLE", "The fixture target is already booked.")
            claim = Use(
                resource_id=resource_id,
                quantity=1,
                window=occupancy,
                kind=resource.kind,
                site=resource.site,
                pickup=pickup,
            )
            store.create(tx, f"demo_bookings/{case.case_id}", DemoBooking(booking_id=booking_id))
            store.create(
                tx,
                f"resources/{resource_id}/holds/{booking_id}",
                Hold(reservation_id=booking_id, end=occupancy.end, uses=(claim,)),
            )
            store.set(
                tx,
                f"resources/{resource_id}",
                resource.model_copy(update={"booking_epoch": resource.booking_epoch + 1}),
            )
            self.workflow._event(
                tx,
                case,
                "staff",
                "fixture_booking_created",
                "Staff placed the competing fixture booking.",
                {"booking_id": booking_id, "resource_ids": [resource_id]},
            )
            return booking_id

        return store.atomic(operation)


class DemoBooking(Record):
    """Marker tying a scripted ledger claim to one case."""

    booking_id: Id


def _at(value: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-09T{value}:00-08:00")


def _baseline() -> tuple[Reservation, ...]:
    """Import the fixture's two earlier North Hall commitments and collected chairs."""
    rows = []
    for suffix, venue, start, deadline, connector in (
        ("a", "venue-hall-a", "10:15", "12:30", "hdmi"),
        ("b", "venue-hall-b", "08:40", "10:00", "usb-c"),
    ):
        needs: tuple[Need, ...] = (
            Need(
                need_id="tables",
                category="tables",
                quantity=4,
                capabilities=("compact",) if suffix == "b" else (),
            ),
            Need(
                need_id="av",
                category="presentation_kit",
                quantity=1,
                capabilities=("small-room",),
                source_connector=connector,
                alternatives=("portable-display",),
            ),
        )
        event_id = f"event-{suffix}"
        pickup = Window(start=_at("08:05"), end=_at("08:15"))
        loan = Window(start=_at(start), end=_at("16:00"))
        claims = (
            (f"north-hall-tables-{event_id}", "tables", 4),
            (f"north-hall-kit-{event_id}", "av", 1),
            (f"north-screen-{suffix}", "av", 1),
            (f"north-lead-{suffix}", "av", 1),
        )
        uses = [
            Use(
                resource_id=resource,
                quantity=quantity,
                kind="equipment",
                site="north-hall",
                pickup=pickup,
                window=Window(start=pickup.start, end=loan.end),
                need_id=need,
            )
            for resource, need, quantity in claims
        ]
        if suffix == "b":
            needs += (Need(need_id="chairs", category="chairs", quantity=8),)
            chairs = Window(start=_at("06:50"), end=_at("06:55"))
            uses.append(
                Use(
                    resource_id="chairs-unchanged",
                    quantity=8,
                    kind="equipment",
                    site="library-media-desk",
                    pickup=chairs,
                    need_id="chairs",
                    window=Window(start=chairs.start, end=loan.end),
                )
            )
        rows.append(
            Reservation(
                reservation_id=f"loan-{event_id}",
                case_id=f"original-{event_id}",
                revision_id="baseline-v1",
                event=Event(
                    event_id=event_id,
                    venue=venue,
                    loan=loan,
                    setup_deadline=_at(deadline),
                    setup_minutes=10,
                    needs=needs,
                    allow_partial=(suffix == "b"),
                ),
                version=1,
                active_until=loan.end,
                uses=tuple(uses),
            )
        )
    return tuple(rows)
