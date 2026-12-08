"""Implement independent department entry points over the shared booking calendar."""

from collections import defaultdict
from datetime import datetime
from typing import Literal

from google.cloud.firestore import Transaction

from campus_reuse_desk.adapters.directory import Channel, Department, Directory, Location
from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.workflow.models import (
    AvailabilityBlock,
    Case,
    Hold,
    PlanningRun,
    Policy,
    Resource,
    Window,
    WorkflowError,
    add_minutes,
)
from campus_reuse_desk.workflow.service import Workflow


class StockQuery(Record):
    """Read candidates from exactly one department location for one event."""

    department: Id
    site_id: Id
    event_id: Id
    category: Id | None = None
    pickup: Window


class Offer(Record):
    """One safe stock, transport, or pickup slot result."""

    resource_id: Id
    category: Id
    source_version: int
    condition: Literal["serviceable", "damaged", "maintenance"]
    capabilities: tuple[Id, ...]
    available_quantity: int | None
    slot: Window | None = None
    inputs: tuple[Id, ...] = ()
    signal: tuple[Id, Id] | None = None
    ready_if_final: datetime | None = None
    ready_by_deadline: bool | None = None


class Availability(Record):
    """Normalized result used by every department channel."""

    department: Id
    site_id: Id
    location: str
    address: str
    channel: Channel
    source_version: Id
    status: Literal["available", "unavailable", "pending", "temporarily_unavailable"]
    offers: tuple[Offer, ...] = ()
    request_id: Id | None = None
    expires_at: datetime | None = None
    evidence_ids: tuple[Id, ...] = ()


def _peak(window: Window, holds: list[Hold], replaced: set[str]) -> int:
    changes: dict[datetime, int] = defaultdict(int)
    for row in holds:
        if row.reservation_id in replaced:
            continue
        for use in row.uses:
            start, end = max(use.window.start, window.start), min(use.window.end, window.end)
            if start < end:
                changes[start] += use.quantity
                changes[end] -= use.quantity
    current = peak = 0
    for when in sorted(changes):
        current += changes[when]
        peak = max(peak, current)
    return peak


