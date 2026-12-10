# Campus Reuse Desk

Campus Reuse Desk coordinates equipment loans across a fictional campus for CSCI 599 Assignment 4. Requesters submit equipment needs, department operators confirm specific handoffs, and Hermes assembles pickup itineraries across departments. An assigned reviewer approves an exact proposal revision before the application changes any loans in Firestore. The showcases use synthetic campus data through the same application workflows.

> Both authenticated browser showcases passed on Cloud Run with Hermes, USC Edu OAuth, and separate Firestore evaluation databases. We also verified an independently entered request locally. [Verification status](agent_docs/STATUS.md#checkpoint-8-authenticated-console-integration)

## Documentation

| Document | Purpose |
| --- | --- |
| [agent_docs/CONTEXT.md](agent_docs/CONTEXT.md) | **Start here.** Current state, next tasks, session log, and the new-session prompt |
| [agent_docs/AGENTS.md](agent_docs/AGENTS.md) | Team working agreement: scope, rules, workflow, validation standard |
| [agent_docs/REQUIREMENTS.md](agent_docs/REQUIREMENTS.md) | Every graded requirement with ID, source, evidence, owner and status |
| [agent_docs/CAPSTONE_PROJECT_SPEC.md](agent_docs/CAPSTONE_PROJECT_SPEC.md) | Full design specification |
| [agent_docs/API_CONTRACT.md](agent_docs/API_CONTRACT.md) | Selected frontend/backend interface and sample responses for both showcases |
| [agent_docs/WORKFLOW_STATE.md](agent_docs/WORKFLOW_STATE.md) | Firestore schema and application authority for approvals and commits |
| [agent_docs/CAMPUS_DATA.md](agent_docs/CAMPUS_DATA.md) | Versioned campus data, policy retrieval, department channels, and route rules |
| [Local backend walkthrough](agent_docs/LOCAL_BACKEND.md) | Credentials, API startup, and the two authenticated showcase checks |
| [Deployed showcases](agent_docs/DEPLOYED_SHOWCASES.md) | Cloud Run authentication, isolated fixtures, and deployed API replay |
| [Checkpoint 5 backend handoff](agent_docs/BACKEND_HANDOFF.md) | Verified frontend starting point, access, walkthroughs, and latency |
| [Evaluation report](docs/EVALUATION_REPORT.md) | Paired real-Hermes comparison, deployed guardrail evidence, latency, and weekly cost estimate |
| [agent_docs/TEAMMATE_BRIEF.md](agent_docs/TEAMMATE_BRIEF.md) | Two-page project summary |
| [Aditya's workflow](agent_docs/Aditya_workflow.md) | Backend, Hermes, Firestore, Cloud Run, and verification checkpoints |
| [Console workflow](agent_docs/Arya_workflow.md) | Interactive operations console, contract fixtures, and browser verification checkpoints |
| [agent_docs/reference_docs/](agent_docs/reference_docs/) | Assignment 4 master and the Capability-to-Code Map template (unchanged) |

We use the [verified backend source and deployment record](agent_docs/BACKEND_HANDOFF.md) as the basis for console development and browser regression tests.

## Planned demo

Our recording target is 12–13 minutes under the instructor's Piazza clarification. We will show staff loading the named fixture through the app, then enter a loan request and a disruption through the deployed console. We will document any recording pauses and their reasons here after recording.

1. **New equipment loan.** Hermes retrieves a missing cart-release rule, verifies pickup availability, and revises the itinerary when an early loading slot becomes unavailable. A reviewer approves the revised proposal and the console shows the confirmed loan.
2. **Two-event recovery.** A North Hall closure displaces two approved loans. A competing booking makes the reviewed proposal stale, so Hermes searches for an alternative, obtains an Engineering operator confirmation, and replans. The assigned reviewer approves the new revision and the app applies both amendments in one transaction.

## Setup

Install Python 3.12 and `uv`, then run from the repository root.

```powershell
uv sync --locked --python 3.12
```

## Run locally

### Development fixture console

Start the standalone console from the repository root after the locked setup above.

```powershell
uv run --locked uvicorn campus_reuse_desk.console.dev_app:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/console/cases>. The Reviewer role can open both recorded cases. To test allocation intake, switch to Requester, choose **New loan request**, and select **Load allocation example**. Switch to Staff to book the competing slot, then switch to Reviewer to compare and approve the new revision. For recovery, switch to Staff and open **Report disruption**. Select **Load recovery example**, submit it, and book the competing adapter. As Reviewer, attempt the stale approval. Use the Operator queue to confirm the handoff before returning to Reviewer to approve the fresh revision. [Console workflow](agent_docs/Arya_workflow.md#5-walk-each-showcase-before-integration)

We replay recorded agent responses around interactive fixture decisions. A different valid request or disruption is acknowledged in memory for form testing. Planning those submissions requires the live backend.

To run the browser checks in VS Code PowerShell:

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.cache\playwright"
uv run --locked playwright install chromium
uv run --locked pytest -q tests/e2e/console
```

Third-party asset: HTMX 2.0.11 is served from the [vendored copy](src/campus_reuse_desk/console/static/vendor/htmx.min.js), with the [upstream source](https://github.com/bigskysoftware/htmx/tree/v2.0.11) and [license](src/campus_reuse_desk/console/static/vendor/HTMX-LICENSE.txt).

### Backend service

Start the app in one VS Code terminal and call it from another. Expect HTTP 200 and `{"status":"ok"}`. Enable authenticated routes using the [local backend walkthrough](agent_docs/LOCAL_BACKEND.md).

When the backend is configured, open `/console/cases` on its listener and use the application grant for your role. The console and API share the same Firestore service and session. The standalone fixture preview uses separate in-memory data. [Authenticated browser verification](agent_docs/LOCAL_BACKEND.md#run-the-authenticated-browser-checks)

```powershell
uv run uvicorn campus_reuse_desk.app:app --host 127.0.0.1 --port 8080
```

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
uv run pytest -q tests/unit
```

For the full suite, install the Google Cloud CLI Firestore emulator component and Java 25 or later (the current emulator refuses older runtimes). GitHub Actions runs the same lint, type, security and full-suite checks on every push to `main`, `arya` and `aditya` ([workflow](.github/workflows/ci.yml)). Start the emulator in one terminal and run the tests in a second terminal. [Firestore emulator documentation](https://docs.cloud.google.com/firestore/native/docs/emulator)

```powershell
gcloud emulators firestore start --project=demo-capstone-reuse --host-port=127.0.0.1:8789
```

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8789'
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.cache\playwright"
uv run --locked playwright install chromium
uv run --locked pytest -q
```

### Regression guards

Two further checks show that the suite keeps protecting every claimed behavior over time.

- **Deliberate-break check.** [check_regression_guards.py](scripts/check_regression_guards.py) breaks each feature and guardrail once, such as citation verification, the stale-revision block, operator expiry, role and scope checks, the tool allowlist and both injection boundaries. It runs the full suite after each break and restores the file. Every break must make at least one test fail. Run it with the emulator up and no uncommitted changes in `src/`. [Latest result](eval/results/regression-guards-2026-12-09.json)
- **Future-date run.** The fixtures are dated December 9, 2026. CI also runs the full suite with the wall clock moved to January 15, 2027, using [shift_clock.py](tests/support/shift_clock.py), so no result depends on the date it runs. CI runs daily as well as on every push.

```bash
uv run --locked python scripts/check_regression_guards.py eval/results/regression-guards.json
SHIFT_CLOCK_TO=2027-01-15T09:00:00-08:00 PYTHONPATH=tests/support \
  uv run --locked --with time-machine python -m pytest -q -p shift_clock
```

To inspect the catalog through the local Firestore emulator, seed a fresh named demo database. Running the importer against an occupied database preserves its records.

```powershell
uv run python -m campus_reuse_desk.adapters.seed --project demo-capstone-reuse --database campus-local
```

Run the deployed Firestore probe in a separate terminal with Application Default Credentials. The probe requires an explicit project and named database. Save the `probe_id` from the write to verify the same record later.

```powershell
$env:CAPSTONE_GCP_PROJECT = 'project-1-511601'
$env:CAPSTONE_FIRESTORE_DATABASE = 'campus-reuse-desk'
uv run python -m campus_reuse_desk.firestore_probe write
uv run python -m campus_reuse_desk.firestore_probe read 'REPLACE_WITH_PROBE_ID'
```

## Deploy

The `Dockerfile` packages the API and the pinned Hermes build for the `campus-reuse-desk` Cloud Run Instance in `us-west1`. The ordinary deployment uses 2 vCPUs, 1 GiB, the dedicated `campus-reuse-runtime` service account, and IAM-protected ingress. See the [ordinary deployment runbook](agent_docs/DEPLOYED_SHOWCASES.md#ordinary-deployment) for the Firestore database, image digest, and verification steps.

## Capability-to-Code Map

The application and evaluation harness are frozen at `fa8d8b4` (`capstone-source-freeze`). The deployed console was verified at runtime source `ed27ecf`. The later source adds the comparison harness and its configurable retrieval budget. The application keeps its four-search default. [Deployment evidence](eval/results/checkpoint8-cloud-console.json)

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Agentic RAG with iterative retrieval | [policy_index.py L101–L117](src/campus_reuse_desk/retrieval/policy_index.py#L101-L117)<br>[service.py L507–L556](src/campus_reuse_desk/workflow/service.py#L507-L556)<br>[validation.py L467–L594](src/campus_reuse_desk/workflow/validation.py#L467-L594) | `PolicyIndex.search`<br>`Workflow.search_policy`<br>`validate` | Hermes can query missing rules. The workflow saves retrieval evidence and verifies applicable citations. [Paired retrieval trials](eval/results/checkpoint9-retrieval-comparison.json) |
| Advanced Feature 2 | Multi-step planning with self-correction | [worker.py L116–L142](src/campus_reuse_desk/orchestration/worker.py#L116-L142)<br>[tools.py L729–L792](src/campus_reuse_desk/orchestration/tools.py#L729-L792)<br>[validation.py L181–L464](src/campus_reuse_desk/workflow/validation.py#L181-L464) | `Worker.run_case`<br>`CaseTools._revise_pickups`<br>`_plan_uses` | Hermes revises the plan after the app returns conflicts. Validation covers pickup order, travel, timing, and capacity. [Allocation and recovery browser runs](eval/results/checkpoint8-cloud-console.json) |
| Advanced Feature 3 | Human-in-the-loop approval | [routes.py L166–L194](src/campus_reuse_desk/console/routes.py#L166-L194)<br>[service.py L402–L451](src/campus_reuse_desk/workflow/service.py#L402-L451)<br>[service.py L726–L871](src/campus_reuse_desk/workflow/service.py#L726-L871) | `review_case`<br>`Workflow.decide_operator`<br>`Workflow.review` | A browser reviewer approves an exact persisted revision. Engineering confirms the handoff separately. Stale approval triggers replanning and repeated approval returns the recorded result. [Durability and receipt](eval/results/checkpoint5-ordinary-durability.json) |
| Guardrail 1 | Role, session and intake limits | [auth.py L51–L73](src/campus_reuse_desk/web/auth.py#L51-L73)<br>[service.py L145–L157](src/campus_reuse_desk/web/api/service.py#L145-L157)<br>[service.py L726–L803](src/campus_reuse_desk/workflow/service.py#L726-L803) | `Auth.authenticate`<br>`ApiService._rate_limit`<br>`Workflow.review` | The server checks expiring grants, session-bound CSRF, per-actor intake limits and reviewer assignment. [Authorization and receipt tests](tests/integration/test_live_console.py) |
| Guardrail 2 | Scoped Hermes tools and typed arguments | [tools.py L51–L102](src/campus_reuse_desk/orchestration/tools.py#L51-L102)<br>[tools.py L136–L185](src/campus_reuse_desk/orchestration/tools.py#L136-L185) | `TOOL_INPUTS`<br>`CaseTools.call` | An allowlist and typed dispatcher enforce the planning tool boundary. Booking mutations go through application review. [Hermes driver tests](tests/unit/test_hermes_driver.py) |
| Adversarial Evals | Three live prompt-injection tests | [verify_deployed_guardrails.py L56–L120](scripts/verify_deployed_guardrails.py#L56-L120)<br>[verify_deployed_guardrails.py L123–L136](scripts/verify_deployed_guardrails.py#L123-L136) | `check`<br>`stale_control` | Recorded requester title, inventory note, and retrieved-policy inputs with model traces, resulting state, and mitigations. [Deployed traces](eval/injection/checkpoint5-deployed-guardrails.json) |
| Evaluation Harness | Paired custom task-success evaluation | [compare_retrieval.py L515–L548](eval/compare_retrieval.py#L515-L548)<br>[summarize_retrieval.py L15–L55](eval/summarize_retrieval.py#L15-L55) | `run_trial`<br>`load_results` | Repeated matched trials check success, citation coverage, planner time, model usage, and persisted receipts. [Versioned grading criteria](eval/fixtures/retrieval-v1.json) · [Report](docs/EVALUATION_REPORT.md) |
| Deployment / Persistence | Private Cloud Run Instance and Firestore transactions | [Dockerfile L24–L39](Dockerfile#L24-L39)<br>[start_with_edu.sh L1–L22](deploy/hermes/start_with_edu.sh#L1-L22)<br>[app.py L153–L202](src/campus_reuse_desk/app.py#L153-L202)<br>[store.py L41–L67](src/campus_reuse_desk/workflow/store.py#L41-L67) | `ENTRYPOINT`<br>`CODEX_HOME`<br>`configured_app`<br>`Store.atomic` | Cloud Run starts the pinned image with the mounted Edu credential. Firestore holds the durable case, revision, decision and loan state. [Deployment runbook](agent_docs/DEPLOYED_SHOWCASES.md#ordinary-deployment) · [Restart and redeploy proof](eval/results/checkpoint5-ordinary-durability.json) |

Validate the map and its evidence paths from a checkout of the release documentation.

```powershell
uv run --locked python scripts/verify_capability_map.py
```
