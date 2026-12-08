"""Load and seed a validated campus catalog in an isolated Firestore emulator."""

import argparse
import json
import logging
import os
from pathlib import Path
from urllib.parse import urlsplit

from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client, Transaction
from pydantic import Field

from campus_reuse_desk.adapters.directory import Directory
from campus_reuse_desk.contracts.common import Id, Record
from campus_reuse_desk.retrieval.policy_index import Corpus
from campus_reuse_desk.workflow.models import Policy, Resource
from campus_reuse_desk.workflow.store import Store, key

logger = logging.getLogger(__name__)
_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})


class Campus(Record):
    """Coherent directory, rules and stock with imported policy references."""

    version: Id
    directory: Directory
    policy: Policy
    resources: tuple[Resource, ...] = Field(min_length=1, max_length=250)

    @classmethod
    def load(cls, path: Path, corpus: Corpus) -> "Campus":
        """Validate references, ownership and fixture data before a Firestore write."""
        raw = json.loads(path.read_bytes())
        raw["policy"]["sources"] = {doc.doc_id: doc.version for doc in corpus.documents}
        raw["policy"]["evidence"] = corpus.citations()
        campus = cls.model_validate(raw)
        if not (
            campus.version == corpus.version == campus.policy.version == campus.directory.version
        ):
            raise ValueError("Directory, rules, and corpus must refer to the same release.")
        if len({row.resource_id for row in campus.resources}) != len(campus.resources):
            raise ValueError("Campus stock identifiers must be unique.")
        required = set(campus.policy.required_evidence)
        required.update(
            value
            for value in (campus.policy.partial_evidence, campus.policy.priority_evidence)
            if value
        )
        if campus.policy.presentation is not None:
            required.update(
                (
                    campus.policy.presentation.bundle_evidence_id,
                    campus.policy.presentation.substitute_evidence_id,
                )
            )
        for department in campus.directory.departments:
            for site in department.locations:
                required.update(site.evidence_ids)
        if not required.issubset(campus.policy.evidence):
            raise ValueError("An authoritative rule references missing policy evidence.")
        return campus.model_copy(
            update={"resources": tuple(campus._owned(row) for row in campus.resources)}
        )

    def _owned(self, row: Resource) -> Resource:
        owner = self.directory.resolve(row.department, row.site)
        if owner is None or row.category not in owner[1].categories:
            raise ValueError(
                f"Stock {row.resource_id} is outside its declared department location."
            )
        department, site = owner
        if (row.operator_id is not None) != (
            department.channel == "operator_queue" and row.kind != "pickup"
        ):
            raise ValueError(f"Stock {row.resource_id} has an inconsistent operator assignment.")
        return row.model_copy(
            update={
                "pickup_address": site.address,
                "evidence_ids": site.evidence_ids,
                "handoff_minutes": site.handoff_minutes if row.kind != "pickup" else 0,
                "requires_prior": site.requires_prior if row.kind != "pickup" else (),
                "slot_required": site.slot_required and row.kind != "pickup",
            }
        )


def seed_evaluation(client: Client, campus: Campus) -> None:
    """Create catalog records only in a named loopback demo database."""
    endpoint = urlsplit("//" + (client._emulator_host or ""))
    if (
        endpoint.hostname not in _LOOPBACK
        or endpoint.port is None
        or not client.project.startswith("demo-")
        or client._database == "(default)"
    ):
        raise ValueError(
            "Synthetic seeding requires a named demo database on the loopback emulator."
        )
    store = Store(client)

    def seed(tx: Transaction) -> None:
        store.create(tx, "policies/active", campus.policy)
        for row in campus.resources:
            store.create(tx, f"resources/{row.resource_id}", row)

    store.atomic(seed)


def main() -> None:
    """Seed one caller-selected local demo database from the checked-in release."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--campus", type=Path, default=Path("fixtures/campus/v1/campus.json"))
    parser.add_argument("--policies", type=Path, default=Path("policies/documents-v1.json"))
    args = parser.parse_args()
    endpoint = urlsplit("//" + os.environ.get("FIRESTORE_EMULATOR_HOST", ""))
    if endpoint.hostname not in _LOOPBACK or endpoint.port is None:
        parser.error("Set FIRESTORE_EMULATOR_HOST to a loopback emulator.")
    campus = Campus.load(args.campus, Corpus.load(args.policies))
    credentials = AnonymousCredentials()  # type: ignore[no-untyped-call]  # SDK constructor.
    client = Client(project=key(args.project), database=key(args.database), credentials=credentials)
    try:
        seed_evaluation(client, campus)
    finally:
        client.close()  # type: ignore[no-untyped-call]  # SDK cleanup lacks an annotation.
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info(
        json.dumps(
            {
                "event": "campus_seeded",
                "version": campus.version,
                "resources": len(campus.resources),
            }
        )
    )


if __name__ == "__main__":
    main()
