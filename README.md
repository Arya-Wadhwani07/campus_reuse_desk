# Campus Reuse Desk

Campus Reuse Desk is an equipment-loan application under development for CSCI 599 Assignment 4. It is designed for day-to-day use by requesters, equipment operators, and staff reviewers. Hermes assembles multi-department equipment bundles and pickup itineraries. An assigned reviewer must approve an exact proposal revision before the application changes any loans in Firestore. The recorded showcases will use synthetic campus data to demonstrate the same application workflows.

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

1. **New equipment loan.** Hermes retrieves a missing cart-release rule, verifies pickup availability, and revises the itinerary when an early loading slot becomes unavailable. A reviewer approves the revised proposal and the console shows the confirmed loan.
2. **Two-event recovery.** A North Hall closure displaces two approved loans. A competing booking makes the reviewed proposal stale, so Hermes searches for an alternative, obtains an Engineering operator confirmation, and replans. Staff approve the new revision and the app applies the coordinated amendments once.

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

For the full suite, install the Google Cloud CLI Firestore emulator component and a compatible Java runtime. Start the emulator in one terminal and run the tests in a second terminal. [Firestore emulator documentation](https://docs.cloud.google.com/firestore/native/docs/emulator)

```powershell
gcloud emulators firestore start --project=demo-capstone-reuse --host-port=127.0.0.1:8789
```

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8789'
uv run pytest -q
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

_To be completed against the final commit with verified file paths and line ranges._

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Agentic RAG with iterative retrieval | | | |
| Advanced Feature 2 | Multi-step planning with self-correction | | | |
| Advanced Feature 3 | Human-in-the-loop approval | | | |
| Guardrail 1 | | | | |
| Adversarial Evals | 3+ prompt injection tests | | | |
| Evaluation Harness | Custom task-success harness | | | |
| Deployment / Persistence | Cloud Run Instance + Firestore | | | |
