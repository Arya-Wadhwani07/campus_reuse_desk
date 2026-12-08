"""Render the case workspace, requester form, and incremental timeline."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from campus_reuse_desk.console.forms import (
    clock_time,
    display_time,
    disruption_command,
    disruption_example,
    fields_from_form,
    fields_from_sample,
    loan_command,
)
from campus_reuse_desk.console.gateway import CaseWorkspace, ConsoleGateway
from campus_reuse_desk.contracts.api import (
    DemoAction,
    DemoCommand,
    DisruptionRequest,
    FixtureVersion,
    LoanRequest,
)
from campus_reuse_desk.workflow.models import OperatorDecision, ReviewDecision, Role, WorkflowError

ROOT = Path(__file__).parent
TERMINAL = frozenset({"committed", "rejected", "escalated"})
STATE_LABELS = {
    "planning": "Planning",
    "replanning": "Replanning",
    "awaiting_operator": "Awaiting operator confirmation",
    "awaiting_review": "Awaiting staff approval",
    "committed": "Loan confirmed",
    "rejected": "Request declined",
    "escalated": "Escalated to staff",
}
FORM_LABELS = {
    "title": "Event title",
    "venue_id": "Venue",
    "loan_start": "Loan starts",
    "setup_deadline": "Setup deadline",
    "loan_end": "Loan ends",
    "pickup_not_before": "Earliest pickup",
    "items": "Equipment",
    "category": "Category",
    "quantity": "Quantity",
    "requirements": "Compatibility requirements",
    "effective_at": "Effective time",
    "reason": "Reason",
    "site_id": "Site ID",
    "asset_id": "Asset ID",
}
VENUES = {
    "venue-hall-a": "Hall A",
    "venue-hall-b": "Hall B",
    "venue-student-center": "Student Center",
}
EQUIPMENT = {
    "tables": "Tables",
    "chairs": "Chairs",
    "presentation_kit": "Presentation kit",
    "projector": "Projector",
    "portable-display": "Portable display",
    "screen": "Screen",
    "cable": "Cable",
    "adapter": "Adapter",
}


def create_router(
    provider: Callable[[Request], ConsoleGateway | Awaitable[ConsoleGateway]],
    *,
    sample: LoanRequest | None = None,
    disruption: DisruptionRequest | None = None,
    authenticated: bool = False,
    demo_enabled: bool = False,
) -> APIRouter:
    """Create same-origin console routes around a request-scoped provider."""
    router = APIRouter(prefix="/console")
    templates = Jinja2Templates(directory=ROOT / "templates")
    templates.env.filters["campus_time"] = display_time
    templates.env.filters["campus_clock"] = clock_time
    templates.env.globals.update(
        state_labels=STATE_LABELS,
        terminal_states=TERMINAL,
        venues=VENUES,
        equipment=EQUIPMENT,
        fixture_mode=sample is not None and not authenticated,
        demo_controls=sample is not None or demo_enabled,
        authenticated=authenticated,
        fixture_roles=tuple(Role),
    )
    Gateway = Annotated[ConsoleGateway, Depends(provider)]

    def render(
        request: Request,
        gateway: ConsoleGateway,
        name: str,
        status: int = 200,
        **context: Any,
    ) -> Response:
        return templates.TemplateResponse(
            request=request,
            name=name,
            context={"identity": gateway.session, "decision_id": uuid4().hex, **context},
            status_code=status,
            headers={"Cache-Control": "no-store"},
        )

    def case_workspace(gateway: ConsoleGateway, case_id: str, after: int = 0) -> CaseWorkspace:
        workspace = gateway.workspace(case_id, after)
        if workspace is None:
            raise HTTPException(404, "This case is unavailable to the current role.")
        return workspace

    @router.get("/cases", response_class=HTMLResponse, name="case_list")
    def case_list(request: Request, gateway: Gateway) -> Response:
        if authenticated and gateway.session.roles == (Role.OPERATOR,):
            return RedirectResponse(request.url_for("operator_queue").path, status_code=303)
        return render(request, gateway, "case_list.html", cases=gateway.list_cases())

    @router.get("/cases/new", response_class=HTMLResponse, name="new_loan")
    def new_loan(request: Request, gateway: Gateway, example: bool = False) -> Response:
        if Role.REQUESTER not in gateway.session.roles:
            return _requester_required(request, gateway)
        values = fields_from_sample(sample) if example and sample is not None else {}
        return render(request, gateway, "new_loan.html", values=values, errors={})

    @router.post("/cases/new", response_class=HTMLResponse)
    async def submit_loan(request: Request, gateway: Gateway) -> Response:
        if Role.REQUESTER not in gateway.session.roles:
            return _requester_required(request, gateway)
        async with request.form(max_files=0, max_fields=100) as form:
            values = fields_from_form(form)
        try:
            intake = await run_in_threadpool(gateway.submit_loan, loan_command(values))
        except ValidationError as error:
            return render(
                request, gateway, "new_loan.html", 422, values=values, errors=_form_errors(error)
            )
        except WorkflowError as error:
            return render(
                request,
                gateway,
                "new_loan.html",
                error.status,
                values=values,
                errors={"form": error.conflict.message},
            )
        path = request.url_for("case_detail", case_id=intake.case_id).path
        return RedirectResponse(path, status_code=303)

    @router.get("/cases/{case_id}", response_class=HTMLResponse, name="case_detail")
    def case_detail(request: Request, gateway: Gateway, case_id: str) -> Response:
        workspace = case_workspace(gateway, case_id)
        return render(request, gateway, "workspace.html", workspace=workspace)

    @router.post("/cases/{case_id}/review", name="review_case")
    def review_case(
        request: Request,
        gateway: Gateway,
        case_id: str,
        revision_id: Annotated[str, Form()],
        decision_id: Annotated[str, Form()],
        decision: Annotated[str, Form()],
        reason: Annotated[str, Form()] = "",
    ) -> Response:
        require_role(gateway, Role.REVIEWER)
        command = _validated(
            ReviewDecision,
            revision_id=revision_id,
            decision_id=decision_id,
            decision=decision,
            reason=reason or None,
        )
        try:
            gateway.review(case_id, command)
        except WorkflowError as error:
            return render(
                request,
                gateway,
                "workspace.html",
                error.status,
                workspace=case_workspace(gateway, case_id),
                action_error=error.conflict,
            )
        return case_redirect(request, case_id)

    @router.get("/operator", response_class=HTMLResponse, name="operator_queue")
    def operator_queue(request: Request, gateway: Gateway) -> Response:
        require_role(gateway, Role.OPERATOR)
        return render(request, gateway, "operator.html", entries=gateway.operator_queue())

    @router.post("/operator/{request_id}/decision", name="console_operator_decision")
    def operator_decision(
        request: Request,
        gateway: Gateway,
        request_id: str,
        decision: Annotated[str, Form()],
        asset_id: Annotated[str, Form()],
        window_start: Annotated[str, Form()],
        reason: Annotated[str, Form()] = "",
    ) -> Response:
        require_role(gateway, Role.OPERATOR)
        command = _validated(
            OperatorDecision,
            decision=decision,
            asset_id=asset_id,
            window_start=window_start,
            reason=reason or None,
        )
        try:
            gateway.decide_handoff(request_id, command)
        except WorkflowError as error:
            return render(
                request,
                gateway,
                "operator.html",
                error.status,
                entries=gateway.operator_queue(),
                action_error=error.conflict,
            )
        return RedirectResponse(request.url_for("operator_queue").path, status_code=303)

    @router.get("/disruptions/new", response_class=HTMLResponse, name="disruption_form")
    def disruption_form(request: Request, gateway: Gateway, example: bool = False) -> Response:
        require_role(gateway, Role.STAFF)
        values = disruption_example(disruption) if example and disruption is not None else {}
        return render(request, gateway, "disruption.html", values=values, errors={})

    @router.post("/disruptions/new", name="submit_disruption")
    def submit_disruption(
        request: Request,
        gateway: Gateway,
        kind: Annotated[str, Form()],
        target: Annotated[str, Form()],
        effective_at: Annotated[str, Form()],
        reason: Annotated[str, Form()],
    ) -> Response:
        require_role(gateway, Role.STAFF)
        values = {"kind": kind, "target": target, "effective_at": effective_at, "reason": reason}
        try:
            intake = gateway.report_disruption(disruption_command(values))
        except ValidationError as error:
            return render(
                request, gateway, "disruption.html", 422, values=values, errors=_form_errors(error)
            )
        except WorkflowError as error:
            return render(
                request,
                gateway,
                "disruption.html",
                error.status,
                values=values,
                errors={"form": error.conflict.message},
            )
        return case_redirect(request, intake.case_id)

    @router.post("/fixtures/actions", name="fixture_action")
    def fixture_action(
        request: Request,
        gateway: Gateway,
        action: Annotated[DemoAction, Form()],
        fixture_version: Annotated[FixtureVersion, Form()],
        case_id: Annotated[str, Form()] = "",
    ) -> Response:
        if sample is None and not demo_enabled:
            raise HTTPException(404)
        require_role(gateway, Role.STAFF)
        command = _validated(
            DemoCommand, action=action, fixture_version=fixture_version, case_id=case_id or None
        )
        try:
            gateway.demo_action(command)
        except WorkflowError as error:
            if case_id:
                return render(
                    request,
                    gateway,
                    "workspace.html",
                    error.status,
                    workspace=case_workspace(gateway, case_id),
                    action_error=error.conflict,
                )
            return render(
                request,
                gateway,
                "case_list.html",
                error.status,
                cases=gateway.list_cases(),
                action_error=error.conflict,
            )
        if case_id:
            return case_redirect(request, case_id)
        return RedirectResponse(request.url_for("case_list").path, status_code=303)

    @router.get("/cases/{case_id}/timeline", response_class=HTMLResponse, name="case_timeline")
    def timeline(
        request: Request, gateway: Gateway, case_id: str, after: int = Query(0, ge=0)
    ) -> Response:
        workspace = case_workspace(gateway, case_id, after)
        return render(request, gateway, "timeline_update.html", workspace=workspace)

    def _requester_required(request: Request, gateway: ConsoleGateway) -> Response:
        return render(
            request,
            gateway,
            "forbidden.html",
            403,
            message="A requester role is required to submit a loan.",
        )

    return router


def _validated[T: BaseModel](model: type[T], **values: object) -> T:
    try:
        return model.model_validate(values)
    except ValidationError as error:
        raise HTTPException(422, "Check the submitted action details.") from error


def require_role(gateway: ConsoleGateway, role: Role) -> None:
    """Return a scoped failure before executing a role-specific application action."""
    if role not in gateway.session.roles:
        raise HTTPException(403, f"The {role.value} role is required.")


def case_redirect(request: Request, case_id: str) -> RedirectResponse:
    """Open the current workspace after a completed action."""
    return RedirectResponse(request.url_for("case_detail", case_id=case_id).path, status_code=303)


def _form_errors(error: ValidationError) -> dict[str, str]:
    errors: dict[str, str] = {}
    for item in error.errors(include_url=False, include_input=False):
        location = item["loc"]
        name = ".".join(map(str, location)) or "form"
        label = FORM_LABELS.get(str(location[-1]), "Equipment") if location else ""
        kind = item["type"]
        if kind in {"datetime_parsing", "datetime_from_date_parsing", "timezone_aware"}:
            message = f"Enter an unambiguous campus date and time for {label.lower()}."
        elif kind == "string_too_short":
            message = f"Enter a value for {label.lower()}."
        elif kind == "string_pattern_mismatch":
            message = f"Choose a valid {label.lower()}."
        elif kind == "int_type":
            message = "Enter a whole number for quantity."
        elif kind in {"greater_than", "less_than_equal"}:
            message = "Enter a quantity between 1 and 10,000."
        else:
            message = item["msg"].removeprefix("Value error, ")
        errors.setdefault(name, message)
    return errors
