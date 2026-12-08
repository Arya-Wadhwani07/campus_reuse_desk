"""Minimal HTTP application used to validate the backend runtime."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="Campus Reuse Desk",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


class HealthResponse(BaseModel):
    """Report the HTTP process status without contacting its dependencies."""

    status: Literal["ok"] = "ok"


@app.get("/health")
def health() -> HealthResponse:
    """Return liveness without performing cloud reads or writes."""
    return HealthResponse()
