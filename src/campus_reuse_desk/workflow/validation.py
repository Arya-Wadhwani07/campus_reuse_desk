"""Recompute compatibility, routes and shared capacity from current Firestore facts."""

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from google.cloud.firestore import Transaction

from campus_reuse_desk.domain.presentation import is_component, validate_bundle
from campus_reuse_desk.planning.itinerary import Itinerary, PlanScore, StopTiming, late_facts
from campus_reuse_desk.workflow.models import (
    AvailabilityBlock,
    Case,
    Event,
    Hold,
    OperatorRequest,
    Plan,
    Policy,
    Proposal,
    ProposalPreview,
    Reservation,
    Resource,
    Revision,
    Shortfall,
    Stop,
    Use,
    Window,
    WorkflowError,
    add_minutes,
)
from campus_reuse_desk.workflow.store import Store


@dataclass(frozen=True)
class ValidatedProposal:
    """Server-derived allocations and the records read by the transaction."""

    policy: Policy
    resources: dict[str, Resource]
    originals: dict[str, Reservation]
    uses: dict[str, tuple[Use, ...]]
    shortfalls: list[Shortfall]
    itineraries: list[Itinerary]
    required_evidence: set[str]
    escalated_event_ids: tuple[str, ...]

    def preview(self) -> ProposalPreview:
        """Describe feasible routes and the policy's deterministic comparison key."""
        changes = 0
        for event_id, original in self.originals.items():
            if event_id not in self.uses:
                continue
            old = {(use.site, use.pickup) for use in original.uses}
            new = {(use.site, use.pickup) for use in self.uses[event_id]}
            changes += len(old ^ new)
        score = PlanScore(
            complete_events=len(self.uses)
            - len({gap.event_id for gap in self.shortfalls if gap.event_id in self.uses}),
            missing_quantity=sum(gap.missing_quantity for gap in self.shortfalls),
            changed_pickups=changes,
        )
        return ProposalPreview(
            itineraries=tuple(self.itineraries),
            shortfalls=tuple(self.shortfalls),
            escalated_event_ids=self.escalated_event_ids,
            score=score,
            ordering_key=score.ordering_key(self.policy.priorities),
        )


def conflict(
    code: str,
    message: str,
    *resource_ids: str,
    facts: Mapping[str, object] | None = None,
) -> WorkflowError:
    """Build a safe conflict that can be saved verbatim for the reviewer."""
    return WorkflowError(409, code, message, resource_ids, facts=dict(facts) if facts else None)


def _check_pins(facts: ValidatedProposal, revision: Revision) -> None:
    if revision.policy_version != facts.policy.version:
        raise conflict("POLICY_CHANGED", "The active policy changed after review was prepared.")
    for resource_id, version in revision.resource_versions.items():
        resource = facts.resources.get(resource_id)
        if resource is None or resource.version != version:
            raise conflict("RESOURCE_CHANGED", "A reviewed resource changed.", resource_id)
    versions = {row.reservation_id: row.version for row in facts.originals.values()}
    if versions != revision.reservation_versions:
        raise conflict("RESERVATION_CHANGED", "An affected reservation changed after proposal.")


def _confirm(
    row: OperatorRequest | None,
    confirmation_id: str | None,
    resource: Resource,
    case_id: str,
    event_id: str,
    stop: Stop,
    now: datetime,
) -> None:
    if resource.operator_id is None and confirmation_id is None:
        return
    identity = (case_id, event_id, resource.department, resource.operator_id, resource.resource_id)
    if (
        row is None
        or row.state != "confirmed"
        or row.expires_at <= now
        or row.confirmation_id != confirmation_id
        or (row.case_id, row.event_id, row.department, row.operator_id, row.asset_id) != identity
        or row.window != stop.window
        or (row.slot_id is not None and row.slot_id != stop.slot_id)
        or row.site != stop.site
    ):
        raise conflict(
            "OPERATOR_CONFIRMATION_REQUIRED",
            "A matching current operator confirmation is required.",
            resource.resource_id,
        )


def _travel(policy: Policy, origin: str, destination: str) -> int:
    if origin == destination:
        return 0
    for route in policy.travel:
        if (route.origin, route.destination) == (origin, destination):
            return route.minutes
    raise conflict("ROUTE_UNAVAILABLE", "The policy has no travel time for a pickup leg.")


