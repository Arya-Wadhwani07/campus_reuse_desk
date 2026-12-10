# Local backend walkthrough

The role-scoped HTTP API and the Hermes planner use the same Firestore workflow service. Firestore holds the queue, exact drafts and review revisions, operator requests, decisions, and receipt history. The planner runs in a separate, time-bounded Hermes process. It searches policy by text first and can resolve the exact missing evidence IDs in a bounded follow-up. Its scoped tool schemas are registered in the pinned Hermes tool registry and calls return over a private pipe. The worker supplies a leased case, scoped stock, and the first broad policy result when beginning a decision. Hermes evaluates the first result and chooses targeted follow-up retrieval. Hermes can select managed slots and cite retrieved policies by ID. The application resolves the IDs, saves the draft, runs the full validator, and opens human review if the proposal is feasible. Conflict responses include checked replacement slots when available. The worker releases the model at a durable wait and records usage through the final tool call. The application owns review and reservation commits.

The API starts one standby Hermes process and replenishes it as planning begins. The standby imports the runtime, OpenAI SDK, and first-turn transport modules before waiting for a case. The Cloud Run image precompiles the pinned runtime and its dependencies at build time. Scoped tool registration, OAuth resolution, and the model session begin after dispatch. Each process handles one planning phase. The application closes the standby at shutdown. This overlaps runtime loading with other work and uses memory for one additional process.

## Run the local verification

Start the Firestore emulator on `127.0.0.1:8789` and set `FIRESTORE_EMULATOR_HOST=127.0.0.1:8789`. From the repo root, run `uv run --locked pytest -q`. Each emulator test creates an independent `demo-*` project with a named database. The authenticated showcase tests use the same FastAPI router, domain tool dispatcher and Firestore transactions. They substitute scripted model choices by default.

