"""Validation primitives shared by contracts and Firestore records."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")]


class Record(BaseModel):
    """Reject unknown fields and keep the validated record immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)