@dataclass(frozen=True)
class _PlanFacts:
    case: Case
    facts: ValidatedProposal
    confirmations: dict[str, OperatorRequest]
    blocks: dict[str, AvailabilityBlock]
    now: datetime

    def use(self, resource: Resource, stop: Stop, claim: Use) -> Use:
        if not resource.available or resource.condition != "serviceable":
            raise conflict(
                "RESOURCE_BLOCKED", "A pickup resource is unavailable.", resource.resource_id
            )
        block_paths = (f"blocks/asset:{resource.resource_id}", f"blocks/site:{stop.site}")
        if any(path in self.blocks and self.blocks[path].affects(claim) for path in block_paths):
            raise conflict(
                "RESOURCE_BLOCKED", "A pickup site or resource is disrupted.", resource.resource_id
            )
        return claim


def _slot(stop: Stop, store: _PlanFacts) -> Use | None:
    if stop.slot_id is None:
        return None
    resource = store.facts.resources[stop.slot_id]
    if (
        resource.kind != "pickup"
        or resource.slot is None
        or resource.site != stop.site
        or stop.window.start < resource.slot.start
        or stop.window.end > resource.slot.end
    ):
        raise conflict(
            "PICKUP_WINDOW_CHANGED", "The pickup falls outside its managed slot.", stop.slot_id
        )
    return store.use(
        resource,
        stop,
        Use(
            resource_id=stop.slot_id,
            quantity=1,
            window=resource.slot,
            kind="pickup",
            site=stop.site,
            pickup=stop.window,
        ),
    )


