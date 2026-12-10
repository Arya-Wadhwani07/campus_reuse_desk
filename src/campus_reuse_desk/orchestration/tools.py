"""Expose validated, run-bound tools to the Hermes process."""

import json
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import Any

from google.cloud.firestore import Transaction
from pydantic import ValidationError

from campus_reuse_desk.adapters.availability import Availability, DepartmentAdapters, Offer
from campus_reuse_desk.contracts.agent import (
    CaseInput,
    Escalation,
    Inquiry,
    ManagedProposal,
    PolicyInput,
    ProposalInput,
    ReservationInput,
    RevisePickups,
    StockBatch,
    StockLookup,
)
from campus_reuse_desk.contracts.common import Record
from campus_reuse_desk.contracts.policy import Citation, Evidence, SearchQuery
from campus_reuse_desk.retrieval.policy_index import PolicyIndex
from campus_reuse_desk.workflow.models import (
    Case,
    Draft,
    Event,
    OperatorRequest,
    Plan,
    PlanningRun,
    Policy,
    Proposal,
    Reservation,
    Resource,
    Revision,
    Stop,
    Target,
    Use,
    Window,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow

TOOLSET = "campus-reuse-planning"
logger = logging.getLogger(__name__)
TOOL_INPUTS: dict[str, tuple[type[Record], str]] = {
    "read_case": (
        CaseInput,
        "Read bound events, available channels, next-step facts and prior work.",
    ),
    "read_affected_reservation": (
        ReservationInput,
        "Read one server-enumerated affected reservation and its retained uses.",
    ),
    "search_policy": (
        PolicyInput,
        "Search policy by terms or exact missing evidence IDs. Explain follow-up gaps.",
    ),
    "read_department_stock": (
        StockBatch,
        "Batch independent scoped department and pickup queries.",
    ),
    "save_draft": (
        ProposalInput,
        "Save an immutable unvalidated candidate. Yield if told to pause.",
    ),
    "validate_itinerary": (
        ProposalInput,
        "Check the candidate; get feasibility and conflict facts.",
    ),
    "request_operator": (Inquiry, "Ask about one exact handoff. Yield the run when pending."),
    "validate_saved_draft": (CaseInput, "Validate the bound case's exact saved draft."),
    "submit_proposal": (
        ProposalInput,
        "Save and validate a candidate in one call. Pass it to a human if valid.",
    ),
    "submit_managed_route": (
        ManagedProposal,
        "Submit a draft using slot IDs and retrieved evidence IDs.",
    ),
    "revise_pickups": (
        RevisePickups,
        "Submit changed stops in the prior saved plan using exact slot IDs.",
    ),
    "escalate_case": (
        Escalation,
        "Escalate if no reviewable partial or complete plan is feasible.",
    ),
}


def schemas() -> list[dict[str, object]]:
    """Build the restricted Hermes function schema from the actual validators."""
    result: list[dict[str, object]] = []
    for name, (model, description) in TOOL_INPUTS.items():
        schema = model.model_json_schema()
        schema.pop("title", None)
        result.append({"name": name, "description": description, "parameters": schema})
    return result


class CaseTools:
    """Dispatch only the tools registered for this application's leased case."""

    def __init__(
        self, workflow: Workflow, adapters: DepartmentAdapters, index: PolicyIndex, run: PlanningRun
    ) -> None:
        self.workflow = workflow
        self.adapters = adapters
        self.index = index
        self.run = run
        self.calls = 0
        self.closed = False
        self._handlers: dict[str, Callable[[Any], Any]] = {
            "read_case": self._context,
            "read_affected_reservation": lambda args: self.workflow.affected_reservation(
                run, args.reservation_id
            ).model_dump(mode="json"),
            "search_policy": self._search,
            "read_department_stock": self._stock,
            "save_draft": lambda args: self._draft(self._prepare_proposal(args)),
            "validate_itinerary": self._validate,
            "validate_saved_draft": self._validate_saved,
            "request_operator": self._operator,
            "submit_proposal": self._submit,
            "submit_managed_route": self._submit_managed,
            "revise_pickups": self._revise_pickups,
            "escalate_case": self._escalate,
        }

    def call(self, name: str, raw: object) -> dict[str, Any]:
        """Validate an untrusted model call and record only bounded progress facts."""
        start = perf_counter()
        self.calls += 1
        try:
            if self.closed or self.calls > 24:
                raise WorkflowError(409, "RUN_INACTIVE", "The planning tool session has ended.")
            if name not in TOOL_INPUTS:
                raise WorkflowError(
                    403, "TOOL_FORBIDDEN", "This tool is not in the planning toolset."
                )
            value = TOOL_INPUTS[name][0].model_validate(raw)
            response = {"ok": True, "result": self._handlers[name](value)}
        except ValidationError:
            response = {
                "ok": False,
                "error": {
                    "code": "INVALID_TOOL_ARGS",
                    "message": "Arguments must match the registered tool schema.",
                },
            }
        except WorkflowError as error:
            if (
                error.status == 409
                and name
                in {
                    "validate_itinerary",
                    "validate_saved_draft",
                    "submit_proposal",
                    "submit_managed_route",
                    "revise_pickups",
                }
                and error.conflict.code != "RUN_INACTIVE"
            ):
                self.workflow.planning_conflict(self.run, error)
            response = {"ok": False, "error": error.conflict.model_dump(mode="json")}
        description = response.get("error", {}).get("code", "ok")
        details = self._trace_result(name, response.get("result"))
        self.workflow.run_progress(
            self.run,
            "tool_completed",
            {
                "tool": name if name in TOOL_INPUTS else "unregistered",
                "outcome": "completed" if response["ok"] else "refused",
                "result": description,
                **details,
                "duration_ms": round((perf_counter() - start) * 1000),
            },
        )
        return response

    @staticmethod
    def _trace_result(name: str, result: object) -> dict[str, object]:
        if name == "read_department_stock" and isinstance(result, list):
            return {
                "lookups": [
                    {
                        "department": row["department"],
                        "site_id": row["site_id"],
                        "status": row["status"],
                        "offer_count": len(row["offers"]),
                    }
                    for row in result
                ]
            }
        if not isinstance(result, dict):
            return {}
        keys = {
            "save_draft": ("revision_id", "paused"),
            "submit_proposal": ("revision_id", "state"),
            "submit_managed_route": ("revision_id", "state"),
            "revise_pickups": ("revision_id", "state"),
            "request_operator": ("request_id", "status", "state"),
            "validate_itinerary": ("ordering_key",),
            "validate_saved_draft": ("ordering_key",),
        }.get(name, ())
        return {key: result[key] for key in keys if key in result}

    def initial_context(self) -> dict[str, object]:
        """Read only the leased case and bounded data already visible to its tools."""
        context = self._context(CaseInput())
        if context["draft_released"]:
            try:
                self._validate_saved(CaseInput())
            except WorkflowError as error:
                if error.status != 409:
                    raise
                self.workflow.planning_conflict(self.run, error)
                context["last_conflict"] = error.conflict.model_dump(mode="json")
        recovery_conflict = (
            context["kind"] == "recovery"
            and context["previous_proposal"] is not None
            and context["last_conflict"] is not None
            and context["operator"] is None
        )
        if recovery_conflict:
            context["phase"] = "recovery_conflict"
        elif context["draft_released"]:
            context["phase"] = "released_draft"
        elif context["operator"] is not None:
            context["phase"] = "operator_response"
        elif context["previous_proposal"] is None:
            context["phase"] = "initial"
        phase = context.get("phase")
        if phase == "initial" and context["decision_search_count"] == 0:
            query = (
                "general equipment loan eligibility"
                if context["kind"] == "allocation"
                else "joint recovery priority and general loan eligibility"
            )
            context["initial_evidence"] = self._search(
                PolicyInput(query=query, limit=1 if context["kind"] == "allocation" else 3)
            )
        elif (
            recovery_conflict
            and context["decision_search_count"] == 0
            and self._presentation_conflict(context["last_conflict"])
        ):
            context["initial_evidence"] = self._search(
                PolicyInput(
                    query="general portable USB-C display rules for a projector substitution",
                    limit=1,
                )
            )
        rows = context["targets"]
        targets = [Target.model_validate(row) for row in rows] if isinstance(rows, list) else []
        if len(targets) <= 2 and (
            recovery_conflict
            or (context["latest_draft"] is None and context["previous_proposal"] is None)
        ):
            lookups = [
                query
                for target in targets
                for query in self._initial_stock(target.event, operator_only=recovery_conflict)
            ]
            if lookups:
                with ThreadPoolExecutor(max_workers=6) as pool:
                    availability = list(pool.map(self._availability, lookups))
                context["stock"] = [
                    {
                        "event_id": query.event_id,
                        "site_id": row.site_id,
                        "status": row.status,
                        "offers": [
                            offer.model_dump(
                                mode="json",
                                exclude_none=True,
                                exclude={"condition", "source_version"},
                            )
                            for offer in row.offers
                            if offer.available_quantity != 0
                        ],
                    }
                    for query, row in zip(lookups, availability, strict=True)
                ]
        logger.info(
            "%s",
            json.dumps(
                {
                    "event": "planning_context_prepared",
                    "case_id": self.run.case_id,
                    "run_id": self.run.run_id,
                    "fields": sorted(context),
                }
            ),
        )
        return context

    def _presentation_conflict(self, conflict: object) -> bool:
        if not isinstance(conflict, dict) or conflict.get("code") != "CAPACITY_EXCEEDED":
            return False

        def read(tx: Transaction, _case: Case) -> bool:
            store = self.workflow.store
            rule = store.require("policies/active", Policy, tx).presentation
            if rule is None:
                return False
            resources = store.read_many(
                (f"resources/{identifier}" for identifier in conflict["resource_ids"]), Resource, tx
            )
            return any(
                row.category
                in {rule.projector, rule.screen, rule.cable, rule.adapter, rule.substitute}
                for row in resources.values()
            )

        return self.workflow.read_for_run(self.run, read)

    def _initial_stock(self, event: Event, *, operator_only: bool) -> list[StockLookup]:
        now = self.workflow.clock()
        start = max(now, event.pickup_not_before or now)
        if start >= event.setup_deadline:
            return []
        categories = {need.category for need in event.needs}
        if "presentation_kit" in categories:
            categories.update(("projector", "screen", "cable", "adapter"))
        if operator_only:
            categories.update(choice for need in event.needs for choice in need.alternatives)
        matching = [
            (department, site)
            for department in self.adapters.directory.departments
            for site in department.locations
            if set(site.categories).intersection(categories | {"cart"})
            and (department.channel == "operator_queue") == operator_only
        ]
        return [
            StockLookup(
                department=department.department,
                site_id=site.site_id,
                event_id=event.event_id,
                pickup=Window(start=start, end=event.setup_deadline),
                channel=department.channel,
            )
            for department, site in matching[:6]
        ]

    def _context(self, _args: CaseInput) -> dict[str, object]:
        def read(tx: Transaction, case: Case) -> dict[str, object]:
            path = f"cases/{case.case_id}"
            store = self.workflow.store
            previous = (
                store.require(f"{path}/revisions/{case.current_revision_id}", Revision, tx)
                if case.current_revision_id
                else None
            )
            draft = (
                store.require(f"{path}/drafts/{case.last_draft_id}", Draft, tx)
                if case.last_draft_id
                else None
            )
            operator = (
                store.require(f"operator_requests/{case.last_operator_id}", OperatorRequest, tx)
                if case.last_operator_id
                else None
            )
            policy = store.require("policies/active", Policy, tx)
            return {
                "kind": case.kind,
                "draft_released": case.demo_checkpoint == "released"
                and not case.current_revision_id,
                "targets": [row.model_dump(mode="json") for row in case.targets],
                "collected_uses": {
                    event_id: [
                        {
                            "resource_id": use.resource_id,
                            "need_id": use.need_id,
                            "quantity": use.quantity,
                        }
                        for use in uses
                    ]
                    for event_id, uses in self._collected_uses(tx, case).items()
                    if uses
                },
                "directory": self.adapters.directory.model_dump(mode="json"),
                "travel": [row.model_dump(mode="json") for row in policy.travel],
                "required_evidence": policy.required_evidence,
                "already_retrieved_evidence_ids": tuple(
                    identifier
                    for identifier, citation in case.retrieved_citations.items()
                    if policy.evidence.get(identifier) == citation
                ),
                "decision_search_count": case.decision_search_count,
                "priority_evidence": policy.priority_evidence,
                "presentation": policy.presentation.model_dump(mode="json")
                if policy.presentation
                else None,
                "previous_proposal": previous.proposal.model_dump(
                    mode="json", exclude={"cited_sources"}
                )
                if previous
                else None,
                "latest_draft": draft.model_dump(
                    mode="json", exclude={"proposal": {"cited_sources"}}
                )
                if draft
                else None,
                "last_conflict": case.last_conflict.model_dump(mode="json")
                if case.last_conflict
                else None,
                "operator": operator.model_dump(mode="json", exclude={"operator_id", "reason"})
                if operator
                else None,
                "planning_time": self.workflow.clock().isoformat(),
            }

        return self.workflow.read_for_run(self.run, read)

    def _search(self, args: PolicyInput) -> list[dict[str, Any]]:
        def lookup(request: SearchQuery) -> list[Evidence]:
            if args.exact_evidence_ids:
                return self.index.exact(args.exact_evidence_ids, request.limit)
            return self.index.search(request)

        return [
            row.model_dump(mode="json")
            for row in self.workflow.search_policy(
                self.run,
                args,
                lookup,
                missing_rule=args.missing_rule,
            )
        ]

    def _availability(self, query: StockLookup) -> Availability:
        handlers = {
            "inventory_api": self.adapters.inventory,
            "media_portal": self.adapters.media_portal,
            "logistics_portal": self.adapters.logistics_portal,
            "operator_queue": self.adapters.engineering,
        }
        availability = handlers[query.channel](self.run, query)
        logger.info(
            "%s",
            json.dumps(
                {
                    "event": "stock_projected",
                    "case_id": self.run.case_id,
                    "run_id": self.run.run_id,
                    "site_id": availability.site_id,
                    "resource_ids": [offer.resource_id for offer in availability.offers],
                    "offer_fields": sorted(Offer.model_fields),
                }
            ),
        )
        return availability

    def _stock(self, args: StockBatch) -> list[dict[str, Any]]:
        with ThreadPoolExecutor(max_workers=3) as pool:
            return [
                row.model_dump(mode="json") for row in pool.map(self._availability, args.lookups)
            ]

    def _collected_uses(self, tx: Transaction, case: Case) -> dict[str, tuple[Use, ...]]:
        originals = self.workflow.store.read_many(
            (
                f"reservations/{target.reservation_id}"
                for target in case.targets
                if target.reservation_id
            ),
            Reservation,
            tx,
        )
        now = self.workflow.clock()
        return {
            original.event.event_id: tuple(
                use for use in original.uses if not use.blocked and use.pickup.end <= now
            )
            for original in originals.values()
        }

    def _prepare_proposal(self, args: ProposalInput) -> Proposal:
        proposal = args.to_proposal()
        if not any(plan.reservation_id for plan in proposal.plans):
            return proposal
        collected = self.workflow.read_for_run(self.run, self._collected_uses)
        return proposal.model_copy(
            update={
                "plans": tuple(
                    self._retain_collected(plan, collected.get(plan.event_id, ()))
                    for plan in proposal.plans
                )
            }
        )

    @staticmethod
    def _retain_collected(plan: Plan, uses: tuple[Use, ...]) -> Plan:
        if not uses:
            return plan
        collected = {(use.site, use.resource_id, use.need_id, use.quantity) for use in uses}
        stops = []
        for stop in plan.stops:
            selections = tuple(
                item
                for item in stop.selections
                if item.confirmation_id is not None
                or (stop.site, item.resource_id, item.need_id, item.quantity) not in collected
            )
            if selections:
                stops.append(stop.model_copy(update={"selections": selections}))
        return plan.model_copy(
            update={
                "retain_collected": tuple(
                    dict.fromkeys((*plan.retain_collected, *(use.resource_id for use in uses)))
                ),
                "stops": tuple(stops) or plan.stops,
            }
        )

    def _draft(self, proposal: Proposal) -> dict[str, object]:
        draft = self.workflow.draft(self.run, proposal)
        case = self.workflow.store.require(f"cases/{self.run.case_id}", Case)
        self.closed = case.demo_checkpoint == "paused"
        return {"revision_id": draft.revision_id, "paused": self.closed}

    def _validate(self, args: ProposalInput) -> dict[str, Any]:
        proposal = self._prepare_proposal(args)
        draft = self._draft(proposal)
        if self.closed:
            return draft
        return self.workflow.preview(self.run, proposal).model_dump(mode="json")

    def _validate_saved(self, _args: CaseInput) -> dict[str, Any]:
        def read(tx: Transaction, case: Case) -> Draft:
            if not case.last_draft_id:
                raise WorkflowError(404, "NOT_FOUND", "The case has no saved draft.")
            return self.workflow.store.require(
                f"cases/{case.case_id}/drafts/{case.last_draft_id}", Draft, tx
            )

        draft = self.workflow.read_for_run(self.run, read)
        try:
            return self.workflow.preview(self.run, draft.proposal).model_dump(mode="json")
        except WorkflowError as error:
            if error.conflict.code != "CAPACITY_EXCEEDED":
                raise
            alternatives = self._alternative_slots(draft, error.conflict.resource_ids)
            if not alternatives:
                raise
            raise WorkflowError(
                error.status,
                error.conflict.code,
                error.conflict.message,
                error.conflict.resource_ids,
                facts={**error.conflict.facts, "candidate_slots": alternatives},
            ) from error

    def _alternative_slots(
        self, draft: Draft, identifiers: tuple[str, ...]
    ) -> list[dict[str, object]]:
        def read(tx: Transaction, case: Case) -> list[tuple[Event, int, Resource]]:
            targets = {target.event.event_id: target.event for target in case.targets}
            rows = self.workflow.store.read_many(
                (f"resources/{identifier}" for identifier in identifiers), Resource, tx
            )
            return [
                (targets[plan.event_id], position, row)
                for plan in draft.proposal.plans
                for position, stop in enumerate(plan.stops)
                if stop.slot_id in identifiers
                if (row := rows.get(f"resources/{stop.slot_id}")) is not None
            ]

        result: list[dict[str, object]] = []
        for event, position, resource in self.workflow.read_for_run(self.run, read):
            owner = self.adapters.directory.resolve(resource.department, resource.site)
            now = self.workflow.clock()
            start = max(now, event.pickup_not_before or now)
            if owner is None or start >= event.setup_deadline:
                continue
            stock = self._availability(
                StockLookup(
                    department=resource.department,
                    site_id=resource.site,
                    event_id=event.event_id,
                    category=resource.category,
                    pickup=Window(start=start, end=event.setup_deadline),
                    channel=owner[0].channel,
                )
            )
            for offer in stock.offers[:8]:
                if not offer.slot or not offer.available_quantity:
                    continue
                plans = []
                for plan in draft.proposal.plans:
                    if plan.event_id == event.event_id:
                        stops = list(plan.stops)
                        stops[position] = stops[position].model_copy(
                            update={"slot_id": offer.resource_id, "window": offer.slot}
                        )
                        plan = plan.model_copy(update={"stops": tuple(stops)})
                    plans.append(plan)
                try:
                    preview = self.workflow.preview(
                        self.run, draft.proposal.model_copy(update={"plans": tuple(plans)})
                    )
                except WorkflowError as error:
                    if error.status != 409:
                        raise
                    continue
                result.append(
                    {
                        "event_id": event.event_id,
                        "stop_index": position,
                        "slot_id": offer.resource_id,
                        "ready_at": next(
                            itinerary.ready_at.isoformat()
                            for itinerary in preview.itineraries
                            if itinerary.event_id == event.event_id
                        ),
                    }
                )
                if len(result) >= 4:
                    return result
        return result

    def _operator(self, args: Inquiry) -> dict[str, Any]:
        def previous(tx: Transaction, case: Case) -> OperatorRequest | None:
            if case.last_operator_id is None:
                return None
            row = self.workflow.store.require(
                f"operator_requests/{case.last_operator_id}", OperatorRequest, tx
            )
            if (row.event_id, row.asset_id, row.department, row.site, row.window) == (
                args.event_id,
                args.asset_id,
                args.department,
                args.site_id,
                args.pickup,
            ):
                return row
            return None

        existing = self.workflow.read_for_run(self.run, previous)
        if existing is not None:
            return existing.model_dump(mode="json", exclude={"operator_id", "reason"})
        result = self.adapters.inquire(self.run, args, args.asset_id)
        self.closed = result.status == "pending"
        return result.model_dump(mode="json")

    def _submit(self, args: ProposalInput) -> dict[str, object]:
        proposal = self._prepare_proposal(args)
        draft = self._draft(proposal)
        if self.closed:
            return draft
        revision = self.workflow.propose(self.run, proposal, retrieved_only=True)
        self.closed = True
        return {"state": "awaiting_review", "revision_id": revision.revision_id}

    def _citations(
        self, case: Case, tx: Transaction, identifiers: tuple[str, ...]
    ) -> tuple[Citation, ...]:
        policy = self.workflow.store.require("policies/active", Policy, tx)
        missing = [
            identifier
            for identifier in identifiers
            if identifier not in policy.evidence
            or case.retrieved_citations.get(identifier) != policy.evidence[identifier]
        ]
        if missing:
            raise WorkflowError(
                422,
                "UNRETRIEVED_EVIDENCE",
                "Retrieve the exact requested evidence first.",
                facts={"evidence_ids": missing},
            )
        return tuple(policy.evidence[identifier] for identifier in dict.fromkeys(identifiers))

    def _submit_managed(self, args: ManagedProposal) -> dict[str, object]:
        def read(tx: Transaction, case: Case) -> Proposal:
            targets = {target.event.event_id: target for target in case.targets}
            slots = self.workflow.store.read_many(
                (f"resources/{stop.slot_id}" for route in args.routes for stop in route.stops),
                Resource,
                tx,
            )
            plans = []
            for route in args.routes:
                event_id = route.event_id or (next(iter(targets)) if len(targets) == 1 else "")
                if event_id not in targets:
                    raise WorkflowError(
                        422, "INVALID_EVENT", "Select one event assigned to this case."
                    )
                reservation_id = targets[event_id].reservation_id
                stops = []
                for choice in route.stops:
                    slot = slots.get(f"resources/{choice.slot_id}")
                    if not slot or not slot.slot:
                        raise WorkflowError(422, "INVALID_SLOT", "Select a managed pickup slot.")
                    stops.append(
                        Stop(
                            site=slot.site,
                            slot_id=slot.resource_id,
                            window=slot.slot,
                            selections=choice.selections,
                        )
                    )
                plans.append(
                    Plan(
                        event_id=event_id,
                        reservation_id=reservation_id,
                        stops=tuple(stops),
                        retain_collected=route.retain_collected,
                    )
                )
            return Proposal(
                plans=tuple(plans),
                citations=self._citations(case, tx, args.evidence_ids),
                assumptions=(args.assumption,) if args.assumption else (),
            )

        proposal = self.workflow.read_for_run(self.run, read)
        return self._submit(ProposalInput(proposal=proposal))

    def _revise_pickups(self, args: RevisePickups) -> dict[str, object]:
        def read(tx: Transaction, case: Case) -> Proposal:
            store = self.workflow.store
            prefix = f"cases/{case.case_id}"
            if case.current_revision_id:
                base = store.require(
                    f"{prefix}/revisions/{case.current_revision_id}", Revision, tx
                ).proposal
            elif case.last_draft_id:
                base = store.require(f"{prefix}/drafts/{case.last_draft_id}", Draft, tx).proposal
            else:
                raise WorkflowError(404, "NOT_FOUND", "Start with a candidate before revising it.")

            slots = store.read_many(
                (f"resources/{change.slot_id}" for change in args.changes), Resource, tx
            )
            by_event = {plan.event_id: plan for plan in base.plans}
            locations = {(change.event_id, change.stop_index) for change in args.changes}
            if len(locations) != len(args.changes):
                raise WorkflowError(422, "DUPLICATE_STOP", "Change each existing stop once.")
            for change in args.changes:
                plan = by_event.get(change.event_id)
                slot = slots.get(f"resources/{change.slot_id}")
                if (
                    plan is None
                    or change.stop_index >= len(plan.stops)
                    or not slot
                    or not slot.slot
                ):
                    raise WorkflowError(
                        422,
                        "INVALID_PICKUP_CHANGE",
                        "Choose an existing stop and managed slot.",
                    )
                steps = list(plan.stops)
                steps[change.stop_index] = Stop(
                    site=slot.site,
                    slot_id=slot.resource_id,
                    window=slot.slot,
                    selections=change.selections or steps[change.stop_index].selections,
                )
                by_event[plan.event_id] = plan.model_copy(update={"stops": tuple(steps)})

            for event_id in {change.event_id for change in args.changes}:
                plan = by_event[event_id]
                if all(stop.slot_id is not None for stop in plan.stops):
                    # Apply original stop indexes before sorting the revised fixed windows.
                    ordered = tuple(sorted(plan.stops, key=lambda stop: stop.window.start))
                    by_event[event_id] = plan.model_copy(update={"stops": ordered})

            citations = {citation.evidence_id: citation for citation in base.citations}
            citations.update(
                (citation.evidence_id, citation)
                for citation in self._citations(case, tx, args.additional_evidence_ids)
            )
            return Proposal(
                plans=tuple(by_event.values()),
                citations=tuple(citations.values()),
                assumptions=(args.assumption,) if args.assumption else base.assumptions,
                escalated_event_ids=base.escalated_event_ids,
            )

        proposal = self.workflow.read_for_run(self.run, read)
        return self._submit(ProposalInput(proposal=proposal))

    def _escalate(self, args: Escalation) -> dict[str, str]:
        self.workflow.finish_run(self.run, args.reason)
        self.closed = True
        return {"state": "escalated"}
