"""Verify which database configurations may receive synthetic writes."""

from unittest.mock import Mock

import pytest

from campus_reuse_desk.adapters.seed import Campus
from campus_reuse_desk.web.api.demo import Demo
from campus_reuse_desk.workflow.models import Assignment
from campus_reuse_desk.workflow.service import Workflow


@pytest.mark.parametrize(
    ("project", "database", "emulator", "allowed"),
    [
        ("demo-campus", "campus-local", "127.0.0.1:8789", True),
        ("demo-campus", "(default)", "127.0.0.1:8789", False),
        ("demo-campus", "campus-reuse-eval-recovery", "remote:8789", False),
        ("project-1-511601", "campus-reuse-eval-allocation", None, True),
        ("project-1-511601", "campus-reuse-desk", None, False),
        ("project-1-511601", "(default)", None, False),
    ],
)
def test_demo_requires_isolated_database(
    project: str, database: str, emulator: str | None, allowed: bool
) -> None:
    workflow = Mock(spec=Workflow)
    workflow.store = Mock()
    workflow.store.client.project = project
    workflow.store.client._database = database
    workflow.store.client._emulator_host = emulator
    campus = Mock(spec=Campus)
    assignment = Assignment(reviewer_id="reviewer")

    if allowed:
        Demo(workflow, campus, assignment)
    else:
        with pytest.raises(ValueError, match="isolated evaluation database"):
            Demo(workflow, campus, assignment)
