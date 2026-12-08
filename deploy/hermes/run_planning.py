"""Entry point for a single pinned Hermes run, hosted by the application worker."""

import json
import os
import sys
from importlib import import_module
from pathlib import Path
from threading import Lock
from time import monotonic_ns, perf_counter


def main() -> None:
    """Send only safe protocol frames and use Hermes' existing native Codex auth."""
    initializing = monotonic_ns()
    request_stream = sys.stdin
    with os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", buffering=1) as output:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())

        def emit(frame: dict[str, object]) -> None:
            output.write(json.dumps(frame, ensure_ascii=True) + "\n")
            output.flush()

        try:
            # Hermes v0.22.7 exposes these entry points in the pinned runtime.
            from hermes_cli.auth_codex import resolve_codex_runtime_credentials
            from run_agent import AIAgent
            from tools.registry import registry

            sys.path.insert(0, str(Path(__file__).resolve().parent / "plugins"))
            from campus_reuse_planning import register_planning

            # Load the lazy first-turn dependencies while a standby waits for a case.
            # This does not instantiate an agent, resolve credentials, or send a model request.
            for module in ("openai", "agent.conversation_loop", "agent.codex_runtime"):
                import_module(module)

            ready_ns = monotonic_ns()
            start = json.loads(request_stream.readline(1024 * 1024 + 1))
            received_ns = monotonic_ns()
            register_planning(
                registry.register, start["schemas"], start["toolset"], request_stream, output
            )
        except Exception:
            emit({"type": "error", "code": "HERMES_TOOLSET_MISMATCH"})
            return
        authenticating_ns = monotonic_ns()
        try:
            credentials = resolve_codex_runtime_credentials(read_only=start["read_only_auth"])
        except Exception:
            emit({"type": "error", "code": "HERMES_AUTH_REQUIRED"})
            return

        began = perf_counter()
        authenticated_ns = monotonic_ns()
        try:
            model = start["model"]

            class ReadOnlyAgent(AIAgent):
                def _try_refresh_codex_client_credentials(self, *, force: bool = True) -> bool:
                    # A short local verification uses the already-issued access grant.
                    return False

            previous = (0, 0, 0)
            usage_lock = Lock()

            def current_usage() -> tuple[int, int, int]:
                return (
                    agent.session_api_calls,
                    agent.session_input_tokens,
                    agent.session_output_tokens,
                )

            def record_previous_turn(_iteration: int, _previous_tools: object) -> None:
                nonlocal previous
                calls, input_total, output_total = current_usage()
                if calls <= previous[0]:
                    return
                latencies = getattr(agent, "_api_latency_history", ())
                emit(
                    {
                        "type": "turn_usage",
                        "usage": {
                            "model": model,
                            "session_id": agent.session_id,
                            "scope": "model_turn",
                            "input_tokens": max(0, input_total - previous[1]),
                            "output_tokens": max(0, output_total - previous[2]),
                            "session_input_tokens": input_total,
                            "session_output_tokens": output_total,
                            "api_calls": calls,
                            "duration_ms": round(latencies[-1] * 1000) if latencies else 0,
                        },
                    }
                )
                previous = calls, input_total, output_total

            def record_tool_turn(*_args: object) -> None:
                # Hermes accounts for the provider response before dispatching tools.
                with usage_lock:
                    record_previous_turn(0, ())

            agent_type = ReadOnlyAgent if start["read_only_auth"] else AIAgent
            agent = agent_type(
                model=model,
                provider="openai-codex",
                api_mode="codex_responses",
                base_url=credentials["base_url"],
                api_key=credentials["api_key"],
                enabled_toolsets=[start["toolset"]],
                max_iterations=16,
                run_budget_seconds=start["budget_seconds"],
                quiet_mode=True,
                skip_context_files=True,
                skip_memory=True,
                skip_background_review=True,
                ephemeral_system_prompt=start["prompt"],
                reasoning_config={"effort": "low"},
                step_callback=record_tool_turn,
                tool_start_callback=record_tool_turn,
            )
            try:
                expected = {item["name"] for item in start["schemas"]}
                if set(agent.valid_tool_names) != expected:
                    emit({"type": "error", "code": "HERMES_TOOLSET_MISMATCH"})
                    return
                emit(
                    {
                        "type": "setup_timing",
                        "timing": {
                            "ready_ns": ready_ns,
                            "import_ms": round((ready_ns - initializing) / 1_000_000),
                            "registration_ms": round((authenticating_ns - received_ns) / 1_000_000),
                            "credential_ms": round(
                                (authenticated_ns - authenticating_ns) / 1_000_000
                            ),
                            "agent_ms": round((monotonic_ns() - authenticated_ns) / 1_000_000),
                        },
                    }
                )
                agent.run_conversation(
                    user_message="Plan or resume the assigned case using the following JSON data.\n"
                    + json.dumps(start["case_context"], ensure_ascii=True, separators=(",", ":"))
                )
                record_previous_turn(0, ())
                calls = getattr(agent, "session_api_calls", 0)
                if not calls:
                    emit({"type": "error", "code": "HERMES_MODEL_FAILED"})
                    return
                input_tokens = getattr(agent, "session_input_tokens", None)
                output_tokens = getattr(agent, "session_output_tokens", None)
                emit(
                    {
                        "type": "usage",
                        "usage": {
                            "model": model,
                            "session_id": agent.session_id,
                            "input_tokens": input_tokens,
                            "output_tokens": output_tokens,
                            "session_input_tokens": input_tokens,
                            "session_output_tokens": output_tokens,
                            "api_calls": calls,
                            "duration_ms": round((perf_counter() - began) * 1000),
                        },
                    }
                )
            finally:
                agent.close()
        except Exception:
            emit({"type": "error", "code": "HERMES_MODEL_FAILED"})


if __name__ == "__main__":
    main()
