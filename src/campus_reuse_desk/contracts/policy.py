"""Stable citation identifiers and typed policy rules."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from campus_reuse_desk.contracts.common import Id, Record

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
PolicyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]

Priority = Literal["complete_events", "missing_quantity", "changed_pickups"]


class Citation(Record):
    """Reference to one exact section of a published policy version."""

    evidence_id: Id
    document_id: Id
    section: Title
    version: Id


class Evidence(Citation):
    """Retrieved policy text carried as evidence to a planning run."""

    title: Title
    text: PolicyText

    def citation(self) -> Citation:
        """Strip prose before sending or persisting a citation reference."""
        return Citation(
            evidence_id=self.evidence_id,
            document_id=self.document_id,
            section=self.section,
            version=self.version,
        )


class SearchQuery(Record):
    """Bound both the search input and the number of sections returned."""

    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    limit: Annotated[int, Field(strict=True, ge=1, le=5)] = 3


class PresentationRule(Record):
    """Authoritative required components and allowed substitute for a presentation bundle."""

    request_category: Id
    projector: Id
    screen: Id
    cable: Id
    adapter: Id
    substitute: Id
    allow_substitution: bool
    bundle_evidence_id: Id
    substitute_evidence_id: Id
