"""Write and independently verify a marker in the configured Firestore database."""

import argparse
import json
import logging
from uuid import UUID, uuid4

from google.api_core.exceptions import GoogleAPICallError
from google.auth.exceptions import DefaultCredentialsError
from google.cloud.firestore import Client
from pydantic import ValidationError

from campus_reuse_desk.settings import FirestoreSettings

COLLECTION = "_capstone_smoke"
PURPOSE = "firestore_checkpoint"
RPC_TIMEOUT_SECONDS = 10
logger = logging.getLogger(__name__)


def _marker(probe_id: str) -> dict[str, str]:
    return {"probe_id": probe_id, "purpose": PURPOSE}


def verify_probe(client: Client, probe_id: str) -> None:
    """Verify an existing marker without repairing or creating it."""
    if UUID(probe_id).hex != probe_id:
        raise ValueError("Probe ID must be a lowercase UUID hex string.")
    document = client.collection(COLLECTION).document(probe_id)
    snapshot = document.get(retry=None, timeout=RPC_TIMEOUT_SECONDS)
    if not snapshot.exists or snapshot.to_dict() != _marker(probe_id):
        raise RuntimeError("Expected Firestore probe marker was missing or different.")


def write_probe(client: Client) -> str:
    """Create a unique marker and read it back through Firestore."""
    probe_id = uuid4().hex
    client.collection(COLLECTION).document(probe_id).create(
        _marker(probe_id), retry=None, timeout=RPC_TIMEOUT_SECONDS
    )
    verify_probe(client, probe_id)
    return probe_id


def main() -> int:
    """Run the operator-only probe with ambient application credentials."""
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("write", help="Create and verify a checkpoint marker.")
    read = actions.add_parser("read", help="Verify a previously created marker.")
    read.add_argument("probe_id")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    try:
        settings = FirestoreSettings()
        client = Client(project=settings.gcp_project, database=settings.firestore_database)
        try:
            if args.action == "write":
                probe_id = write_probe(client)
            else:
                probe_id = args.probe_id
                verify_probe(client, probe_id)
        finally:
            client.close()  # type: ignore[no-untyped-call]  # SDK cleanup lacks an annotation.
    except (DefaultCredentialsError, GoogleAPICallError, ValidationError, ValueError, RuntimeError):
        logger.error("Firestore probe failed. Check the named database, credentials, and probe ID.")
        return 1

    logger.info(
        "%s",
        json.dumps(
            {
                "event": "firestore_probe_verified",
                "action": args.action,
                "project": settings.gcp_project,
                "database": settings.firestore_database,
                "probe_id": probe_id,
            }
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
