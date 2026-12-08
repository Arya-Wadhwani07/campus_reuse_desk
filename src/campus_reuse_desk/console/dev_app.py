"""Serve the local fixture console independently of the Cloud Run entry point."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from campus_reuse_desk.console.fixture import FixtureData, FixtureGateway, FixtureSession
from campus_reuse_desk.console.gateway import ConsoleGateway
from campus_reuse_desk.console.routes import ROOT, create_router
from campus_reuse_desk.workflow.models import Role

COOKIE = "campus_fixture_session"
FIXTURES = Path("fixtures/contracts/v1")


def create_app(*, interval: float = 3.0) -> FastAPI:
    """Load fixture data and create a development app bound to local browser sessions."""
    data = FixtureData.load(FIXTURES)
    sessions: dict[str, FixtureSession] = {}
    app = FastAPI(title="Campus Reuse Desk · Development fixture", docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.mount("/console/static", StaticFiles(directory=ROOT / "static"), name="console_static")

    @app.middleware("http")
    async def fixture_session(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path.startswith("/console/static/"):
            return await call_next(request)
        identifier = request.cookies.get(COOKIE, "")
        fresh = identifier not in sessions
        if fresh:
            identifier = uuid4().hex
            sessions[identifier] = FixtureSession()
        request.state.fixture = sessions[identifier]
        response = await call_next(request)
        if fresh:
            response.set_cookie(COOKIE, identifier, httponly=True, samesite="strict")
        return response

    def browser(request: Request) -> FixtureSession:
        session: FixtureSession = request.state.fixture
        return session

    def gateway(request: Request) -> ConsoleGateway:
        return FixtureGateway(data, browser(request), interval)

    @app.get("/", include_in_schema=False)
    def index() -> RedirectResponse:
        return RedirectResponse("/console/cases")

    @app.post("/console/fixtures/role", include_in_schema=False, name="fixture_role")
    def select_role(request: Request, role: Annotated[Role, Form()]) -> RedirectResponse:
        browser(request).role = role
        return RedirectResponse("/console/cases", status_code=303)

    @app.post("/console/fixtures/replay", include_in_schema=False, name="fixture_replay")
    def restart_replay(request: Request, case_id: Annotated[str, Form()]) -> RedirectResponse:
        if case_id not in {data.allocation.case_id, data.recovery.case_id}:
            return RedirectResponse("/console/cases", status_code=303)
        browser(request).started.pop(case_id, None)
        return RedirectResponse(
            request.url_for("case_detail", case_id=case_id).path, status_code=303
        )

    app.include_router(create_router(gateway, sample=data.sample))
    return app


app = create_app()