def _plan_uses(
    plan: Plan,
    event: Event,
    data: _PlanFacts,
) -> tuple[tuple[Use, ...], list[Shortfall], Itinerary]:
    original = data.facts.originals.get(plan.event_id)
    retained = tuple(use for use in original.uses if not use.blocked) if original else ()
    needs = {need.need_id: need for need in event.needs}
    counts: Counter[str] = Counter()
    groups: dict[str, list[tuple[Resource, int]]] = defaultdict(list)
    collected: set[str] = set()
    earlier_stops: dict[str, int] = {}
    seen_assets: set[str] = set()
    uses: list[Use] = []
    timings: list[StopTiming] = []
    policy = data.facts.policy
    bundle = policy.presentation

    def record_selection(resource: Resource, need_id: str | None, quantity: int) -> None:
        if need_id is None:
            if resource.kind != "transport":
                raise conflict(
                    "UNREQUESTED_EQUIPMENT",
                    "Equipment must satisfy a named event need.",
                    resource.resource_id,
                )
            return
        need = needs.get(need_id)
        if need is not None and bundle is not None and need.category == bundle.request_category:
            if not is_component(bundle, resource):
                raise conflict(
                    "INCOMPATIBLE_EQUIPMENT",
                    "The selection is not a bundle component.",
                    resource.resource_id,
                )
            groups[need_id].append((resource, quantity))
        elif need is not None and resource.fits(need):
            counts[need_id] += quantity
        else:
            raise conflict(
                "INCOMPATIBLE_EQUIPMENT",
                "The selection does not meet the event requirements.",
                resource.resource_id,
            )

    keep_ids = set(plan.retain_collected)
    keep = tuple(
        use for use in retained if use.resource_id in keep_ids and use.pickup.end <= data.now
    )
    if keep_ids != {use.resource_id for use in keep}:
        raise conflict(
            "INVALID_RETENTION",
            "Only an approved, unaffected past pickup can be retained separately.",
        )
    for use in keep:
        uses.append(use)
        if use.kind != "pickup":
            resource = data.facts.resources[use.resource_id]
            seen_assets.add(use.resource_id)
            collected.add(resource.category)
            record_selection(resource, use.need_id, use.quantity)

    last_finish: datetime | None = None
    last_site = plan.stops[0].site
    for position, stop in enumerate(plan.stops):
        claim_start = len(uses)
        handling = 0
        categories: set[str] = set()
        dependencies: set[int] = set()
        previous_travel = _travel(policy, last_site, stop.site) if last_finish is not None else 0
        if (
            last_finish is not None
            and add_minutes(last_finish, previous_travel) > stop.window.start
        ):
            raise conflict("ROUTE_TIMING", "Travel between stops exceeds the schedule.")
        slot = _slot(stop, data)
        if slot is not None:
            uses.append(slot)
            data.facts.required_evidence.update(data.facts.resources[slot.resource_id].evidence_ids)

        for selection in stop.selections:
            resource = data.facts.resources[selection.resource_id]
            if (
                resource.resource_id in seen_assets
                or resource.kind == "pickup"
                or resource.site != stop.site
            ):
                raise conflict(
                    "INVALID_PICKUP",
                    "A resource must be picked up once at its own site.",
                    resource.resource_id,
                )
            seen_assets.add(resource.resource_id)
            if resource.slot_required and slot is None:
                raise conflict(
                    "PICKUP_SLOT_REQUIRED",
                    "The resource requires a managed pickup slot.",
                    resource.resource_id,
                    facts={
                        "confirmation_slot_id": data.confirmations[
                            selection.confirmation_id
                        ].slot_id
                    }
                    if selection.confirmation_id in data.confirmations
                    else None,
                )
            if (
                resource.slot_required
                and slot is not None
                and data.facts.resources[slot.resource_id].department != resource.department
            ):
                raise conflict(
                    "PICKUP_WINDOW_CHANGED",
                    "Required pickup slots must belong to the resource's department.",
                    resource.resource_id,
                )
            if not set(resource.requires_prior).issubset(collected):
                raise conflict(
                    "PICKUP_PRECEDENCE",
                    "A required earlier pickup is missing.",
                    resource.resource_id,
                )
            dependencies.update(
                earlier_stops[category]
                for category in resource.requires_prior
                if category in earlier_stops
            )
            record_selection(resource, selection.need_id, selection.quantity)
            data.facts.required_evidence.update(resource.evidence_ids)

            start = min(stop.window.start, event.loan.start)
            if stop.window.end > event.loan.end:
                raise conflict(
                    "ROUTE_TIMING", "Pickup extends beyond the loan window.", resource.resource_id
                )
            use = Use(
                resource_id=resource.resource_id,
                quantity=selection.quantity,
                window=Window(start=start, end=event.loan.end),
                kind=resource.kind,
                site=stop.site,
                pickup=stop.window,
                need_id=selection.need_id,
            )
            if use not in retained:
                confirmation = data.confirmations.get(selection.confirmation_id or "")
                _confirm(
                    confirmation,
                    selection.confirmation_id,
                    resource,
                    data.case.case_id,
                    event.event_id,
                    stop,
                    data.now,
                )
            uses.append(data.use(resource, stop, use))
            categories.add(resource.category)
            handling = max(handling, resource.handoff_minutes)

        last_finish = add_minutes(stop.window.start, handling)
        last_site = stop.site
        if last_finish > stop.window.end:
            raise conflict("ROUTE_TIMING", "Handoff cannot finish before the pickup window closes.")
        if any(use not in retained for use in uses[claim_start:]):
            if stop.window.start < data.now:
                raise conflict("PICKUP_PASSED", "A proposed pickup start has passed.")
            if event.pickup_not_before and stop.window.start < event.pickup_not_before:
                raise conflict(
                    "PICKUP_TOO_EARLY",
                    "A pickup is earlier than the requester can collect.",
                    facts={"pickup_not_before": event.pickup_not_before.isoformat()},
                )
        collected.update(categories)
        for category in categories:
            earlier_stops.setdefault(category, position)
        first = data.facts.resources[stop.selections[0].resource_id]
        timings.append(
            StopTiming(
                site=stop.site,
                address=first.pickup_address or stop.site,
                resource_ids=tuple(selection.resource_id for selection in stop.selections),
                slot_id=stop.slot_id,
                window_start=stop.window.start,
                window_end=stop.window.end,
                handoff_minutes=handling,
                travel_from_previous_minutes=previous_travel,
                depends_on=tuple(sorted(dependencies)),
            )
        )

    final_pickup = timings[-1]
    travel_to_venue = _travel(policy, last_site, event.venue)
    ready_at = add_minutes(
        final_pickup.window_start,
        final_pickup.handoff_minutes + travel_to_venue + event.setup_minutes,
    )
    if ready_at > event.setup_deadline:
        raise conflict(
            "SETUP_DEADLINE",
            "Pickup, travel and setup exceed the event deadline.",
            facts=late_facts(ready_at, event.setup_deadline, event.event_id),
        )
    if bundle is not None:
        for need_id, selections in groups.items():
            quantity, evidence_id = validate_bundle(needs[need_id], bundle, selections)
            counts[need_id] = quantity
            data.facts.required_evidence.add(evidence_id)
    if any(counts[key] > need.quantity for key, need in needs.items()):
        raise conflict("EXCESS_QUANTITY", "The proposal exceeds a requested equipment quantity.")
    shortfalls = [
        Shortfall(
            event_id=event.event_id, need_id=key, missing_quantity=need.quantity - counts[key]
        )
        for key, need in needs.items()
        if counts[key] < need.quantity
    ]
    if not any(counts.values()) or (
        shortfalls and not (event.allow_partial and policy.allow_partial)
    ):
        raise conflict("INCOMPLETE_BUNDLE", "The required equipment bundle is incomplete.")
    if Counter(retained) - Counter(uses):
        raise conflict(
            "UNAFFECTED_BOOKING_CHANGED", "An unaffected booking line must be preserved."
        )
    if shortfalls and policy.partial_evidence is not None:
        data.facts.required_evidence.add(policy.partial_evidence)
    return (
        tuple(uses),
        shortfalls,
        Itinerary(
            event_id=event.event_id,
            ready_at=ready_at,
            setup_deadline=event.setup_deadline,
            travel_to_venue_minutes=travel_to_venue,
            setup_minutes=event.setup_minutes,
            stops=tuple(timings),
        ),
    )


