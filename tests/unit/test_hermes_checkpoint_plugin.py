"""Test the checkpoint plugin's registration and server-side input scope."""

import json
from pathlib import Path
from runpy import run_path
from unittest.mock import Mock

import pytest

PLUGIN = (
    Path(__file__).resolve().parents[2]
    / "deploy"
    / "hermes"
    / "plugins"
    / "campus_reuse_desk_checkpoint"
    / "__init__.py"
)


def test_hermes_plugin_registers_one_read_only_tool() -> None:
    context = Mock()
    run_path(str(PLUGIN))["register"](context)
    context.register_tool.assert_called_once()
    registered = context.register_tool.call_args.kwargs
    assert registered["name"] == "get_department_pickup_channel"
    assert registered["toolset"] == "campus-reuse-checkpoint"
    assert registered["schema"]["parameters"]["additionalProperties"] is False
    result = json.loads(registered["handler"]({"department": "facilities"}))
    assert result["ok"] is True
    assert result["request_channel"] == "inventory_api"


@pytest.mark.parametrize(
    "args", [{}, {"department": "engineering"}, {"department": "facilities", "site": "any"}]
)
def test_hermes_tool_enforces_facilities_only(args: dict[str, object]) -> None:
    context = Mock()
    run_path(str(PLUGIN))["register"](context)
    result = json.loads(context.register_tool.call_args.kwargs["handler"](args))
    assert result == {"ok": False, "error": "OUTSIDE_CHECKPOINT_SCOPE"}