For a live local model run, install the pinned [Hermes v0.22.7 source](https://github.com/NousResearch/hermes-agent/tree/v0.22.7) in its own environment and provision a dedicated USC Edu login into that Hermes user's private auth store. Keep the source checkout, dependencies, and credentials out of the repository. Point `CAPSTONE_TEST_HERMES_ROOT` at that checkout. On Windows the probe expects its interpreter under `.venv/Scripts/python.exe`. Set `HERMES_HOME` and `HERMES_WRITE_SAFE_ROOT` to the private Hermes home and set `CAPSTONE_TEST_HERMES_RESULTS` to an ignored output folder. Run `uv run --locked pytest -q tests/integration/test_checkpoint4_api.py::test_authenticated_new_loan_showcase "tests/integration/test_checkpoint4_api.py::test_authenticated_recovery_showcase[confirm]"`. The local harness uses an already-issued access grant in read-only mode. It leaves Cloud Run and cloud Firestore out of the test.

Set `CAPSTONE_TEST_HERMES_WARM=0` for an on-demand timing control. Use separate results folders for the two configurations. Compare machine planning by summing the session and queue times across each case, excluding deliberate fixture pauses and human decision waits.

## Run the HTTP process

For the browser interface, open `/console/cases` on the HTTP process and sign in using the application access grant for your role. The sign-in screen exchanges the grant through the existing v1 session endpoint. Native HTML forms carry the same session-bound CSRF value that API clients send in `X-CSRF-Token`. The console and JSON API apply the same authorization and transaction checks.

Set `CAPSTONE_API_ENABLED=true`, the explicit named `CAPSTONE_GCP_PROJECT` and `CAPSTONE_FIRESTORE_DATABASE`, and the routing IDs `CAPSTONE_REVIEWER_ID` and `CAPSTONE_STAFF_IDS`. `CAPSTONE_GRANTS` is a JSON array of expiring access grants. Each record holds the lowercase SHA-256 digest of a private random token, a stable `actor_id`, display name, roles, operator departments when applicable, and an ISO timestamp `expires_at`. Issue separate high-entropy tokens privately and keep the raw tokens out of application settings, source, and shared logs. The Engineering operator grant must match the catalog assignment and department. Configure `CAPSTONE_HERMES_ROOT`, `CAPSTONE_HERMES_PYTHON`, and `CAPSTONE_HERMES_RUNNER` for your install. The image supplies the defaults. Serve locally on loopback. The new model process resolves credentials from its own Hermes store. The current provider is USC Edu with GPT-5.6 Sol.

Send `Authorization: Bearer <application token>` to call the API from a terminal. For browser use, exchange that token at `POST /api/v1/session`, retain the returned CSRF value in memory, and send it in `X-CSRF-Token` on cookie-authenticated writes. The session cookie is Secure, HttpOnly, and SameSite=Strict by default. Use HTTPS on shared endpoints. The application grant and the Hermes model login serve different purposes. Cloud Run IAM remains an additional ingress control for remote operation.

In a dedicated loopback demo database or a named Cloud Firestore database with the `campus-reuse-eval-` prefix, set `CAPSTONE_DEMO_START` to the scenario clock starting point (for example `2026-12-09T07:20:00-08:00`). An assigned staff user initializes the chosen fixture with `POST /api/v1/demo/actions`. Start each walkthrough in a fresh named evaluation database. The demo endpoint rejects replacing an initialized fixture or active policy. Both fixtures import two earlier approved loans already using the North Hall stock. The recovery walkthrough then disrupts those loans and keeps their unaffected chairs pickup. Both contention controls update the same reservation capacity ledger that the workflow rechecks. Standard requests and disruption reports begin at the regular API routes. Leave demo controls disabled for operational data.

## What to verify

1. **New loan.** Use the sample request. Inspect the first policy query and the follow-up about the Facilities cart before the initial draft. Place the early Annex slot booking as assigned staff. The planner should record the capacity conflict and submit a later itinerary for review. Verify that approvals from other identities fail and that the loan appears only after the assigned reviewer approves.
2. **Recovery.** Start in a fresh database with the recovery fixture. Report the North Hall closure through the staff route. Once the reviewer can see the first plan, create the competing USB-C adapter booking. The stale approval must return a conflict with no loan changes. Inspect the Engineering pickup evidence, confirm the exact availability window as the Engineering operator, and verify that confirmation alone leaves both loans unchanged. Approve the revised plan and repeat the same decision ID. Check that there is one receipt, both loans were amended, and the existing chairs were preserved.

## Run the authenticated browser checks

Start the Firestore emulator, set its loopback address in `FIRESTORE_EMULATOR_HOST`, and install Chromium as described in the [README](../README.md#development-fixture-console). From the repository root run:

```powershell
uv run --locked pytest -q tests/integration/test_live_console.py
```

The browser checks start the application with scoped grants and a new emulator project for each case. Set `CAPSTONE_TEST_HERMES_ROOT`, `HERMES_HOME`, and `HERMES_WRITE_SAFE_ROOT` as in the [live Hermes setup](#run-the-local-verification) to use actual Hermes. The verification optionally writes run evidence under `CAPSTONE_TEST_CONSOLE_RESULTS`. The Viterbi test accepts an alternate valid loan payload through `CAPSTONE_TEST_VITERBI_REQUEST`, a path to a local JSON file.

## Reproduce the retrieval comparison

Use the same loopback emulator and private Hermes home. Run the paired evaluator with the pinned Hermes checkout and interpreter. This changes the search allowance only in the evaluator's isolated Firestore workflow instances.

```powershell
uv run --locked python -m eval.compare_retrieval --hermes-root "$hermesRoot" --hermes-python "$hermesRoot\.venv\Scripts\python.exe" --repeats 3 --output .cache/retrieval-comparison.json
uv run --locked python -m eval.summarize_retrieval .cache/retrieval-comparison.json
```

Set `$hermesRoot` to the installed Hermes v0.22.7 checkout. Use a fresh output path for each complete comparison. After an infrastructure interruption, `--resume` will continue only if the saved prefix, settings, and input hashes still match. [Evaluation report](../docs/EVALUATION_REPORT.md)