def _check_capacity(facts: ValidatedProposal, store: Store, tx: Transaction) -> None:
    requested: dict[str, list[Use]] = defaultdict(list)
    for event_uses in facts.uses.values():
        for use in event_uses:
            requested[use.resource_id].append(use)
    replaced = {
        original.reservation_id
        for event_id, original in facts.originals.items()
        if event_id in facts.uses
    }
    for resource_id, uses in sorted(requested.items()):
        start = min(use.window.start for use in uses)
        end = max(use.window.end for use in uses)
        holds = store.recent(f"resources/{resource_id}/holds", "end", start, Hold, tx)
        existing = [
            use for hold in holds if hold.reservation_id not in replaced for use in hold.uses
        ]
        changes: list[tuple[datetime, int, int]] = []
        for use in existing:
            if use.window.start < end and use.window.end > start:
                changes.extend(
                    ((use.window.start, 0, use.quantity), (use.window.end, 0, -use.quantity))
                )
        for use in uses:
            changes.extend(
                ((use.window.start, use.quantity, 0), (use.window.end, -use.quantity, 0))
            )
        others = pending = 0
        for _, requested_change, existing_change in sorted(
            changes, key=lambda row: (row[0], row[1] + row[2])
        ):
            pending += requested_change
            others += existing_change
            if pending > 0 and pending + others > facts.resources[resource_id].capacity:
                raise conflict(
                    "CAPACITY_EXCEEDED",
                    "Combined booking demand exceeds current capacity.",
                    resource_id,
                    facts={
                        "capacity": facts.resources[resource_id].capacity,
                        "already_booked": others,
                        "proposed": pending,
                    },
                )