class DepartmentAdapters:
    """Dispatch application reads through the directory-selected department channel."""

    def __init__(self, workflow: Workflow, directory: Directory) -> None:
        self.workflow = workflow
        self.directory = directory

    def inventory(self, run: PlanningRun, query: StockQuery) -> Availability:
        """Facilities inventory API for furniture and loading slots."""
        return self._read(run, query, "inventory_api")

    def media_portal(self, run: PlanningRun, query: StockQuery) -> Availability:
        """Read the Media Services booking portal for AV gear and handoff slots."""
        return self._read(run, query, "media_portal")

    def logistics_portal(self, run: PlanningRun, query: StockQuery) -> Availability:
        """Read Event Logistics cart and time-limited dock capacity."""
        return self._read(run, query, "logistics_portal")

    def engineering(self, run: PlanningRun, query: StockQuery) -> Availability:
        """List operator-eligible candidates with availability pending confirmation."""
        return self._read(run, query, "operator_queue")

    def inquire(self, run: PlanningRun, query: StockQuery, asset_id: str) -> Availability:
        """Open an exact nonbinding Engineering AV queue request."""
        department, site = self._route(query, "operator_queue")
        try:
            row = self.workflow.request_operator(
                run,
                query.event_id,
                asset_id,
                query.pickup,
                site_scope=(department.department, site.site_id),
            )
        except WorkflowError as error:
            if error.status != 503:
                raise
            return self._response(department, site, "temporarily_unavailable")
        return self._response(
            department,
            site,
            "pending",
            request_id=row.request_id,
            expires_at=row.expires_at,
        )

    def _route(self, query: StockQuery, channel: Channel) -> tuple[Department, Location]:
        owner = self.directory.resolve(query.department, query.site_id)
        if (
            owner is None
            or owner[0].channel != channel
            or (query.category is not None and query.category not in owner[1].categories)
        ):
            raise WorkflowError(
                422,
                "WRONG_CHANNEL",
                "Use an owned pickup location and its configured department channel.",
            )
        return owner

    def _read(self, run: PlanningRun, query: StockQuery, channel: Channel) -> Availability:
        department, site = self._route(query, channel)

        def read(tx: Transaction, case: Case) -> Availability:
            event = next(
                (
                    target.event
                    for target in case.targets
                    if target.event.event_id == query.event_id
                ),
                None,
            )
            if event is None:
                raise WorkflowError(
                    404, "NOT_FOUND", "The requested event is outside this planning run."
                )
            if query.pickup.start > event.setup_deadline or query.pickup.end > event.loan.end:
                raise WorkflowError(
                    422,
                    "PICKUP_OUTSIDE_EVENT",
                    "Choose a lookup window within the event's pickup horizon.",
                )
            rows = self.workflow.store.lookup(
                "resources", "department", query.department, Resource, tx
            )
            resources = sorted(
                (
                    resource
                    for resource in rows
                    if resource.site == site.site_id
                    and (query.category is None or query.category == resource.category)
                ),
                key=lambda row: row.resource_id,
            )
            resources = [
                row
                for row in resources
                if row.slot is None
                or (row.slot.start >= query.pickup.start and row.slot.end <= query.pickup.end)
            ][:50]
            if channel == "operator_queue":
                # An asset-filtered operator read still needs its exact managed windows.
                now = self.workflow.clock()
                slots = [
                    row
                    for row in rows
                    if row.site == site.site_id
                    and row.slot
                    and now <= row.slot.start <= event.setup_deadline
                    and row.slot.end <= event.loan.end
                ][:20]
                resources = list({row.resource_id: row for row in (*resources, *slots)}.values())
            blocks = self.workflow.store.read_many(
                [
                    f"blocks/site:{site.site_id}",
                    *(f"blocks/asset:{row.resource_id}" for row in resources),
                ],
                AvailabilityBlock,
                tx,
            )
            replaced = {
                target.reservation_id
                for target in case.targets
                if target.reservation_id is not None
            }
            policy = self.workflow.store.require("policies/active", Policy, tx)
            direct = next(
                (
                    leg.minutes
                    for leg in policy.travel
                    if leg.origin == site.site_id and leg.destination == event.venue
                ),
                None,
            )
            offers = []
            for row in resources:
                offer = self._offer(row, query, event.loan, blocks, replaced, tx)
                if row.slot is not None and direct is not None:
                    ready_at = add_minutes(
                        row.slot.start, site.handoff_minutes + direct + event.setup_minutes
                    )
                    offer = offer.model_copy(
                        update={
                            "ready_if_final": ready_at,
                            "ready_by_deadline": ready_at <= event.setup_deadline,
                        }
                    )
                offers.append(offer)
            status: Literal["available", "pending", "unavailable"] = "unavailable"
            if channel == "operator_queue" and any(
                offer.available_quantity is None for offer in offers
            ):
                status = "pending"
            elif any(offer.available_quantity for offer in offers):
                status = "available"
            return self._response(department, site, status, offers=tuple(offers))

        try:
            return self.workflow.read_for_run(run, read)
        except WorkflowError as error:
            if error.status != 503:
                raise
            return self._response(department, site, "temporarily_unavailable")

    def _offer(
        self,
        resource: Resource,
        query: StockQuery,
        loan: Window,
        blocks: dict[str, AvailabilityBlock],
        replaced: set[str],
        tx: Transaction,
    ) -> Offer:
        use = resource.slot or Window(start=min(loan.start, query.pickup.start), end=loan.end)
        site_block = blocks.get(f"blocks/site:{resource.site}")
        asset_block = blocks.get(f"blocks/asset:{resource.resource_id}")
        quantity: int | None = 0
        if (
            resource.available
            and resource.condition == "serviceable"
            and (
                site_block is None or site_block.effective_at >= (resource.slot or query.pickup).end
            )
            and (asset_block is None or asset_block.effective_at >= use.end)
        ):
            rows = self.workflow.store.recent(
                f"resources/{resource.resource_id}/holds",
                "end",
                use.start,
                Hold,
                tx,
            )
            free = max(0, resource.capacity - _peak(use, rows, replaced))
            quantity = None if free and resource.operator_id is not None else free
        return Offer(
            resource_id=resource.resource_id,
            category=resource.category,
            source_version=resource.version,
            condition=resource.condition,
            capabilities=resource.capabilities,
            available_quantity=quantity,
            slot=resource.slot,
            inputs=resource.inputs,
            signal=resource.signal,
        )

    @staticmethod
    def _response(
        department: Department,
        site: Location,
        status: Literal["available", "unavailable", "pending", "temporarily_unavailable"],
        *,
        offers: tuple[Offer, ...] = (),
        request_id: str | None = None,
        expires_at: datetime | None = None,
    ) -> Availability:
        return Availability(
            department=department.department,
            site_id=site.site_id,
            location=site.label,
            address=site.address,
            channel=department.channel,
            source_version=department.version,
            status=status,
            offers=offers,
            request_id=request_id,
            expires_at=expires_at,
            evidence_ids=site.evidence_ids,
        )
