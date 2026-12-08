"""Provide the authenticated browser and terminal JSON routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from campus_reuse_desk.contracts.api import (
    CaseList,
    CaseView,
    DemoCommand,
    DemoResult,
    DisruptionRequest,
    ErrorBody,
    ErrorEnvelope,
    Intake,
    InventoryView,
    LoanList,
    LoanRequest,
    OperatorList,
    OperatorView,
    RevisionView,
    SessionView,
    Timeline,
)
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.web.api.service import ApiService
from campus_reuse_desk.web.auth import COOKIE, Auth, Grant, csrf_for
from campus_reuse_desk.workflow.models import (
    CaseState,
    OperatorDecision,
    ReviewDecision,
    ReviewResult,
    Role,
    WorkflowError,
)


def api_router(service: ApiService, auth: Auth, *, secure_cookies: bool = True) -> APIRouter:
    """Bind endpoints to the configured service and configured session grants."""
    router = APIRouter(prefix="/api/v1")

    def principal(request: Request) -> Grant:
        return auth.authenticate(request)[0]

    # Use a default value here so FastAPI evaluates the closure dependency locally.
    current = Depends(principal)

    def session_view(grant: Grant, token: str) -> SessionView:
        return SessionView(
            actor_id=grant.actor_id,
            display_name=grant.display_name,
            roles=tuple(sorted(grant.roles)),
            allowed_demo_actions=("reset_fixture",)
            if (
                service.demo is not None
                and Role.STAFF in grant.roles
                and grant.actor_id in service.assignment.staff_ids
            )
            else (),
            csrf_token=csrf_for(token),
        )

    @router.get("/session")
    def session(request: Request) -> SessionView:
        grant, token = auth.authenticate(request)
        return session_view(grant, token)

    @router.post("/session")
    def begin_session(request: Request, response: Response) -> SessionView:
        grant, token = auth.authenticate(request, bearer_only=True)
        response.set_cookie(
            COOKIE,
            token,
            secure=secure_cookies,
            httponly=True,
            samesite="strict",
            expires=grant.expires_at,
            path="/",
        )
        return session_view(grant, token)

    @router.delete("/session", status_code=204)
    def end_session(response: Response, grant: Grant = current) -> None:
        response.delete_cookie(
            COOKIE, path="/", secure=secure_cookies, httponly=True, samesite="strict"
        )

    @router.post("/loan-requests", status_code=202)
    def request_loan(command: LoanRequest, grant: Grant = current) -> Intake:
        return service.request_loan(grant.actor(), command)

    @router.post("/disruptions", status_code=202)
    def report(command: DisruptionRequest, grant: Grant = current) -> Intake:
        return service.report(grant.actor(), command)

    @router.get("/cases")
    def cases(state: CaseState | None = None, grant: Grant = current) -> CaseList:
        return service.cases(grant.actor(), state)

    @router.get("/cases/{case_id}")
    def case(case_id: str, grant: Grant = current) -> CaseView:
        actor = grant.actor()
        return service.case_view(actor, service.workflow.case(actor, case_id))

    @router.get("/cases/{case_id}/events")
    def timeline(
        case_id: str, after: Annotated[int, Query(ge=0)] = 0, grant: Grant = current
    ) -> Timeline:
        return service.timeline(grant.actor(), case_id, after)

    @router.get("/cases/{case_id}/revisions/{revision_id}")
    def revision(case_id: str, revision_id: str, grant: Grant = current) -> RevisionView:
        scoped = service.workflow.case(grant.actor(), case_id)
        return service.views.revision(scoped, revision_id)

    @router.get("/cases/{case_id}/evidence/{evidence_id}")
    def evidence(case_id: str, evidence_id: str, grant: Grant = current) -> Evidence:
        return service.section(grant.actor(), case_id, evidence_id)

    @router.get("/cases/{case_id}/loans")
    def loans(case_id: str, grant: Grant = current) -> LoanList:
        return service.loans(grant.actor(), case_id)

    @router.get("/cases/{case_id}/inventory")
    def inventory(case_id: str, grant: Grant = current) -> InventoryView:
        return service.inventory(grant.actor(), case_id)

    @router.post("/cases/{case_id}/review-decisions")
    def review(case_id: str, command: ReviewDecision, grant: Grant = current) -> ReviewResult:
        result = service.workflow.review(grant.actor(), case_id, command)
        if result.outcome == "blocked":
            assert result.conflict is not None
            raise WorkflowError(
                409,
                "STALE_REVISION",
                result.conflict.message,
                result.conflict.resource_ids,
                facts={
                    "revision_id": result.revision_id,
                    "conflict_code": result.conflict.code,
                    **result.conflict.facts,
                },
            )
        return result

    @router.get("/operator-requests")
    def operator_requests(grant: Grant = current) -> OperatorList:
        return service.operators(grant.actor())

    @router.post("/operator-requests/{request_id}/decision")
    def operator_decision(
        request_id: str,
        command: OperatorDecision,
        grant: Grant = current,
    ) -> OperatorView:
        return service.views.operator(
            service.workflow.decide_operator(grant.actor(), request_id, command)
        )

    @router.post("/demo/actions", response_model_exclude_none=True)
    def demo_action(command: DemoCommand, grant: Grant = current) -> DemoResult:
        if service.demo is None:
            raise WorkflowError(404, "NOT_FOUND", "Fixture controls are unavailable.")
        return service.demo.execute(grant.actor(), command)

    return router


def error_response(code: str, message: str, details: dict[str, object]) -> ErrorEnvelope:
    """Create the v1 error envelope without serializing request bodies."""
    return ErrorEnvelope(error=ErrorBody(code=code, message=message, details=details))
