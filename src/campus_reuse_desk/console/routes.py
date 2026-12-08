"""Render the case workspace, requester form, and incremental timeline."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from campus_reuse_desk.console.forms import (
    display_time,
    fields_from_form,
    fields_from_sample,
    loan_command,
)
from campus_reuse_desk.console.gateway import CaseWorkspace, ConsoleGateway
from campus_reuse_desk.contracts.api import LoanRequest
from campus_reuse_desk.workflow.models import Role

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
    provider: Callable[[Request], ConsoleGateway],
    *,
    sample: LoanRequest | None = None,
) -> APIRouter:
    """Create same-origin console routes around a request-scoped provider."""
    router = APIRouter(prefix="/console")
    templates = Jinja2Templates(directory=ROOT / "templates")
    templates.env.filters["campus_time"] = display_time
    templates.env.globals.update(
        state_labels=STATE_LABELS,
        terminal_states=TERMINAL,
        venues=VENUES,
        equipment=EQUIPMENT,
        fixture_mode=sample is not None,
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
            context={"identity": gateway.session, **context},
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
            intake = gateway.submit_loan(loan_command(values))
        except ValidationError as error:
            return render(
                request, gateway, "new_loan.html", 422, values=values, errors=_form_errors(error)
            )
        path = request.url_for("case_detail", case_id=intake.case_id).path
        return RedirectResponse(path, status_code=303)

    @router.get("/cases/{case_id}", response_class=HTMLResponse, name="case_detail")
    def case_detail(request: Request, gateway: Gateway, case_id: str) -> Response:
        workspace = case_workspace(gateway, case_id)
        return render(request, gateway, "workspace.html", workspace=workspace)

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
