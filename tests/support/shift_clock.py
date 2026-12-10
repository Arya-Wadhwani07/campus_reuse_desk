"""Pytest plugin that runs a whole session with the wall clock moved to a later date.

The fixtures are dated 2026-12-09. This plugin proves the suite does not depend on
running on that day: CI loads it with SHIFT_CLOCK_TO set to a date after grading.

    SHIFT_CLOCK_TO=2027-01-15T09:00:00-08:00 PYTHONPATH=tests/support \
        uv run --locked --with time-machine python -m pytest -p shift_clock
"""

import os
from datetime import datetime

import pytest
import time_machine

_travel: time_machine.travel | None = None


def pytest_configure(config: pytest.Config) -> None:
    global _travel
    target = datetime.fromisoformat(os.environ["SHIFT_CLOCK_TO"])
    _travel = time_machine.travel(target, tick=True)
    _travel.start()


def pytest_report_header(config: pytest.Config) -> str:
    return f"shift_clock: wall clock moved to {datetime.now().astimezone().isoformat()}"


def pytest_unconfigure(config: pytest.Config) -> None:
    if _travel is not None:
        _travel.stop()
