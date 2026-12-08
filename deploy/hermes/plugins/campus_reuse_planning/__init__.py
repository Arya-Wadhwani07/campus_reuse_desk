"""Register the application's limited planning tools in the actual Hermes registry."""

import json
from collections.abc import Callable
from threading import Lock
from typing import TextIO


def register_planning(
    register_tool: Callable[..., None],
    schemas: list[dict[str, object]],
    toolset: str,
    request_stream: TextIO,
    result_stream: TextIO,
) -> None:
    """Bridge only schemas selected by the application over the inherited pipes."""
    lock = Lock()

    def handler(name: str) -> Callable[..., str]:
        def call(args: dict[str, object], **context: object) -> str:
            with lock:
                result_stream.write(
                    json.dumps(
                        {"type": "tool", "name": name, "arguments": args},
                        ensure_ascii=True,
                    )
                    + "\n"
                )
                result_stream.flush()
                reply = request_stream.readline(1024 * 1024 + 1)
                if not reply or len(reply) > 1024 * 1024:
                    raise RuntimeError("Application tool pipe closed.")
                return reply.rstrip("\n")

        return call

    for schema in schemas:
        name = schema["name"]
        if not isinstance(name, str):
            raise ValueError("Invalid application tool name.")
        register_tool(name=name, toolset=toolset, schema=schema, handler=handler(name))
