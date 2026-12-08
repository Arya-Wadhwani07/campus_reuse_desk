"""Bind the same-origin console to trusted application grants and service methods."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from campus_reuse_desk.console.gateway import CaseWorkspace
from campus_reuse_desk.console.routes import ROOT, create_router
from campus_reuse_desk.contracts.api import (
    CaseView,
    DemoCommand,
    DemoResult,
    DisruptionRequest,
    Intake,
    InventoryRow,
    LoanRequest,
    OperatorView,
    RevisionView,
    SessionView,
)
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.web.api.service import ApiService
from campus_reuse_desk.web.auth import COOKIE, Auth, Grant, csrf_for
from campus_reuse_desk.workflow.models import (
    Actor,
    Case,
    OperatorDecision,
    OperatorRequest,
    Receipt,
    ReviewDecision,
    ReviewResult,
    Role,
    TimelineEvent,
    WorkflowError,
)

PRIVATE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class LiveGateway:
    """Read and write through the same actor-scoped service as API v1."""

    def __init__(self, service: ApiService, grant: Grant, session_token: str) -> None:
        self.service = service
        self.actor: Actor = grant.actor()
        self.session = SessionView(
            actor_id=grant.actor_id,
            display_name=grant.display_name,
            roles=tuple(sorted(grant.roles)),
            csrf_token=csrf_for(session_token),
            allowed_demo_actions=("reset_fixture",)
            if service.demo is not None
            and Role.STAFF in grant.roles
            and grant.actor_id in service.assignment.staff_ids
            else (),
        )

    def list_cases(self) -> tuple[CaseView, ...]:
        """Project only cases assigned to this actor."""
        return self.service.cases(self.actor, None).cases

    def workspace(self, case_id: str, after: int = 0) -> CaseWorkspace | None:
        """Project current status and populate detail only on a new cursor or full page."""
        try:
            case = self.service.workflow.case(self.actor, case_id)
        except WorkflowError as error:
            if error.status == 404:
                return None
            raise
        page = self.service.timeline(self.actor, case_id, after)
        if page.next_after > case.event_seq:
            case = self.service.workflow.case(self.actor, case_id)
        view = self.service.case_view(self.actor, case)
        if after and page.next_after == after:
            return CaseWorkspace(view, (), after)
        current = self._revision(case, view.current_revision_id)
        previous_id = view.previous_revision_id
        if previous_id is None and current is not None:
            previous_id = current.previous_revision_id
            if previous_id is None and case.first_draft_id != current.revision_id:
                previous_id = case.first_draft_id
        previous = self._revision(case, previous_id)
        loans = tuple(self.service.views.loan(row) for row in self.service.views.reservations(case))
        operator_id = case.pending_operator_id or case.last_operator_id
        operator = (
            self.service.workflow.store.read(f"operator_requests/{operator_id}", OperatorRequest)
            if operator_id
            else None
        )
        receipt = _receipt(page.events)
        if case.state == "committed" and receipt is None and after:
            receipt = _receipt(self.service.timeline(self.actor, case_id, 0).events)
        inventory: tuple[InventoryRow, ...] = ()
        if case.state == "committed" and self.actor.roles.intersection({Role.STAFF, Role.REVIEWER}):
            inventory = self.service.inventory(self.actor, case_id).items
        return CaseWorkspace(
            view,
            page.events,
            page.next_after,
            loans=loans,
            deadlines=tuple((row.event.event_id, row.event.setup_deadline) for row in case.targets),
            fixture_version=(
                self.service.demo.selected()
                if self.service.demo is not None and view.allowed_actions
                else None
            ),
            current=current,
            previous=previous,
            evidence=self._sections(case, current, previous),
            inventory=inventory,
            receipt=receipt,
            operator=self.service.views.operator(operator)
            if operator and operator.case_id == case_id
            else None,
        )

    def _revision(self, case: Case, revision_id: str | None) -> RevisionView | None:
        return self.service.views.revision(case, revision_id) if revision_id else None

    def _sections(self, case: Case, *revisions: RevisionView | None) -> tuple[Evidence, ...]:
        ids = dict.fromkeys(
            [
                *case.retrieved_citations,
                *(
                    citation.evidence_id
                    for revision in revisions
                    if revision is not None
                    for citation in revision.citations
                ),
            ]
        )
        sections = []
        for key in ids:
            try:
                sections.append(self.service.section(self.actor, case.case_id, key))
            except WorkflowError as error:
                if error.status != 404:
                    raise
        return tuple(sections)

    def submit_loan(self, command: LoanRequest) -> Intake:
        """Queue a valid request in Firestore."""
        return self.service.request_loan(self.actor, command)

    def report_disruption(self, command: DisruptionRequest) -> Intake:
        """Derive affected loans and queue a staff-authorized disruption."""
        return self.service.report(self.actor, command)

    def review(self, case_id: str, command: ReviewDecision) -> ReviewResult:
        """Use the same review transaction as the JSON API."""
        return self.service.review(self.actor, case_id, command)

    def operator_queue(self) -> tuple[OperatorView, ...]:
        """List only the current operator's assigned requests."""
        return self.service.operators(self.actor).requests

    def decide_handoff(self, request_id: str, command: OperatorDecision) -> OperatorView:
        """Apply the same operator checks as the JSON API."""
        return self.service.views.operator(
            self.service.workflow.decide_operator(self.actor, request_id, command)
        )

    def demo_action(self, command: DemoCommand) -> DemoResult:
        """Invoke only the evaluation controls configured for the deployment."""
        if self.service.demo is None:
            raise WorkflowError(404, "NOT_FOUND", "Fixture controls are unavailable.")
        return self.service.demo.execute(self.actor, command)


def _receipt(events: tuple[TimelineEvent, ...]) -> Receipt | None:
    for event in reversed(events):
        if event.kind == "loan_committed":
            return Receipt.model_validate(
                {
                    "commit_id": event.data["commit_id"],
                    "committed_at": event.occurred_at,
                    "loan_ids": event.data["loan_ids"],
                }
            )
    return None


def mount_console(app: FastAPI, service: ApiService, auth: Auth, *, secure_cookies: bool) -> None:
    """Mount the protected console alongside API v1 and its existing session exchange."""
    templates = Jinja2Templates(directory=Path(ROOT) / "templates")
    app.mount("/console/static", StaticFiles(directory=ROOT / "static"), name="console_static")

    async def gateway(request: Request) -> LiveGateway:
        csrf = ""
        if request.method == "POST":
            values = await request.form(max_fields=100, max_files=0)
            field = values.get("_csrf", "")
            csrf = field if isinstance(field, str) else ""
        grant, token = auth.authenticate(request, form_csrf=csrf)
        return LiveGateway(service, grant, token)

    @app.get("/console/sign-in", response_class=HTMLResponse, name="console_sign_in")
    def sign_in(request: Request) -> Response:
        return templates.TemplateResponse(
            request=request, name="sign_in.html", context={}, headers=PRIVATE_HEADERS
        )

    @app.post("/console/sign-out", name="console_sign_out")
    def sign_out(request: Request, csrf: Annotated[str, Form(alias="_csrf")]) -> Response:
        auth.authenticate(request, form_csrf=csrf)
        response = RedirectResponse(request.url_for("console_sign_in").path, status_code=303)
        response.delete_cookie(
            COOKIE, path="/", secure=secure_cookies, httponly=True, samesite="strict"
        )
        return response

    app.include_router(
        create_router(gateway, authenticated=True, demo_enabled=service.demo is not None)
    )
