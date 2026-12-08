# Verification status

## Backend checkpoint 1

Checked December 7, 2026 on `aditya`.

| Check | Result |
| --- | --- |
| Backend startup and `GET /health` | Local tests passed. The capstone Instance returned HTTP 200 and `{"status":"ok"}` with a signed-in identity. The same URL returned HTTP 403 anonymously. Cloud Logging recorded the successful request. The path changed from `/healthz` after the Google front end intercepted that URL. |
| Scoped Hermes plugin | Unit tests verified that `get_department_pickup_channel` accepts only `facilities`. Cloud Build `0cc97bc4-e019-454d-900c-2e73067f706a` verified that the pinned Hermes v0.22.7 registry exposes exactly that tool and dispatches it to return `Athletics Annex`. The checkpoint config disables Hermes' tool-search bridge. |
| Live Firestore write and independent read | A signed-in Cloud SDK user created and verified a test marker in the named database. The deployed instance then created `_capstone_smoke/c72bd35a5a5249a89715e71e458cd072` in `project-1-511601` / `campus-reuse-desk` as `campus-reuse-runtime`. It read back the same marker after a full stop and start and again from the redeployed image under the same runtime identity. |
| Local engineering checks | 10 tests passed. Ruff lint and format, strict mypy, Bandit, and the dependency audit passed. |
| Edu OAuth | USC ChatGPT Edu blocked device-code authentication at the workspace level. The supported browser flow uses `hermes auth add openai-codex --type oauth --browser`. A localhost-only SSH tunnel reached the instance callback port `1455`. Browser authorization, the live model turn, token usage, and auth recovery remain to be verified. |

The running image was verified with `instances.get` as `us-west1-docker.pkg.dev/project-1-511601/campus-reuse-desk/backend@sha256:d6d315c9b9abf928230e06cb58873aff99bc7f64b3d4263ca67d94425b36c53b`, built by Cloud Build `a7e78e6c-451e-470c-835f-da6cf9fe5c32`. It retains IAM authentication and uses `/health` as its startup probe. Google Cloud OS Login and IAP APIs were enabled to use the Instance's existing SSH setting. The Windows SDK required its alpha component and a temporary path without spaces for SSH. The instance was stopped after verification. Resume with the browser OAuth test before starting loan workflows.

For the deployed persistence test, run `/opt/capstone/.venv/bin/python -m campus_reuse_desk.firestore_probe write` inside the capstone Instance. Record the new `probe_id`, restart the Instance, then use the same command with `read <probe_id>` in place of `write`. Verify the marker under the Instance service account. Use the project toolset `campus-reuse-checkpoint` for the Hermes test. Record the actual model and effective tool list after the authenticated turn.
