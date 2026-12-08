"""Keep the checked-in frontend examples compatible with the v1 validators."""

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from campus_reuse_desk.contracts import api
from campus_reuse_desk.contracts.policy import Evidence
from campus_reuse_desk.workflow.models import OperatorDecision, ReviewDecision, ReviewResult

REQUESTS: dict[str, type[BaseModel]] = {
    "loan-requests": api.LoanRequest,
    "disruptions": api.DisruptionRequest,
    "demo/actions": api.DemoCommand,
    "review-decisions": ReviewDecision,
    "decision": OperatorDecision,
}

RESPONSES: dict[str, type[BaseModel]] = {
    "session": api.SessionView,
    "loan-requests": api.Intake,
    "disruptions": api.Intake,
    "demo/actions": api.DemoResult,
    "cases": api.CaseList,
    "events": api.Timeline,
    "revisions": api.RevisionView,
    "evidence": Evidence,
    "operator-requests": api.OperatorList,
    "decision": api.OperatorView,
    "review-decisions": ReviewResult,
    "loans": api.LoanList,
    "inventory": api.InventoryView,
}


def shape(path: str) -> str:
    """Select a contract by the versioned endpoint's stable path components."""
    tail = path.split("?", 1)[0].removeprefix("/api/v1/")
    parts = tail.split("/")
    if tail == "demo/actions":
        return tail
    if len(parts) == 4 and parts[0] == "cases":
        return parts[2]
    return parts[-1]


@pytest.mark.parametrize("filename", ["new_loan.json", "coordinated_recovery.json"])
def test_frontend_samples_use_v1_contract(filename: str) -> None:
    path = Path("fixtures/contracts/v1") / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    for example in (*data["exchanges"], *data["alternatives"]):
        request = example["request"]
        response = example["response"]
        endpoint = shape(request["path"])
        if request.get("body") and response["status"] != 422:
            REQUESTS[endpoint].model_validate(request["body"])
        model = (
            api.ErrorEnvelope
            if response["status"] >= 400
            else RESPONSES.get(endpoint, api.CaseView)
        )
        model.model_validate(response["body"])
