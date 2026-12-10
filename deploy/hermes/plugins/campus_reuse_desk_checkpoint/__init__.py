"""Expose the capstone's read-only Facilities lookup to Hermes."""

import json
import logging
from collections.abc import Callable
from typing import Protocol

TOOL_NAME = "get_department_pickup_channel"
TOOLSET = "campus-reuse-checkpoint"
logger = logging.getLogger(__name__)

SCHEMA: dict[str, object] = {
    "name": TOOL_NAME,
    "description": "Look up the synthetic Facilities pickup channel for Campus Reuse Desk.",
    "parameters": {
        "type": "object",
        "properties": {"department": {"type": "string", "enum": ["facilities"]}},
        "required": ["department"],
        "additionalProperties": False,
    },
}


class PluginContext(Protocol):
    """Hermes context methods used by the checkpoint plugin."""

    def register_tool(
        self,
        *,
        name: str,
        toolset: str,
        schema: dict[str, object],
        handler: Callable[..., str],
    ) -> None:
        """Register one tool for the scoped checkpoint run."""


def _pickup_channel(args: dict[str, object], **_context: object) -> str:
    if args != {"department": "facilities"}:
        return json.dumps({"ok": False, "error": "OUTSIDE_CHECKPOINT_SCOPE"})

    logger.info(
        "%s",
        json.dumps({"event": "capstone_checkpoint_tool_called", "tool": TOOL_NAME}),
    )
    return json.dumps(
        {
            "ok": True,
            "department": "facilities",
            "site": "Athletics Annex",
            "request_channel": "inventory_api",
            "source": "synthetic_deployment_checkpoint",
        }
    )


def register(ctx: PluginContext) -> None:
    """Register exactly one read-only tool in the checkpoint toolset."""
    ctx.register_tool(name=TOOL_NAME, toolset=TOOLSET, schema=SCHEMA, handler=_pickup_channel)
