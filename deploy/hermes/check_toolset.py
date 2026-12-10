"""Fail the container build if Hermes exposes an unexpected checkpoint tool."""

import json
import logging

from hermes_cli.plugins import discover_plugins
from model_tools import get_tool_definitions
from tools.registry import registry

TOOLSET = "campus-reuse-checkpoint"
EXPECTED_TOOL = "get_department_pickup_channel"


def main() -> None:
    """Verify Hermes resolves exactly one model-facing tool without inference."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    discover_plugins()
    definitions = get_tool_definitions(enabled_toolsets=[TOOLSET], quiet_mode=True)
    names = [definition["function"]["name"] for definition in definitions]
    if names != [EXPECTED_TOOL]:
        raise RuntimeError(f"Unexpected Hermes checkpoint toolset: {names!r}")
    result = registry.dispatch(EXPECTED_TOOL, {"department": "facilities"})
    payload = json.loads(result) if isinstance(result, str) else result
    if not payload.get("ok") or payload.get("site") != "Athletics Annex":
        raise RuntimeError("Hermes could not execute the Facilities checkpoint tool.")
    logging.getLogger(__name__).info(
        "%s", json.dumps({"event": "hermes_checkpoint_toolset_verified", "tools": names})
    )


if __name__ == "__main__":
    main()
