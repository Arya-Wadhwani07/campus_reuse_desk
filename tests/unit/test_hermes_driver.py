"""Check that a warm process receives at most one planning session."""

from io import StringIO
from pathlib import Path
from subprocess import Popen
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
