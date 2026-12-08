"""Configuration for the backend and its Firestore probe."""

from typing import Annotated

from pydantic import StringConstraints
from pydantic_settings import BaseSettings, SettingsConfigDict

ProjectId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")]
DatabaseId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{2,61}[a-z0-9]$")]


class FirestoreSettings(BaseSettings):
    """Require a project and a named database before opening a Firestore client."""

    model_config = SettingsConfigDict(env_prefix="CAPSTONE_")

    gcp_project: ProjectId
    firestore_database: DatabaseId
