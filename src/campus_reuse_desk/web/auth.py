"""Resolve configured application grants and protect browser writes."""

from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated

from fastapi import Request
from pydantic import AwareDatetime, Field, StringConstraints

from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.workflow.models import Actor, Label, Role, WorkflowError

COOKIE = "campus_reuse_session"
TokenDigest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class Grant(Record):
    """An expiring grant with an identity and roles assigned by the operator."""

    digest: TokenDigest
    actor_id: Id
    display_name: Label
    roles: frozenset[Role] = Field(min_length=1)
    departments: frozenset[Id] = frozenset()
    expires_at: AwareDatetime

    def actor(self) -> Actor:
        """Derive the human principal from trusted grant configuration."""
        return Actor(self.actor_id, self.roles, self.departments)


def digest(token: str) -> str:
    """Return the verifier to store in server-side settings."""
    return sha256(token.encode("utf-8")).hexdigest()


def csrf_for(token: str) -> str:
    """Bind the required CSRF header to an opaque, high entropy session token."""
    return digest("campus-csrf-v1:" + token)


class Auth:
    """Authenticate configured opaque tokens without persisting raw tokens on the server."""

    def __init__(self, grants: tuple[Grant, ...]) -> None:
        self.grants = {grant.digest: grant for grant in grants}
        if len(self.grants) != len(grants):
            raise ValueError("Application grants must have distinct token digests.")

    def authenticate(
        self, request: Request, *, bearer_only: bool = False, form_csrf: str = ""
    ) -> tuple[Grant, str]:
        """Resolve a bearer or cookie and enforce CSRF for browser writes."""
        authorization = request.headers.get("Authorization")
        if authorization is not None or bearer_only:
            scheme, _, token = (authorization or "").partition(" ")
            if scheme.casefold() != "bearer":
                raise WorkflowError(
                    401, "SESSION_REQUIRED", "An active application session is required."
                )
        else:
            token = request.cookies.get(COOKIE, "")
        grant = self.grants.get(digest(token)) if 32 <= len(token) <= 256 else None
        if grant is None or grant.expires_at <= datetime.now(UTC):
            raise WorkflowError(
                401, "SESSION_REQUIRED", "An active application session is required."
            )
        if authorization is None and request.method not in {"GET", "HEAD", "OPTIONS"}:
            header = request.headers.get("X-CSRF-Token", form_csrf)
            if not header.isascii() or not compare_digest(header, csrf_for(token)):
                raise WorkflowError(403, "CSRF_REQUIRED", "This session write needs a CSRF token.")
        return grant, token
