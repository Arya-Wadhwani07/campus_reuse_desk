"""Expose validated, run-bound tools to the Hermes process."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import Any

from google.cloud.firestore import Transaction
from pydantic import ValidationError

from campus_reuse_desk.adapters.availability import Availability, DepartmentAdapters
from campus_reuse_desk.contracts.agent import (
    CaseInput,
    Escalation,
    Inquiry,
    PolicyInput,
    ProposalInput,
    ReservationInput,
    StockBatch,
    StockLookup,
)
from campus_reuse_desk.contracts.common import Record
from campus_reuse_desk.contracts.policy import Evidence, SearchQuery
from campus_reuse_desk.retrieval.policy_index import PolicyIndex
from campus_reuse_desk.workflow.models import (
    Case,
    Draft,
    OperatorRequest,
    PlanningRun,
    Policy,
    ProposalDraft,
    Revision,
    WorkflowError,
)
from campus_reuse_desk.workflow.service import Workflow

TOOLSET = "campus-reuse-planning"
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
    "submit_proposal": (ProposalInput, "Submit a validated comparison for an assigned human."),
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
        self.checked: list[ProposalDraft] = []
        self._handlers: dict[str, Callable[[Any], Any]] = {
            "read_case": self._context,
            "read_affected_reservation": lambda args: self.workflow.affected_reservation(
                run, args.reservation_id
            ).model_dump(mode="json"),
            "search_policy": self._search,
            "read_department_stock": self._stock,
            "save_draft": self._draft,
            "validate_itinerary": self._validate,
            "request_operator": self._operator,
            "submit_proposal": self._submit,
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
            if error.status == 409 and name in {"validate_itinerary", "submit_proposal"}:
                if error.conflict.code not in {"RUN_INACTIVE", "PREVIEW_REQUIRED"}:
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
            "request_operator": ("request_id", "status", "state"),
            "validate_itinerary": ("ordering_key",),
        }.get(name, ())
        return {key: result[key] for key in keys if key in result}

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
                "targets": [row.model_dump(mode="json") for row in case.targets],
                "directory": self.adapters.directory.model_dump(mode="json"),
                "travel": [row.model_dump(mode="json") for row in policy.travel],
                "required_evidence": policy.required_evidence,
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
        return handlers[query.channel](self.run, query)

    def _stock(self, args: StockBatch) -> list[dict[str, Any]]:
        with ThreadPoolExecutor(max_workers=3) as pool:
            return [
                row.model_dump(mode="json") for row in pool.map(self._availability, args.lookups)
            ]

    def _draft(self, args: ProposalInput) -> dict[str, object]:
        draft = self.workflow.draft(self.run, args.to_proposal())
        case = self.workflow.store.require(f"cases/{self.run.case_id}", Case)
        self.closed = case.demo_checkpoint == "paused"
        return {"revision_id": draft.revision_id, "paused": self.closed}

    def _validate(self, args: ProposalInput) -> dict[str, Any]:
        if any(stop.slot_id == "annex-0915" for plan in args.proposal.plans for stop in plan.stops):
            case = self.workflow.read_for_run(self.run, lambda _tx, row: row)
            if case.demo_checkpoint == "armed":
                return self._draft(args)
        preview = self.workflow.preview(self.run, args.to_proposal())
        self.checked.append(args.proposal)
        return preview.model_dump(mode="json")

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
        if args.proposal not in self.checked:
            raise WorkflowError(409, "PREVIEW_REQUIRED", "Validate this exact candidate first.")
        revision = self.workflow.propose(self.run, args.to_proposal(), retrieved_only=True)
        self.closed = True
        return {"state": "awaiting_review", "revision_id": revision.revision_id}

    def _escalate(self, args: Escalation) -> dict[str, str]:
        self.workflow.finish_run(self.run, args.reason)
        self.closed = True
        return {"state": "escalated"}
