"""Read API credentials and infrastructure options from operator settings."""

from pathlib import Path
from typing import Annotated, Self

from pydantic import AwareDatetime, Field, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from campus_reuse_desk.contracts.common import Id
from campus_reuse_desk.web.auth import Grant
from campus_reuse_desk.workflow.models import Role

ProjectId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")]
DatabaseId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{2,61}[a-z0-9]$")]


class FirestoreSettings(BaseSettings):
    """Require a project and a named database before opening a Firestore client."""

    model_config = SettingsConfigDict(env_prefix="CAPSTONE_")

    gcp_project: ProjectId
    firestore_database: DatabaseId


class RuntimeSettings(FirestoreSettings):
    """Require explicit HTTP grants and keep demo controls local."""

    grants: tuple[Grant, ...] = Field(min_length=1)
    reviewer_id: Id
    staff_ids: tuple[Id, ...] = ()
    campus_path: Path = Path("fixtures/campus/v1/campus.json")
    policy_path: Path = Path("policies/documents-v1.json")
    hermes_python: Path = Path("/opt/hermes/.venv/bin/python")
    hermes_root: Path = Path("/opt/hermes")
    hermes_runner: Path = Path("/opt/capstone/hermes-runner/run_planning.py")
    hermes_model: Id = "gpt-5.6-sol"
    hermes_read_only_auth: bool = False
    hermes_timeout: int = Field(default=110, ge=20, le=240)
    poll_seconds: float = Field(default=1.0, ge=0.2, le=10.0)
    demo_start: AwareDatetime | None = None
    local_http_cookies: bool = False

    @model_validator(mode="after")
    def valid_grants(self) -> Self:
        """Require the configured routing IDs to match explicit grants."""
        if not any(
            grant.actor_id == self.reviewer_id and Role.REVIEWER in grant.roles
            for grant in self.grants
        ):
            raise ValueError("The assigned reviewer needs a reviewer grant.")
        if not set(self.staff_ids).issubset(
            {grant.actor_id for grant in self.grants if Role.STAFF in grant.roles}
        ):
            raise ValueError("Every assigned staff member needs a staff grant.")
        if self.local_http_cookies and self.demo_start is None:
            raise ValueError("Insecure HTTP cookies are only available in the local demo.")
        return self