def validate(
    store: Store,
    tx: Transaction,
    case: Case,
    proposal: Proposal,
    now: datetime,
    revision: Revision | None = None,
) -> ValidatedProposal:
    """Read authoritative state and calculate all proposed claims before any write."""
    targets = {target.event.event_id: target for target in case.targets}
    plan_ids = {plan.event_id for plan in proposal.plans}
    escalated = set(proposal.escalated_event_ids)
    if (
        len(plan_ids) != len(proposal.plans)
        or len(escalated) != len(proposal.escalated_event_ids)
        or plan_ids & escalated
        or plan_ids | escalated != targets.keys()
        or (escalated and case.kind != "recovery")
        or any(
            plan.reservation_id != targets[plan.event_id].reservation_id for plan in proposal.plans
        )
    ):
        raise conflict(
            "OUTSIDE_CASE_SCOPE", "The proposal must cover exactly the case's assigned events."
        )
    policy = store.require("policies/active", Policy, tx)
    if (not policy.evidence and not proposal.cited_sources) or any(
        policy.sources.get(source) != version for source, version in proposal.cited_sources.items()
    ):
        raise conflict(
            "POLICY_SOURCE_CHANGED", "One or more cited policy versions are no longer current."
        )
    originals_by_path = store.read_many(
        (
            f"reservations/{target.reservation_id}"
            for target in case.targets
            if target.reservation_id is not None
        ),
        Reservation,
        tx,
    )
    originals = {row.event.event_id: row for row in originals_by_path.values()}
    if set(originals) != {
        target.event.event_id for target in case.targets if target.reservation_id
    }:
        raise conflict("RESERVATION_CHANGED", "An affected reservation is no longer available.")
    if any(not any(use.blocked for use in originals[event_id].uses) for event_id in escalated):
        raise conflict(
            "ESCALATION_OUTSIDE_SCOPE",
            "Only a disrupted reservation can be left for staff follow-up.",
        )
    stops = [stop for plan in proposal.plans for stop in plan.stops]
    selections = [entry for stop in stops for entry in stop.selections]
    resource_ids = {entry.resource_id for entry in selections}
    resource_ids.update(stop.slot_id for stop in stops if stop.slot_id is not None)
    resource_ids.update(use.resource_id for original in originals.values() for use in original.uses)
    previous_holds = sum(len({use.resource_id for use in row.uses}) for row in originals.values())
    proposed_uses = len(selections) + len(stops)
    if len(resource_ids) > 100 or proposed_uses > 160 or proposed_uses + previous_holds > 350:
        raise WorkflowError(
            422, "PROPOSAL_TOO_LARGE", "The proposed booking exceeds transaction limits."
        )
    resources = {
        value.resource_id: value
        for value in store.read_many(
            (f"resources/{resource_id}" for resource_id in resource_ids),
            Resource,
            tx,
        ).values()
    }
    if missing := resource_ids - resources.keys():
        raise conflict(
            "RESOURCE_CHANGED",
            "One or more proposed resources are no longer available.",
            *sorted(missing),
        )
    confirmations = {
        value.confirmation_id or "": value
        for value in store.read_many(
            (
                f"confirmations/{entry.confirmation_id}"
                for entry in selections
                if entry.confirmation_id is not None
            ),
            OperatorRequest,
            tx,
        ).values()
    }
    block_paths = {f"blocks/site:{stop.site}" for stop in stops}
    block_paths.update(f"blocks/asset:{resource_id}" for resource_id in resource_ids)
    blocks = store.read_many(block_paths, AvailabilityBlock, tx)
    citations = {citation.evidence_id: citation for citation in proposal.citations}
    if len(citations) != len(proposal.citations) or any(
        policy.evidence.get(evidence_id) != citation for evidence_id, citation in citations.items()
    ):
        raise conflict(
            "INVALID_CITATION", "A citation did not match an exact published policy section."
        )
    required = set(policy.required_evidence)
    if case.kind == "recovery" and policy.priority_evidence is not None:
        required.add(policy.priority_evidence)
    unresolved: list[Shortfall] = []
    for event_id in proposal.escalated_event_ids:
        affected = {use.need_id for use in originals[event_id].uses if use.blocked and use.need_id}
        unresolved.extend(
            Shortfall(event_id=event_id, need_id=need.need_id, missing_quantity=need.quantity)
            for need in targets[event_id].event.needs
            if not affected or need.need_id in affected
        )
    facts = ValidatedProposal(
        policy, resources, originals, {}, unresolved, [], required, proposal.escalated_event_ids
    )
    if revision is not None:
        _check_pins(facts, revision)
    inputs = _PlanFacts(case, facts, confirmations, blocks, now)
    for plan in proposal.plans:
        uses, shortfalls, timing = _plan_uses(plan, targets[plan.event_id].event, inputs)
        facts.uses[plan.event_id] = uses
        facts.shortfalls.extend(shortfalls)
        facts.itineraries.append(timing)
    if missing_evidence := facts.required_evidence - citations.keys():
        raise conflict(
            "MISSING_POLICY_EVIDENCE",
            "The proposal is missing evidence required by its selections.",
            facts={"evidence_ids": sorted(missing_evidence)},
        )
    _check_capacity(facts, store, tx)
    return facts
