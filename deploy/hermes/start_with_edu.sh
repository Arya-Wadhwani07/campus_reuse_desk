#!/bin/sh
# Cloud Run mounts the dedicated Codex CLI grant as a read-only secret file.
set -eu
umask 077

(
    cd /opt/hermes
    CODEX_HOME=/var/run/capstone-edu /opt/hermes/.venv/bin/python - <<'PY'
from hermes_cli.auth_codex import _import_codex_cli_tokens, _save_codex_tokens

try:
    tokens = _import_codex_cli_tokens()
    if tokens is None:
        raise ValueError("missing or expired grant")
    _save_codex_tokens(tokens)
except Exception:
    raise SystemExit("Capstone Edu OAuth restore failed. Check the dedicated secret version.") from None

print("CAPSTONE_EDU_AUTH_RESTORED", flush=True)
PY
)

export CAPSTONE_HERMES_READ_ONLY_AUTH=true
exec /opt/capstone/.venv/bin/python -m campus_reuse_desk
