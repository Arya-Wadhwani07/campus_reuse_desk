#!/bin/sh
# Run inside the capstone instance through its authenticated SSH session.
set -eu
cd /opt/hermes
exec timeout --kill-after=5s 90s runuser -u hermes -- env \
    HOME=/opt/capstone-hermes \
    HERMES_HOME=/opt/capstone-hermes \
    HERMES_WRITE_SAFE_ROOT=/opt/capstone-hermes \
    /opt/hermes/.venv/bin/python - <<'PY'
import json
from pathlib import Path
import sqlite3

from hermes_cli.auth_codex import resolve_codex_runtime_credentials
from hermes_cli.plugins import discover_plugins
from hermes_state import SessionDB
from run_agent import AIAgent


class ReadOnlyAgent(AIAgent):
    def _try_refresh_codex_client_credentials(self, *, force=True):
        return False


def check():
    model = "gpt-5.6-sol"
    tool = "get_department_pickup_channel"
    auth_file = Path.home() / "auth.json"
    if auth_file.stat().st_mode & 0o077:
        raise ValueError("insecure auth file permissions")
    discover_plugins()
    credentials = resolve_codex_runtime_credentials(read_only=True)
    db = SessionDB()
    agent = ReadOnlyAgent(
        model=model, provider="openai-codex", api_mode="codex_responses",
        base_url=credentials["base_url"], api_key=credentials["api_key"],
        enabled_toolsets=["campus-reuse-checkpoint"], max_iterations=4,
        run_budget_seconds=55, quiet_mode=True, session_db=db, skip_context_files=True,
        skip_memory=True, skip_background_review=True, reasoning_config={"effort": "low"},
    )
    try:
        if set(agent.valid_tool_names) != {tool}:
            raise ValueError("unexpected tool exposure")
        result = agent.run_conversation(user_message=(
            "Call get_department_pickup_channel for facilities. "
            "Reply with the pickup site and request channel from the tool result."
        ))
        answer = result.get("final_response") or ""
    finally:
        agent.close()
        db.close()
    with sqlite3.connect("file:/opt/capstone-hermes/state.db?mode=ro", uri=True) as conn:
        calls = conn.execute(
            "SELECT tool_name, instr(content, ?) > 0 FROM messages "
            "WHERE session_id = ? AND role = 'tool' ORDER BY id",
            ("Athletics Annex", agent.session_id),
        ).fetchall()
    if calls != [(tool, 1)] or not all(word in answer for word in ("Athletics Annex", "inventory_api")):
        raise ValueError("missing expected Facilities tool result")
    if min(agent.session_input_tokens, agent.session_output_tokens) <= 0:
        raise ValueError("missing model usage")
    return {
        "event": "capstone_edu_oauth_verified", "session_id": agent.session_id,
        "model": model, "tool": tool, "api_calls": agent.session_api_calls,
        "input_tokens": agent.session_input_tokens, "output_tokens": agent.session_output_tokens,
    }


try:
    evidence = check()
except Exception as error:
    raise SystemExit("Edu OAuth smoke check failed (" + type(error).__name__ + ").") from None
print(json.dumps(evidence), flush=True)
PY
