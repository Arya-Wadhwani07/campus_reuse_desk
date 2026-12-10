"""Check that cloud audit metadata follows the committed transaction attempt."""

import json
import logging
from unittest.mock import Mock

import pytest
from google.api_core.exceptions import Aborted
from google.cloud.firestore import Client, Transaction

from campus_reuse_desk.workflow.models import WorkflowError
from campus_reuse_desk.workflow.store import Store


@pytest.mark.parametrize("commit", [True, False])
def test_logs_follow_transaction_commit(monkeypatch, caplog, commit):
    store = Store(Mock(spec=Client))
    tx = Mock(spec=Transaction)

    def retry(attempt):
        def execute(_transaction):
            attempt(tx)
            attempt(tx)
            if not commit:
                raise Aborted("Transaction aborted")
            return "result"

        return execute

    sequence = iter((1, 2))

    def write(_transaction):
        store.log_after_commit({"event": "test", "seq": next(sequence)})
        return "result"

    monkeypatch.setattr("campus_reuse_desk.workflow.store.transactional", retry)
    with caplog.at_level(logging.INFO, logger="campus_reuse_desk.workflow.store"):
        if commit:
            assert store.atomic(write) == "result"
        else:
            with pytest.raises(WorkflowError):
                store.atomic(write)
    assert [json.loads(line) for line in caplog.messages] == (
        [{"event": "test", "seq": 2}] if commit else []
    )
