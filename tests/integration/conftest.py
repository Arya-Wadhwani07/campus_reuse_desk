"""Keep all integration writes in isolated local Firestore emulator projects."""

import os
from collections.abc import Iterator
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore import Client


@pytest.fixture()
def db() -> Iterator[Client]:
    endpoint = urlsplit("//" + os.environ.get("FIRESTORE_EMULATOR_HOST", ""))
    if endpoint.hostname not in {"127.0.0.1", "::1", "localhost"} or endpoint.port is None:
        pytest.fail("Start a loopback Firestore emulator and set FIRESTORE_EMULATOR_HOST.")
    client = Client(
        project=f"demo-capstone-{uuid4().hex[:8]}",
        database="checkpoint-tests",
        credentials=AnonymousCredentials(),
    )
    try:
        yield client
    finally:
        client.close()
