"""Validate the versioned directory of department-owned pickup sites."""

from typing import Literal, Self

from pydantic import Field, model_validator

from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.contracts.policy import Title

Channel = Literal["inventory_api", "media_portal", "logistics_portal", "operator_queue"]


class Location(Record):
    """The department's pickup entrance and authoritative handoff rules."""

    site_id: Id
    label: Title
    address: Title
    categories: tuple[Id, ...] = Field(min_length=1)
    evidence_ids: tuple[Id, ...]
    handoff_minutes: int = Field(ge=0, le=120, strict=True)
    slot_required: bool
    requires_prior: tuple[Id, ...]


class Department(Record):
    """A department's channel, version and associated locations."""

    department: Id
    name: Title
    channel: Channel
    version: Id
    locations: tuple[Location, ...] = Field(min_length=1)


class Directory(Record):
    """The approved source of department ownership and routing."""

    version: Id
    departments: tuple[Department, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_ownership(self) -> Self:
        """Prevent ambiguous department and channel routing."""
        if len({row.department for row in self.departments}) != len(self.departments):
            raise ValueError("Department identifiers must be unique.")
        if len({row.channel for row in self.departments}) != len(self.departments):
            raise ValueError("Each department requires a distinct channel.")
        for row in self.departments:
            if len({site.site_id for site in row.locations}) != len(row.locations):
                raise ValueError("Pickup locations must be unique within a department.")
        return self

    def resolve(self, department: str, site_id: str) -> tuple[Department, Location] | None:
        """Find the exact department-location pair, including shared buildings."""
        for row in self.departments:
            if row.department == department:
                return next(
                    ((row, site) for site in row.locations if site.site_id == site_id), None
                )
        return None

    def candidates(self, category: str) -> tuple[tuple[Department, Location], ...]:
        """List the owned channels and locations offering the requested category."""
        return tuple(
            (department, site)
            for department in self.departments
            for site in department.locations
            if category in site.categories
        )
