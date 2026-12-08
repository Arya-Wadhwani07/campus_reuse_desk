"""Run pinned Hermes over a private, bounded process pipe."""

import json
import os
import subprocess  # nosec B404
from dataclasses import dataclass, field
from pathlib import Path
from queue import Empty, Queue
from threading import Lock, Thread
from time import monotonic
from typing import IO

from pydantic import ValidationError

from campus_reuse_desk.contracts.agent import Usage
from campus_reuse_desk.orchestration.tools import TOOLSET, CaseTools, schemas
from campus_reuse_desk.workflow.models import WorkflowError

_MAX_LINE = 1024 * 1024
_ENV = (
    "PATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOME",
    "LOCALAPPDATA",
    "APPDATA",
    "HERMES_HOME",
    "HERMES_WRITE_SAFE_ROOT",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "TZ",
)


def _read_pipe(pipe: IO[str], inbox: Queue[str]) -> None:
    while line := pipe.readline(_MAX_LINE + 1):
        inbox.put(line)
        if len(line) > _MAX_LINE:
            break
    inbox.put("")


@dataclass
class HermesDriver:
    """Launch only the configured operator-installed Hermes interpreter and runner."""

    python: Path
    root: Path
    runner: Path
    model: str
    timeout: int
    read_only_auth: bool = False
    prewarm: bool = True
    _standby: subprocess.Popen[str] | None = field(default=None, init=False, repr=False)
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)
    _closed: bool = field(default=False, init=False, repr=False)

    def _spawn(self) -> subprocess.Popen[str]:
        child_env = {key: os.environ[key] for key in _ENV if key in os.environ}
        child_env.update(PYTHONPATH=str(self.root), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        return subprocess.Popen(  # nosec B603
            [str(self.python), "-u", str(self.runner)],
            cwd=self.root,
            env=child_env,
            encoding="utf-8",
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

    def prepare(self) -> None:
        """Start one unassigned process so its imports can overlap with other work."""
        with self._lock:
            if self.prewarm and not self._closed and self._standby is None:
                try:
                    self._standby = self._spawn()
                except OSError:
                    # A run can still try to launch on demand.
                    return

    def close(self) -> None:
        """Reap the unused process after the planning worker stops."""
        with self._lock:
            self._closed = True
            process, self._standby = self._standby, None
        if process is not None:
            with process:
                if process.poll() is None:
                    process.kill()

    def run(self, prompt: str, tools: CaseTools) -> Usage:
        """Dispatch scoped tool calls until the pinned Hermes session returns usage."""
        started = monotonic()
        with self._lock:
            if self._closed:
                raise WorkflowError(503, "HERMES_UNAVAILABLE", "The Hermes worker has stopped.")
            process, self._standby = self._standby, None
        if process is not None and process.poll() is not None:
            with process:
                pass
            process = None
        try:
            if process is None:
                process = self._spawn()
        except OSError as error:
            raise WorkflowError(
                503, "HERMES_UNAVAILABLE", "The Hermes worker could not start."
            ) from error
        with process:
            assert process.stdin is not None and process.stdout is not None
            inbox: Queue[str] = Queue()
            reader = Thread(target=_read_pipe, args=(process.stdout, inbox), daemon=True)
            reader.start()
            try:
                self.prepare()
                return self._exchange(process.stdin, inbox, started, prompt, tools)
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait()
                reader.join(timeout=2)

    def _exchange(
        self, pipe: IO[str], inbox: Queue[str], started: float, prompt: str, tools: CaseTools
    ) -> Usage:
        def send(message: dict[str, object]) -> None:
            pipe.write(json.dumps(message, ensure_ascii=True) + "\n")
            pipe.flush()

        last_turn: Usage | None = None
        try:
            send(
                {
                    "prompt": prompt,
                    "model": self.model,
                    "schemas": schemas(),
                    "toolset": TOOLSET,
                    "budget_seconds": self.timeout - 5,
                    "read_only_auth": self.read_only_auth,
                    "case_context": tools.initial_context(),
                }
            )
            while True:
                remaining = started + self.timeout - monotonic()
                if remaining <= 0:
                    raise Empty()
                line = inbox.get(timeout=remaining)
                if not line or len(line) > _MAX_LINE:
                    break
                frame = json.loads(line)
                if not isinstance(frame, dict):
                    break
                if frame.get("type") == "tool" and isinstance(frame.get("name"), str):
                    send(tools.call(frame["name"], frame.get("arguments")))
                    if tools.closed and last_turn is not None:
                        return last_turn.model_copy(
                            update={
                                "scope": "session",
                                "input_tokens": last_turn.session_input_tokens,
                                "output_tokens": last_turn.session_output_tokens,
                                "duration_ms": round((monotonic() - started) * 1000),
                            }
                        )
                elif frame.get("type") == "turn_usage":
                    turn = Usage.model_validate(frame["usage"])
                    if turn.model != self.model or turn.scope != "model_turn":
                        break
                    last_turn = turn
                    tools.workflow.run_progress(
                        tools.run, "model_turn_completed", turn.model_dump(mode="json")
                    )
                elif frame.get("type") == "usage":
                    usage = Usage.model_validate(frame["usage"])
                    if usage.model == self.model:
                        return usage
                    break
                elif frame.get("type") == "error":
                    code = frame.get("code")
                    if code in (
                        "HERMES_AUTH_REQUIRED",
                        "HERMES_TOOLSET_MISMATCH",
                        "HERMES_MODEL_FAILED",
                    ):
                        raise WorkflowError(503, code, "Hermes could not complete model planning.")
                    break
                else:
                    break
        except Empty as error:
            raise WorkflowError(
                503, "HERMES_TIMEOUT", "The Hermes run reached its time limit."
            ) from error
        except (OSError, ValueError, KeyError, ValidationError) as error:
            raise WorkflowError(
                503, "HERMES_PROTOCOL", "The Hermes process ended unexpectedly."
            ) from error
        raise WorkflowError(503, "HERMES_PROTOCOL", "The Hermes process ended unexpectedly.")
