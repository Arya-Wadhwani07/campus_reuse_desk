"""Check that a warm process receives at most one planning session."""

import json
from io import StringIO
from pathlib import Path
from queue import Queue
from subprocess import Popen
from time import monotonic, monotonic_ns
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import pytest

from campus_reuse_desk.contracts.agent import Usage
from campus_reuse_desk.orchestration.hermes import HermesDriver
from campus_reuse_desk.orchestration.tools import CaseTools


def test_hermes_warm_processes_are_single_use(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = HermesDriver(Path("python"), Path.cwd(), Path("runner.py"), "test-model", 20)
    first, second, standby = (MagicMock(spec=Popen) for _ in range(3))
    for process in (first, second, standby):
        process.stdin = StringIO()
        process.stdout = StringIO()
        process.poll.return_value = None
    spawn = Mock(side_effect=(first, second, standby))
    exchange = Mock(return_value=Usage(model="test-model", duration_ms=0))
    monkeypatch.setattr(driver, "_spawn", spawn)
    monkeypatch.setattr(driver, "_exchange", exchange)

    driver.prepare()
    driver.prepare()
    spawn.assert_called_once_with()
    try:
        driver.run("first case", Mock(spec=CaseTools))
        driver.run("second case", Mock(spec=CaseTools))
    finally:
        driver.close()

    assert [record.args[0] for record in exchange.call_args_list] == [first.stdin, second.stdin]
    assert spawn.call_args_list == [call(), call(), call()]
    for process in (first, second, standby):
        process.kill.assert_called_once_with()
        process.__exit__.assert_called_once()


def test_hermes_setup_metrics_preserve_full_session_timing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    driver = HermesDriver(Path("python"), Path.cwd(), Path("runner.py"), "test-model", 20)
    tools = Mock(spec=CaseTools)
    tools.run = SimpleNamespace(case_id="case", run_id="run")
    tools.initial_context.return_value = {}
    inbox: Queue[str] = Queue()
    inbox.put(
        json.dumps(
            {
                "type": "setup_timing",
                "timing": {
                    "ready_ns": monotonic_ns(),
                    "import_ms": 400,
                    "registration_ms": 15,
                    "credential_ms": 10,
                    "agent_ms": 55,
                },
            }
        )
    )
    usage = Usage(model="test-model", duration_ms=20)
    inbox.put(json.dumps({"type": "usage", "usage": usage.model_dump(mode="json")}))
    with caplog.at_level("INFO", logger="campus_reuse_desk.orchestration.hermes"):
        measured = driver._exchange(StringIO(), inbox, monotonic() - 1, "plan", tools)
    assert measured.duration_ms >= 1000
    event = json.loads(caplog.messages[0])
    assert event["case_id"] == "case" and event["run_id"] == "run"
    assert event["agent_ms"] == 55
    assert "ready_ns" not in event
