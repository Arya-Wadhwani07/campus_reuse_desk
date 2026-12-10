"""Verify health, the exact Firestore target, and separate write/read paths."""

import asyncio
from unittest.mock import Mock

import httpx
import pytest
from google.cloud.firestore import Client
from pydantic import ValidationError

from campus_reuse_desk.app import app
from campus_reuse_desk.firestore_probe import COLLECTION, PURPOSE, verify_probe, write_probe
from campus_reuse_desk.settings import FirestoreSettings

PROBE_ID = "1234567890ab4def1234567890ab4def"


def test_health_is_available_without_cloud_credentials() -> None:
    async def check() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}
            denied = await client.post("/internal/firestore-probe")
            assert denied.status_code == 404

    asyncio.run(check())


def test_firestore_requires_explicit_named_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAPSTONE_GCP_PROJECT", "project-1-511601")
    monkeypatch.delenv("CAPSTONE_FIRESTORE_DATABASE", raising=False)
    with pytest.raises(ValidationError):
        FirestoreSettings()
    monkeypatch.setenv("CAPSTONE_FIRESTORE_DATABASE", "(default)")
    with pytest.raises(ValidationError):
        FirestoreSettings()
    monkeypatch.setenv("CAPSTONE_FIRESTORE_DATABASE", "campus-reuse-desk")
    assert FirestoreSettings().firestore_database == "campus-reuse-desk"


def test_firestore_write_round_trip() -> None:
    client = Mock(spec=Client)
    collection = client.collection.return_value
    document = collection.document.return_value
    snapshot = document.get.return_value
    snapshot.exists = True
    snapshot.to_dict.side_effect = lambda: document.create.call_args.args[0]
    probe_id = write_probe(client)
    client.collection.assert_called_with(COLLECTION)
    collection.document.assert_called_with(probe_id)
    document.create.assert_called_once_with(
        {"probe_id": probe_id, "purpose": PURPOSE}, retry=None, timeout=10
    )
    document.get.assert_called_once_with(retry=None, timeout=10)


def test_firestore_read_only_fails_if_marker_is_missing() -> None:
    client = Mock(spec=Client)
    document = client.collection.return_value.document.return_value
    document.get.return_value.exists = False
    with pytest.raises(RuntimeError, match="missing or different"):
        verify_probe(client, PROBE_ID)
    document.create.assert_not_called()


def test_firestore_read_rejects_wrong_marker() -> None:
    client = Mock(spec=Client)
    snapshot = client.collection.return_value.document.return_value.get.return_value
    snapshot.exists = True
    snapshot.to_dict.return_value = {"probe_id": PROBE_ID, "purpose": "unrelated"}
    with pytest.raises(RuntimeError, match="missing or different"):
        verify_probe(client, PROBE_ID)


def test_firestore_read_rejects_path_before_opening_document() -> None:
    client = Mock(spec=Client)
    with pytest.raises(ValueError):
        verify_probe(client, "unrelated/path")
    client.collection.assert_not_called()
