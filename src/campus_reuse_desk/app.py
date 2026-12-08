"""Host liveness, the role-scoped API, and the durable planning worker."""

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from time import monotonic

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from google.api_core.exceptions import Aborted, DeadlineExceeded, RetryError, ServiceUnavailable
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from campus_reuse_desk.adapters.availability import DepartmentAdapters
from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.console.live import mount_console
from campus_reuse_desk.orchestration.hermes import HermesDriver
from campus_reuse_desk.orchestration.worker import Worker
from campus_reuse_desk.retrieval.policy_index import Corpus, PolicyIndex
from campus_reuse_desk.settings import RuntimeSettings
from campus_reuse_desk.web.api.demo import Demo
from campus_reuse_desk.web.api.routes import api_router, error_response
from campus_reuse_desk.web.api.service import ApiService
from campus_reuse_desk.web.auth import Auth
from campus_reuse_desk.workflow.models import Assignment, WorkflowError
from campus_reuse_desk.workflow.service import Workflow

logger = logging.getLogger(__name__)


def _error(status: int, code: str, message: str, details: dict[str, object]) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else {}
    return JSONResponse(
        status_code=status,
        content=error_response(code, message, details).model_dump(mode="json"),
        headers=headers,
    )


class HealthResponse(BaseModel):
    """Liveness without a dependency round trip."""

    status: str = "ok"


def create_app(
    service: ApiService | None = None,
    auth: Auth | None = None,
    worker: Worker | None = None,
    *,
    poll_seconds: float = 1.0,
    secure_cookies: bool = True,
    prepare: Callable[[], None] | None = None,
    release: Callable[[], None] | None = None,
) -> FastAPI:
    """Build the API using one configured set of server dependencies."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        stopping = asyncio.Event()

        async def poll() -> None:
            assert worker is not None
            while not stopping.is_set():
                try:
                    if await asyncio.to_thread(worker.tick):
                        continue
                except (Aborted, DeadlineExceeded, RetryError, ServiceUnavailable, WorkflowError):
                    logger.warning("%s", json.dumps({"event": "planning_queue_unavailable"}))
                except Exception:
                    logger.error("%s", json.dumps({"event": "planning_queue_failed"}))
                try:
                    await asyncio.wait_for(stopping.wait(), timeout=poll_seconds)
                except TimeoutError:
                    continue

        if prepare is not None:
            await asyncio.to_thread(prepare)
        task = asyncio.create_task(poll()) if worker is not None else None
        try:
            yield
        finally:
            stopping.set()
            if task is not None:
                await task
            if release is not None:
                release()

    app = FastAPI(
        title="Campus Reuse Desk",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @app.get("/health")
    def health() -> HealthResponse:
        return HealthResponse()

    @app.middleware("http")
    async def private_response(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if request.url.path.startswith(("/api/", "/console/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(WorkflowError)
    async def workflow_error(request: Request, error: WorkflowError) -> Response:
        if error.status == 401 and request.url.path.startswith("/console/"):
            destination = request.url_for("console_sign_in").path
            if request.headers.get("HX-Request") == "true":
                return Response(status_code=401, headers={"HX-Redirect": destination})
            return RedirectResponse(destination, status_code=303)
        return _error(
            error.status,
            error.conflict.code,
            error.conflict.message,
            {"resource_ids": error.conflict.resource_ids, **error.conflict.facts},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        fields = [
            {"path": list(entry["loc"]), "type": entry["type"]} for entry in error.errors()[:24]
        ]
        return _error(422, "INVALID_PAYLOAD", "Check the request fields.", {"fields": fields})

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, error: HTTPException) -> JSONResponse:
        return _error(error.status_code, "HTTP_ERROR", "The HTTP request could not be served.", {})

    async def store_error(_request: Request, _error_value: Exception) -> JSONResponse:
        return _error(503, "STORE_UNAVAILABLE", "Firestore is temporarily unavailable.", {})

    for failure in (Aborted, DeadlineExceeded, RetryError, ServiceUnavailable):
        app.add_exception_handler(failure, store_error)
    if service is not None and auth is not None:
        app.include_router(api_router(service, auth, secure_cookies=secure_cookies))
        mount_console(app, service, auth, secure_cookies=secure_cookies)

    return app


def configured_app() -> FastAPI:
    """Load application resources only for a configured runtime."""
    if os.environ.get("CAPSTONE_API_ENABLED", "").lower() not in {"true", "1"}:
        return create_app()
    settings = RuntimeSettings()
    credentials = (
        AnonymousCredentials()  # type: ignore[no-untyped-call]  # SDK constructor.
        if os.environ.get("FIRESTORE_EMULATOR_HOST")
        else None
    )
    client = Client(
        project=settings.gcp_project, database=settings.firestore_database, credentials=credentials
    )
    corpus = Corpus.load(settings.policy_path)
    campus = Campus.load(settings.campus_path, corpus)
    index = PolicyIndex(corpus)
    anchor = monotonic()

    def demo_clock() -> datetime:
        assert settings.demo_start is not None
        return settings.demo_start + timedelta(seconds=monotonic() - anchor)

    workflow = Workflow(client, demo_clock if settings.demo_start is not None else None)
    assignment = Assignment(reviewer_id=settings.reviewer_id, staff_ids=settings.staff_ids)
    demo = Demo(workflow, campus, assignment) if settings.demo_start is not None else None
    service = ApiService(workflow, campus, assignment, corpus.evidence(), demo)
    driver = HermesDriver(
        settings.hermes_python.absolute(),  # Preserve the virtualenv's Python symlink.
        settings.hermes_root.resolve(),
        settings.hermes_runner.resolve(),
        settings.hermes_model,
        settings.hermes_timeout,
        read_only_auth=settings.hermes_read_only_auth,
    )
    worker = Worker(workflow, DepartmentAdapters(workflow, campus.directory), index, driver)

    def release() -> None:
        driver.close()
        index.close()
        client.close()  # type: ignore[no-untyped-call]  # SDK cleanup lacks an annotation.

    return create_app(
        service,
        Auth(settings.grants),
        worker,
        poll_seconds=settings.poll_seconds,
        secure_cookies=not settings.local_http_cookies,
        prepare=driver.prepare,
        release=release,
    )


app = configured_app()
