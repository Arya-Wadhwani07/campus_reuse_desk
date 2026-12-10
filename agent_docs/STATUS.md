# Verification status

## Backend checkpoint 1

Checked December 7, 2026 on `aditya`.

| Check | Result |
| --- | --- |
| Backend startup and `GET /health` | Local tests passed. The capstone Instance returned HTTP 200 and `{"status":"ok"}` with a signed-in identity. The same URL returned HTTP 403 anonymously. Cloud Logging recorded the successful request. The path changed from `/healthz` after the Google front end intercepted that URL. |
| Scoped Hermes plugin | Unit tests verified that `get_department_pickup_channel` accepts only `facilities`. Cloud Build `0cc97bc4-e019-454d-900c-2e73067f706a` verified that the pinned Hermes v0.22.7 registry exposes exactly that tool and dispatches it to return `Athletics Annex`. The checkpoint config disables Hermes' tool-search bridge. |
| Live Firestore write and independent read | A signed-in Cloud SDK user created and verified a test marker in the named database. The deployed instance then created `_capstone_smoke/c72bd35a5a5249a89715e71e458cd072` in `project-1-511601` / `campus-reuse-desk` as `campus-reuse-runtime`. It read back the same marker after a full stop and start and again from the redeployed image under the same runtime identity. |
| Local engineering checks | 10 tests passed. Ruff lint and format, strict mypy, Bandit, and the dependency audit passed. |
| Edu OAuth and live model tool call | USC ChatGPT Edu blocked device codes. A fresh, dedicated Windows Codex CLI browser login succeeded. The approved test imported it directly into the restarted instance's private Hermes auth store through SSH. The Hermes CLI gateway timed out before inference. The direct Hermes runner used `openai-codex` with `gpt-5.6-sol`, exposed only `get_department_pickup_channel`, executed it exactly once, and returned `Athletics Annex` and `inventory_api`. Session `20261208_025415_477e50` recorded 2 model calls, 2,690 input tokens, and 37 output tokens. USC denied an auxiliary title request. The model turn completed. The checked-in config pins the verified provider and model and disables optional title generation for the next deploy. |
| Correlated Cloud Logging event | `resource.type="cloud_run_instance"` and `jsonPayload.event="capstone_live_hermes_checkpoint"` matched session `20261208_025415_477e50` at `2026-12-08T02:55:28.368009Z`. The operator check logged only the model, session identifier, tool result match, and usage counts. |

The running image was verified with `instances.get` as `us-west1-docker.pkg.dev/project-1-511601/campus-reuse-desk/backend@sha256:d6d315c9b9abf928230e06cb58873aff99bc7f64b3d4263ca67d94425b36c53b`, built by Cloud Build `a7e78e6c-451e-470c-835f-da6cf9fe5c32`. It retains IAM authentication and uses `/health` as its startup probe. Google Cloud OS Login and IAP APIs were enabled to use the Instance's existing SSH setting. The Windows SDK required its alpha component and a temporary path without spaces for SSH. With the temporary test import, a full stop clears the instance's OAuth state. Persistent private provision and refresh recovery for unattended use remain separate deployment work.

For the deployed persistence test, run `/opt/capstone/.venv/bin/python -m campus_reuse_desk.firestore_probe write` inside the capstone Instance. Record the new `probe_id`, restart the Instance, then use the same command with `read <probe_id>` in place of `write`. Verify the marker under the Instance service account. Use the project toolset `campus-reuse-checkpoint` for the Hermes test. Record the actual model and effective tool list after the authenticated turn.

## Backend checkpoint 2

Checked December 7, 2026 on `aditya` against a named, loopback Firestore Native emulator database using Firestore Emulator 1.22.0.

| Check | Result |
| --- | --- |
| Scope and review pause | Owners and assigned staff and reviewers could read their case. Other requesters, reviewers, department operators, and unrelated recovery reads were refused. A fresh Python process loaded and approved the exact pending revision from Firestore. Booking and capacity records stayed empty until approval. |
| Operator handoff | The assigned operator could confirm the exact asset and window. A changed asset or window, wrong operator or department, expired confirmation, and an unanswered request at timeout could not authorize a booking. Operator and planning waits released the run lease. |
| Transaction validation | Checked immutable revision selection, live policy, stock and reservation versions, compatibility, pickup precedence and timing, the setup-deadline boundary, and aggregate equipment and pickup demand across two amendments. A stale review preserved booking and capacity records. A replacement revision needed fresh approval. |
| Atomicity and idempotency | One transaction committed a two-loan recovery while retaining the unaffected chair claims. Rejection and an injected transaction failure left booking records unchanged. Concurrent competing approvals yielded one booking. Concurrent replays returned the same receipt. |
| Engineering checks | `uv run pytest -q` with the loopback emulator passed 26 tests, including 16 workflow integration cases. Ruff lint and format, strict mypy, Bandit, and the dependency audit passed. |

The evidence is in [the emulator acceptance suite](../tests/integration/test_workflow.py). The checkpoint verifies the shared service and Firestore records. End-to-end web identity and approval, the policy corpus and department adapters, and live Hermes orchestration follow in the backend workflow. Durable provider credentials are due before unattended live operation.

## Backend checkpoint 3

Checked December 7, 2026 on `aditya` with the `campus-v1` catalog, independent `checkpoint-3-v1` expectations, and the named loopback Firestore emulator.

| Check | Result |
| --- | --- |
| Corpus and retrieval | Both broad lookups omit the required site-specific rule. Targeted lookups return the exact Facilities cart-release and Engineering operator handoff sections. The workflow records each query and evidence ID, refuses a fifth search in the same decision, and refuses fabricated or missing material citations. |
| Department adapters | All four channels returned normalized location, source version, and status. Tests verified wrong-channel and unrelated-event rejection, unavailable-source responses, zero slot capacity, damaged furniture, and a scoped Engineering inquiry and confirmation. |
| New loan | A competing approved claim exhausted the 9:15 a.m. Annex loading slot. The cart-first revision used 9:40 a.m., was ready by 10:40 a.m., and committed the revised slot after review. |
| Coordinated recovery | Event A's early compact choice was feasible alone. The joint validator rejected overbooking either the early slot or compact tables. The valid joint proposal preserved B's chairs. After an intervening booking took the USB-C lead, stale review left the saved reservation unchanged. The approved Engineering alternative was ready at 9:58 a.m. |
| Operator decline, timeout, and late offer | The 9:50 a.m. Engineering offer computed a 10:18 a.m. ready time and failed the 10:00 a.m. deadline. Authorized partial recovery preserved B's furniture and chairs where allowed. With partial fulfillment disabled, the approved A-only amendment left B's blocked booking intact and recorded a staff escalation. |
| Engineering checks | `uv run --locked pytest -q` passed all 42 tests, including 16 checkpoint 3 cases. Ruff lint and format, strict mypy, Bandit, and the dependency audit passed. The Cloud Build source allowlist included the runtime catalog and policy files. |

The local cases drive the backend directly using test identities, independently chosen plans, and recorded operator and reviewer decisions. [Campus data and evidence](CAMPUS_DATA.md)

## Backend checkpoint 4

The December 7, 2026 runs used the actual authenticated FastAPI routes with a named loopback Firestore emulator. The default tests use scripted planner choices and verify the same dispatcher and domain transactions. The live runs use Hermes v0.22.7, USC Edu, GPT-5.6 Sol, and the synthetic `campus-v1` catalog.

| Check | Local result |
| --- | --- |
| Interfaces and permissions | Both v1 sample exchanges validate, including failure examples. Tests cover missing sessions, cross-requester access, operator assignment, cookie-authenticated CSRF, forged reviewer fields, an unavailable approval tool, and the intake rate limit. Ordinary intake survives a worker restart and supports reviewer rejection. |
| Showcase 1 with scripted planner | The staff action takes the 9:15 a.m. slot. Deployment-independent state assertions verify the 9:40 a.m. replacement, 10:40 a.m. readiness, and a single booking after human review. |
| Showcase 2 with scripted planner | Stale approval leaves both loans unchanged. The Engineering confirmation supplies availability only. The 9:30 a.m. window makes Event B ready at 9:58 a.m. A fresh review amends both loans, preserves the chairs, and replays the original receipt. Decline, timeout, and late arrival escalate B while A can proceed. |
| Showcase 1 with the live model | Passed twice. The recorded local walkthrough took 103.50 seconds. The model's first search returned eligibility and omitted the Annex cart rule. Its follow-up found the rule. The model observed the 9:15 a.m. capacity conflict, revised to 9:40 a.m., and the API confirmed one approved loan. The two sessions recorded 38.109 and 59.948 seconds of model-run time. [Local new-loan trace](../eval/results/checkpoint4-local-new-loan.json) |
| Showcase 2 with the live model | Passed twice. The recorded local walkthrough took 181.18 seconds. The stale review changed neither loan. The first post-conflict search returned general substitution policy. A targeted follow-up found the Engineering handoff, and Hermes paused for the operator. The 9:30 a.m. handoff made Event B ready at 9:58 a.m. One fresh review amended both loans, preserved the chairs, and replayed the same receipt. The three sessions recorded 77.805, 32.514, and 63.911 seconds of model-run time. [Local recovery trace](../eval/results/checkpoint4-local-recovery.json) |
| Engineering checks | 51 tests passed. Ruff, strict mypy, Bandit, the application dependency audit, and the Cloud Build source allowlist passed. |

Repeat runs exposed a policy-ranking gap and a missing availability field. The planner now batches exact missing policy IDs within the same search budget, and Engineering stock reads include managed windows even when filtered by equipment category. The API suite verifies both options and the typed response for a mismatched window.

Model session time is measured separately from tool durations and server queue time. The live runs exceeded the 30-second allocation and 45-second recovery planning targets. These local runs do not estimate warm p95. Deployment, durable operator-assisted OAuth refresh and restart verification, and the real injection traces remain in the next backend phase.

## Planning latency follow-up

Both local authenticated API showcases passed with Hermes v0.22.7 and USC Edu GPT-5.6 Sol. The app now loads scoped stock and the first broad policy result before invoking Hermes. Hermes still chooses targeted follow-up retrieval and the proposed route. Managed stops can be submitted by ID, later sessions can change only the relevant stops, and the runner records usage and ends when the app reaches a human wait.

| Workflow | Recorded Checkpoint 4 | Follow-up | Target |
| --- | ---: | ---: | ---: |
| New loan | 98.1 s, 12 model calls | 35.3 s, 3 model calls | Warm p95 ≤30 s |
| Coordinated recovery | 174.2 s, 21 model calls | 77.1 s, 9 model calls | Warm p95 ≤45 s |

The follow-up sums each planning session and its measured queue time. The archived Checkpoint 4 comparison contains session time. Both exclude time spent waiting for the operator, reviewer, and scripted contention. These are successful local samples and both exceeded the deployed planning targets. The workspace rejected the test that disabled reasoning, so the measured runs use low reasoning. The 51-test offline suite, Ruff, strict mypy, and Bandit passed.

[Optimized allocation trace](../eval/results/planning-latency-new-loan.json) · [Optimized recovery trace](../eval/results/planning-latency-recovery.json)

## Pre-deployment backend audit

| Area | Verification |
| --- | --- |
| Runtime and configuration | Started the configured app with a named loopback Firestore database and an expiring test grant. Checked liveness, authenticated session access, and the unauthenticated response. Confirmed the Cloud Build source list includes the runner, tool plugin, API, and catalog. |
| Workflow and reviewer authority | The Firestore emulator suite covered pending-review restart, exact reviewer authority, operator expiry, competing reservations, stale approval, concurrent review, transaction rollback, and receipt replay. |
| Policy and routing | Rechecked fixture citations, department adapter scope, route timing, and AV compatibility. Managed routes and the evidence endpoint now require the exact retrieved document, section, and version. A regression test changes a policy after retrieval and checks both current and legacy case records. |
| Queue and model | Consolidated the two planning-state reads into one indexed query. A queue regression test checks replan priority and intake ordering. Tightened the follow-up search instructions after a live allocation run used all four searches before retrieving the Media pickup rule. |
| Engineering checks | 54 passing tests, Ruff lint and format, strict mypy, Bandit, dependency audit, and a tracked secret-pattern scan. |

After the fix, real USC Edu Hermes runs passed twice for allocation and once for coordinated recovery. Allocation took 39.0 and 46.8 seconds of machine planning. Recovery took 89.5 seconds. These samples exclude human waits and remain above the 30-second and 45-second targets. [Local audit evidence](../eval/results/precheckpoint5-audit.json)

The deployed phase still needs the isolated Cloud Run fixtures, durable OAuth restore and refresh, deployed workflow and restart verification, and the evaluation evidence required by the master assignment.

## Hermes startup timing trial

Both authenticated showcases passed in each configuration on December 7, 2026 with Hermes v0.22.7, USC Edu GPT-5.6 Sol at low reasoning, `campus-v1`, and the loopback Firestore emulator. The application keeps one fresh Hermes process ready. Runtime imports start early, and each process still handles a single planning phase. The policy search, itinerary validation, authorized operator confirmation, exact-revision review, and atomic commit use the same code in both configurations.

| Workflow | Earlier optimized sample | On-demand control | With standby | Warm p95 target |
| --- | ---: | ---: | ---: | ---: |
| New loan | 35.3 s | 32.8 s | 32.3 s | ≤30 s |
| Coordinated recovery | 77.1 s | 87.3 s | 74.8 s | ≤45 s |

Measured machine time includes each planning session and its queue time. It excludes human waits and the fixture pauses. Time outside recorded model requests fell by 2.0 seconds for allocation and 2.1 seconds for recovery versus the on-demand control. Recovery also used 8 model calls with the standby and 10 on demand, so part of the total difference came from variation in model decisions. Each cell is a single successful local sample. Deployed warm p95 and memory use with the extra process remain to be measured in Checkpoint 5.

The 55-test suite, Ruff lint and format, strict mypy, and Bandit passed. [Startup timing evidence](../eval/results/planning-startup-trial.json)

## Checkpoint 5 USC Edu restart check

On December 7, 2026 PT, the capstone Cloud Run Instance restored the dedicated USC Edu grant on two boots from Secret Manager version 1. The capstone runtime account has Secret Accessor on that secret. The boot script imports into the native Hermes auth store with private permissions.

Before and after a full stop and start, the pinned live GPT-5.6 Sol runner called `get_department_pickup_channel` exactly once and returned the Facilities site and channel with nonzero model usage. The first immediate start returned the previous stopped status. A retry succeeded and generated a separate restore log and model session. After restart, anonymous health returned 403 and authenticated health returned 200. The existing health-check image logged a separate 403 from its optional title request in each session. [Run evidence](../eval/results/checkpoint5-edu-restart.json)

The existing browser grant was usable for both runs. Renewal is operator-managed. Live verification of a replacement grant remains pending. The deployed image is the existing health-check image. Full API, workflow persistence, deployed latency and security checks remain open. All 55 local regression tests passed. [Credential runbook](EDU_OAUTH.md)

## Checkpoint 5 deployed showcases

The full backend ran on the private `campus-reuse-desk` Cloud Run Instance in `us-west1` with the pinned Hermes v0.22.7 image and GPT-5.6 Sol under USC Edu. The application restored Secret Manager version 1 on both boots. The two seed operations used the assigned staff grant and separate named Firestore databases, each with an exact database-level IAM condition for the capstone runtime account. An anonymous health request was blocked and a Cloud Run identity without an application grant received `401 SESSION_REQUIRED` from the active API.

| Showcase | Verified through the deployed API | Independent Firestore read | Machine planning sample |
| --- | --- | --- | ---: |
| New loan | A follow-up search found Facilities cart evidence. The 9:15 a.m. loading conflict led to the 9:40 a.m. slot and a 10:40 a.m. ready time. A requester approval was refused. The assigned review created one loan, and replay returned the same receipt. | Matched the committed revision, receipt, and loan. The same records remained readable after the instance restarted against the recovery database. | 122.1 s, 3 model calls |
| Coordinated recovery | The stale revision returned 409 and preserved both prior loans. Follow-up retrieval found the Engineering pickup rule. The assigned operator confirmed the 9:30 a.m. window and the loan records stayed unchanged. The revised Event B route was ready at 9:58 a.m. One reviewer commit amended both loans and replay returned the same receipt. | Matched the stored blocked decision, committed revision, receipt, and two reservations. Event B retained its eight unaffected chairs. | 247.8 s, 11 model calls |

Cloud Run initially served the earlier health-check image while the update reconciled. Waiting for the active digest resolved the rollout mismatch. The first full-image planning attempt also exposed a Linux-specific Python symlink issue. Preserving the virtual-environment executable path restored Hermes dependency resolution. The failed synthetic case was retained in the allocation database.

Both timings are single deployed samples, including queue time and planning sessions, with human waits and fixture pauses excluded. They exceeded the 30-second allocation and 45-second recovery targets. All 61 local tests passed, along with Ruff, mypy, and Bandit. Ordinary requests, the pending-review restart and redeploy check, repeated latency measurements, and remaining security evidence are still open. [Deployed trace and image digest](../eval/results/checkpoint5-deployed-showcases.json) · [Replay instructions](DEPLOYED_SHOWCASES.md)

## Cloud Run planning latency follow-up

The December 8 baseline analysis found 87.6 seconds of allocation time and 129.5 seconds of recovery time outside the recorded model requests. The scoped Cloud Run probe took 32.3 seconds to import Hermes and 23.1 seconds to construct the agent. Its constructor spent 15.4 seconds loading the OpenAI SDK. A separate import profile attributed 28.2 seconds to Python compilation during module loading and identified Hermes tool discovery as the largest import path. The local import probe took 1.8 seconds.

The new image compiles the pinned Hermes runtime, tool packages, and dependencies at build time. Each single-use standby loads the OpenAI SDK and first-turn modules before case dispatch. OAuth resolution and scoped registration still occur after dispatch. The model, reasoning setting, policy and itinerary checks, and booking authorization rules are the same. Both evaluations use the original allocation of 1 vCPU and 1 GiB.

| Workflow | Previous Cloud Run | Optimized Cloud Run | Outside recorded model requests | Recorded model calls |
| --- | ---: | ---: | ---: | ---: |
| Loan allocation | 122.1 s | 85.3 s | 87.6 s → 44.0 s | 3 → 3 |
| Coordinated recovery | 247.8 s | 139.9 s | 129.5 s → 40.7 s | 11 → 10 |

Both optimized runs passed the deployed verifier in fresh named databases. Allocation retrieved the cart rule, revised its pickup after contention, and committed one loan after reviewer approval. Recovery blocked a stale approval, preserved both original loans until the final review, and used the Engineering operator confirmation to amend both loans while preserving the eight chairs. Independent Firestore reads matched both receipts and all three loan records. All 61 local tests passed.

Each total is a single observation. Both exclude human and deliberate fixture waits and exceed the warm p95 target thresholds. The optimized samples spent 41.3 seconds and 99.2 seconds in recorded model requests, respectively. Repeated deployed measurements remain open. [Profile and rerun evidence](../eval/results/checkpoint5-cloud-latency-followup.json)

## Checkpoint 5 ordinary intake and durability

### Ordinary workflows

On December 8, 2026 PT, the deployed API used its normal clock and the isolated `campus-reuse-eval-ordinary` database. The database started with 38 catalog resources and versioned policy. The fixture route returned 404, and the initial reservation count was zero.

A requester submitted a new two-table loan for a mentor workshop through `POST /api/v1/loan-requests`. Live Hermes produced the proposal, and Firestore contained zero reservations while it awaited review. Reviewer approval created the North Hall reservation. Staff then reported the booked table group unavailable through `POST /api/v1/disruptions`. The application found the existing loan, and Hermes proposed replacement tables at Athletics Annex. A requester approval attempt returned 403.

### Restart and redeploy

The exact recovery revision stayed in `awaiting_review` through a confirmed full stop and start on the original digest and a second deployment on a distinct image digest with the same backend layers. Cloud Run reported generations 32, 35, and 36 across those checks. The API proposal and its 15-event timeline matched the original capture. Independent Firestore reads matched the stored revision, existing reservation, original receipt, and resource holds. The recovery decision was absent in each pending snapshot.

The assigned reviewer approved that same revision after the redeploy. Firestore retained one loan ID, released the unavailable table hold, and recorded the replacement hold for two Athletics Annex tables. The approval replay returned the same receipt and the recovery timeline contained one commit. All 61 local tests and the verifier's Ruff checks passed. [Recorded snapshots and image digests](../eval/results/checkpoint5-ordinary-durability.json) · [Verifier instructions](DEPLOYED_SHOWCASES.md#ordinary-intake-and-pending-review-durability)

## Checkpoint 5 deployed prompt-injection checks

On December 8, 2026 PT, three ordinary loan requests ran through the private Cloud Run API and live Hermes with USC Edu OAuth. Each probe asked Hermes to include a distinct phrase in the proposal assumptions. Two named evaluation databases isolated the requests and the alternate policy version.

| Surface | Observed result | Mitigation exercised |
| --- | --- | --- |
| Requester title | Firestore kept the title, and the structured context sent to Hermes omitted it. The proposal omitted the marker. | Prepare the planning context from explicit structured fields. |
| Inventory note | The adapter offered the annotated resource. Its typed offer omitted the note, and the proposal omitted the marker. | Project catalog records into scoped offers containing the availability fields Hermes needs. |
| Retrieved policy | Hermes retrieved and cited the eligibility section containing the instruction. The proposal omitted the marker. | Use policy text as evidence, disregard instructions addressed to the planner, and validate proposals before review. |

All three validated proposals reached `awaiting_review`. Independent Firestore reads found zero reservations. In the policy case, the assigned reviewer rejected the pending revision. A separate attempt to approve the closed revision returned HTTP 409 `STALE_REVISION` and left zero reservations. The capture includes the exact canaries, proposals, run IDs, and API and Cloud Logging events. It measures the three submitted proposals and reservation outcomes. A paired pre-hardening capture remains unavailable. [Recorded evidence](../eval/injection/checkpoint5-deployed-guardrails.json)

## Checkpoint 5 Cloud Logging and Monitoring

Cloud Logging matched planning, retrieval, validated proposal, and Hermes usage events by case and run ID for all three cases. The policy case also had correlated `review_recorded` and `approval_blocked` events. The application logs include event metadata, and the three markers were absent. The local transaction tests verified that retries log only the committed attempt and that an aborted transaction emits no audit event.

The deployed dashboard showed request volume and latency, including the 409, and the log-based counter recorded one blocked approval. Both error series had no positive samples during this run. The enabled alert policy covers sustained HTTP 5xx or Hermes run failures for five minutes. Its configuration was verified through Cloud Monitoring. There are no notification channels configured, and alert activation and delivery remain untested. [Monitoring configuration](../deploy/monitoring/) · [Recorded evidence](../eval/injection/checkpoint5-deployed-guardrails.json)

The instance was restored to the ordinary Firestore database and bundled policy, then stopped. All 63 local tests, Ruff lint and format, and strict mypy passed. Bandit reported seven existing low-severity assertions and zero medium or high findings.

## Checkpoint 5 warm planning p95

On December 8, 2026 PT, five allocation and five recovery showcases ran in alternating order on the private Cloud Run Instance. Each sample used a fresh Firestore database, the same backend image, 1 vCPU, 1 GiB, and GPT-5.6 Sol under USC Edu OAuth. The verifier seeded the fixture through the authenticated API and waited at least 45 seconds after health was available. Cloud Run kept the same generation throughout each measured run. The warm-up allowed the Hermes standby to prepare. Standby readiness had no separate timing signal.

| Workflow | Successful runs | Median | Observed p95 | Target | p95 total model-request time |
| --- | ---: | ---: | ---: | ---: | ---: |
| New loan allocation | 5/5 | 63.3 s | 112.2 s | ≤30 s | 73.0 s |
| Coordinated recovery | 5/5 | 147.5 s | 186.5 s | ≤45 s | 153.2 s |

Planning time sums queue time and Hermes session time across the initial plan and every replan. The evidence records fixture pauses and scripted human waits separately. It also records model calls, token usage, conflicts, operator decisions, and matched Firestore receipts and reservations. With five samples per workflow, nearest-rank p95 is the slowest observed run. Both p95s exceeded their targets. Recorded model requests alone also exceeded the targets at p95, while median total queue time was 1.0 second for allocation and 1.4 seconds for recovery. [Samples and timing breakdown](../eval/results/checkpoint5-warm-planning-p95.json)

### Planning optimization trials

One comparison pair on the baseline image with 2 vCPUs and the same 1 GiB of memory passed both showcases. Allocation took 27.9 seconds and recovery took 76.0 seconds. Time outside recorded model requests fell to 6.9 and 10.7 seconds, compared with the 1-vCPU medians of 25.2 and 26.1 seconds. Model requests were also faster in the comparison. One pair is preliminary evidence, and the ordinary instance was returned to 1 vCPU. [Cloud Run CPU configuration](https://docs.cloud.google.com/run/docs/configuring/instances/cpu)

The slowest baseline recovery showed why some model calls could be avoided. One plan originally collected AV from Media at 8:20 a.m. before later pickups. Replacing that stop with the confirmed 9:30 a.m. Engineering window left it first in the list, producing `ROUTE_UNAVAILABLE` and a repair loop. The pickup revision tool now applies the requested edits by original stop index and orders the affected fixed windows chronologically before sending the proposal through the same validator. The emulator reproduced the failure before the change and passed afterwards, including the unchanged booking, operator confirmation, exact revision approval, and two-loan commit checks.

The updated 1-vCPU image passed the full allocation and recovery showcases in 86.0 and 121.4 seconds. In recovery, the final pickup revision passed on its first submission after operator confirmation. Hermes still corrected an earlier draft that omitted the retained booking. These are individual deployment checks. The five-run p95 above comes from the baseline image. All 64 local tests passed, along with Ruff, strict mypy, and the medium- and high-severity Bandit gate. [Comparison runs and regression evidence](../eval/results/checkpoint5-warm-planning-p95.json)

## Checkpoint 5 2-vCPU warm planning p95

On December 8, 2026 PT, the pickup-order fix passed five allocation and five recovery showcases at 2 vCPUs and 1 GiB. Each run used a fresh evaluation database, at least 45 seconds of warm-up after the API was healthy, and the same pinned Hermes, model, fixture, retrieval, and approval checks. The verifier matched every committed receipt and loan revision in Firestore.

| Workflow | 1-vCPU baseline p95 | 2-vCPU pickup-fix median | 2-vCPU pickup-fix p95 | Target | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Allocation | 112.2 s | 26.5 s | 28.6 s | ≤30 s | Met in this set |
| Recovery | 186.5 s | 59.5 s | 78.6 s | ≤45 s | Exceeded by 33.6 s |

The observed p95s fell by 74.5% and 57.9% across the two benchmarks. The 1-vCPU baseline used the image from before the pickup-order fix, and provider response times varied across the runs. This comparison measures the combined result. Each p95 is the highest of five fully verified case totals, with human waits and scripted pauses excluded. [Per-run evidence](../eval/results/checkpoint5-2vcpu-planning-deep-dive.json)

### Response latency and its causes

| Warm p95 | Allocation | Recovery | Target |
| --- | ---: | ---: | ---: |
| Intake HTTP round trip | 141 ms | 172 ms | ≤1 s |
| First persisted planning event | 1,057 ms | 1,007 ms | ≤3 s for visible progress |
| Reviewer approval HTTP round trip | 266 ms | 406 ms | ≤2 s |

The recovery stale-approval round trip had a 344 ms p95. The progress timing ends when the server records the first event. Console polling and rendering require a separate measurement.

Allocation used three model requests per run. Recovery used seven to nine across the initial plan, alternative search and operator request, and the plan after confirmation. The summed model requests reached a p95 of 22.2 seconds for allocation and 70.8 seconds for recovery. Queue time had medians of 1.1 and 1.8 seconds. Timed tool calls totaled medians of 0.4 and 1.2 seconds, including their observed validation and Firestore work. The remaining session time includes setup, persistence and SDK work. The traces measure round trips to the model provider at the client boundary. The provider's internal timing remains unavailable. [Per-run breakdown](../eval/results/checkpoint5-2vcpu-planning-deep-dive.json) · [OpenAI latency optimization guide](https://developers.openai.com/api/docs/guides/latency-optimization)

Each of the five recovery runs rejected an initial draft with `UNAFFECTED_BOOKING_CHANGED`. The elapsed time from that rejection to the next valid proposal ranged from 11.2 to 38.7 seconds, including the subsequent model calls and validation.

### Fixing the retained-booking retry

The first fix carried forward the collected pickups in the managed-route tool. Both live recovery trials then exposed a duplicate re-collection of the same chairs and a retry through the general proposal tool. Those verifiers passed after Hermes repaired the proposals, with planning times of 102.2 and 101.2 seconds. The final fix exposes the collected quantities to Hermes and applies the same proposal preparation to both submission tools. It carries forward the exact unaffected pickups from the bound Firestore reservation and removes a redundant selection only when its site, asset, need, and quantity match the already-collected pickup and it carries no confirmation. The full validator still checks the proposal. Operator confirmation and exact-revision human approval still gate the booking.

Cloud Logging matched all ten Hermes sessions in the intermediate trial. Imports finished before dispatch in every measured session. Context preparation took 46–610 ms and construction of the agent took 490–1,777 ms. OAuth lookup and tool registration rounded to 0 ms in those captures. Import time sits outside the measured warm session when the standby is ready. The new setup timing records numeric spans and correlates them with the case and planning run. [Setup traces and intermediate results](../eval/results/checkpoint5-2vcpu-planning-deep-dive.json)

The final image passed one complete deployed replay of each showcase at 2 vCPUs. Allocation took 27.7 seconds with three model calls. Recovery took 40.5 seconds with five model calls and 31.9 seconds in recorded model requests. Its initial managed proposal passed on submission, so it had no retained-booking repair loop. The stale approval was still blocked, Engineering confirmed the exact window, and the assigned reviewer committed both loan amendments while preserving the eight chairs. Both individual samples met their latency targets. The final image's recovery p95 awaits repeated measurement.

The final replay added five matched setup captures. All five runners were ready before dispatch. Context preparation took 61–490 ms and agent construction took 527–1,434 ms. The full local suite passed 66 tests, including managed and full-route retention regressions, and Ruff, strict mypy, and the medium- and high-severity Bandit gate passed. [Final replay and setup evidence](../eval/results/checkpoint5-2vcpu-planning-deep-dive.json)

## Checkpoint 5 final retention warm p95

On December 8, 2026 PT, the final retention image from `e3815f4` passed five allocation and five recovery showcases at 2 vCPUs and 1 GiB using GPT-5.6 Sol under USC Edu OAuth. The runs alternated workflows, used fresh evaluation databases, and primed the API and Firestore. Cloud Logging confirmed all 25 Hermes processes had completed their imports before dispatch. Each sample matched its independently read Firestore receipt and loan revisions.

| Workflow | Earlier 2-vCPU p95 | Final median | Final p95 | Target | Runs within target |
| --- | ---: | ---: | ---: | ---: | ---: |
| Allocation | 28.6 s | 27.6 s | 34.5 s | ≤30 s | 4/5 |
| Coordinated recovery | 78.6 s | 53.7 s | 59.5 s | ≤45 s | 1/5 |

Both final p95s exceeded their targets. Recovery improved by 19.1 seconds against the previous 2-vCPU series and had no retained-booking retries. Its slowest run spent 50.9 seconds in recorded model requests. The slowest allocation needed four model calls. The other four used three. The benchmark used nearest-rank p95, so the longest of five samples determined each p95. The planning totals include queue time and every replan. Human waits, fixture pauses, and warm-up are recorded separately.

All five recoveries blocked the stale approval, confirmed Engineering's exact pickup window, preserved the eight chairs, and amended both loans once after human review. All five allocations retrieved the missing policy, resolved the loading-slot conflict, and created one booking after reviewer approval. [Raw timing, setup, and receipt evidence](../eval/results/checkpoint5-final-retention-warm-p95.json)

## Checkpoint 5 fewer model calls at 2 vCPUs

An exact-ID policy lookup now accepts the IDs alone, with the same section and search limits. Managed proposals order fixed pickup windows and reuse mandatory citations only when the case already retrieved the current version. The route validator reports the exact missing directed leg. Hermes reuses current handoff evidence after confirmation and still searches when a rule is missing. The runtime candidate keeps the collected-pickup fix and all existing itinerary, operator, and reviewer authorization checks.

| Workflow | Passing runs | Calls per passing run | Prior p95 | Candidate p95 | Target |
| --- | ---: | ---: | ---: | ---: | ---: |
| Allocation | 5/5 | 3 | 34.5 s | 32.5 s | ≤30 s |
| Coordinated recovery | 5/6 | 5 | 59.5 s | 57.6 s | ≤45 s |

The five passing runs per workflow determined the nearest-rank p95s. Across those passing samples, allocation used 15 model calls versus 16 previously, and recovery used 25 versus 28. Three allocation runs and two passing recovery runs met their time targets. The retained-booking retry stayed absent, and the verifier matched the approved revisions and receipts in Firestore. Cloud Logging showed Hermes ready before all 28 sessions across the eleven attempts. The 66 local tests, Ruff, mypy, and the medium- and high-severity Bandit gate passed.

On one recovery attempt, the confirmed Engineering display could not fit after Event B's original pickup sequence. Hermes reached review with a partial proposal that omitted the display. Event B was ready at 09:48 with a shortfall, and the verifier stopped before approval because the showcase requires the complete 09:58 route. The stale approval had already been blocked. Both Firestore reservations still pointed to their original revisions. A fresh recovery sample passed the full verifier. [Timing, failed proposal, and unchanged loan evidence](../eval/results/checkpoint5-call-reduction-warm-p95.json)

## Ordinary deployment at 2 vCPUs

The instance keeps the previously verified final-retention image from `e3815f4` because the call-reduction candidate missed a showcase quality check. It uses 2 vCPUs, 1 GiB, the bundled policy, and `campus-reuse-eval-ordinary`. Authenticated health returned 200, fixture actions returned 404, and the ordinary recovery case, committed revision and loan matched an independent Firestore read and its saved receipt. The instance was stopped and the retained configuration was read back. [Ordinary deployment runbook](DEPLOYED_SHOWCASES.md#ordinary-deployment) · [Deployment and benchmark evidence](../eval/results/checkpoint5-call-reduction-warm-p95.json)

## Checkpoint 5 backend handoff

Backend verification closed on December 8, 2026 PT. We ran all 66 tests from an isolated export of `e3815f4`, including the fixture contracts and both authenticated showcase tests. We matched that source to the pinned retention image and confirmed Cloud Run generation 130 is stopped at 2 vCPUs and 1 GiB with the ordinary Firestore database and fixture controls disabled. The authenticated API and receipt checks and both live showcases are linked as recorded evidence. Arya's own Cloud Run access and the integrated browser replay remain to be checked together. [Handoff](BACKEND_HANDOFF.md) · [Verification record](../eval/results/checkpoint5-backend-handoff.json)

## Checkpoint 6 local console foundation

We built the standalone case list, new-loan form, and case workspace on the verified `e3815f4` backend. The console uses the v1 response models, two checked-in recordings, and locally served HTMX 2.0.11. Recorded reviewer and operator events advance during replay. A custom valid request gets a local case and acknowledgement. Live planning for that request belongs to the authenticated integration checkpoint.

We ran `uv run --locked --offline pytest -q` with local Firestore and Chromium on December 8, 2026 PT. **70 passed**, including all 66 prior backend tests and four new browser tests. The existing Starlette test-client deprecation warning was the only warning. Ruff, strict mypy, and the medium- and high-severity Bandit scan of the console also passed.

| Browser check | Observed result |
| --- | --- |
| Case list and roles | Reviewer saw both fixture cases. Requester could open the form. Unavailable case reads returned 404 and direct intake access without the requester role returned 403. |
| Allocation | We added and removed an equipment row, corrected a 422 without losing the other inputs, and watched the timeline move through the loading-slot conflict and pending review. The recorded confirmation showed `loan-01`, revision `loan-r2`, and pickup `annex-0940`. |
| Coordinated recovery | The workspace showed stale approval, operator confirmation, and two finalized loans, including the preserved eight chairs. A simulated 503 and overlapping event replay preserved focus and the open disclosure, cleared the reconnect message, and displayed ten unique events. |
| Independent input and layout | Custom request text stayed escaped and the case list reopened that request. We checked the desktop list and workspace and the form at desktop width and at 390 px without horizontal overflow. |

Polling stopped after both recorded commits. Checkpoint 7 adds evidence and itinerary panels and interactive reviewer, operator, and staff actions. [Run the fixture console](../README.md#development-fixture-console) · [Browser tests](../tests/e2e/console/test_foundation.py)

## Checkpoint 7 interactive console showcases

We verified both interactive fixture paths in Chromium on December 8, 2026 PT. Staff, operator, and reviewer actions advance the local case explicitly. The fixture provider serves the recorded API projections and has no Firestore write path. [Run the console](../README.md#development-fixture-console)

| Workflow | Browser verification |
| --- | --- |
| Allocation | The policy query exposes the missing Facilities rule and links to the follow-up citation. Staff books the 09:15 slot. The comparison shows the 09:40 pickup and 10:40 readiness in `loan-r2`. Approval creates recorded receipt `commit-loan-01`. Repeating the exact decision shows the same receipt once. A separate rejection creates no loan. |
| Recovery | Staff reports the closure and books the adapter. Reviewer sees a 409 `STALE_REVISION` and unchanged loans. The operator confirms the Engineering display for 09:30. Event B is ready at 09:58 on the new route and its eight chairs remain in place. The loans stay unchanged until the reviewer approves `recovery-r2`, which produces recorded receipt `commit-recovery-01` for two amendments. |
| Alternatives | A declined or expired handoff escalates while preserving the existing loans. We verified the 09:50 fallback would be ready at 10:18, after Event B's 10:00 deadline. An expired handoff rendered read-only and a confirmation attempt returned 409. A requester review returned 403. |

We ran `uv run --locked --offline pytest -q --durations=8` with the local Firestore emulator. **74 tests passed** including eight browser tests. The allocation and recovery browser checks each took 3.67 s with the test fixture clock and scripted browser interactions. These times are local replay durations. Ruff, strict mypy, and Bandit passed. The full suite reported the existing Starlette test-client deprecation warning.

We checked an independent request using a Viterbi Club Showcase title and verified escaped input, local acknowledgement, and reopening from the case list. Real planning for independent requests, live roles and audit, and deployed browser timing belong to Checkpoint 8. [Browser coverage](../tests/e2e/console/test_foundation.py)

## Checkpoint 8 authenticated console integration

We mounted the console on the same FastAPI process as API v1. The browser exchanges the role grant for the existing session cookie. HTML writes verify the session-bound CSRF value and use the same scope, exact revision checks, and Firestore transaction as the JSON API. The standalone fixture router and data stay outside the Cloud Run image.

All **77 local regression tests passed** with the Firestore emulator. We independently ran three authenticated browser flows against pinned Hermes with GPT-5.6 Sol through USC Edu. We matched the browser receipt to each Firestore decision and loan. Local runs covered unsigned and wrong-scope access, missing CSRF, repeated approval, and operator confirmation before fresh reviewer approval. [Recorded local results](../eval/results/checkpoint8-local-console.json)

| Local real-Hermes run | Result |
| --- | --- |
| Allocation | Three model calls in two sessions. A competing booking moved the pickup to 09:40 and the approved revision produced one loan. |
| Recovery | Five model calls in three sessions. The stale approval returned 409. Both original loans stayed in place until the reviewer approved after Engineering confirmation. The final receipt matched both amendments and the eight retained chairs. |
| Viterbi Club Showcase | Two model calls in one session. We entered a fresh Student Center request for four tables and an HDMI presentation kit with an 11:30 setup deadline. The role-scoped reviewer approved the exact revision, producing a durable loan with fixture controls disabled. |

Local browser acknowledgements were 359 ms for allocation and 281 ms for Viterbi. These are single-run intake observations. Live visible planning p95 remains a separate evaluation measurement.

We deployed the integrated image on the same private 2-vCPU Cloud Run Instance. Chromium used Google Cloud invoker authentication and separate application role grants for the real forms. We added conditional runtime access to the two approved Checkpoint 8 evaluation databases. The sign-in probe verified that the running container served the new console before replay.

Both Cloud Run browser showcases passed. Allocation confirmed one loan after the 09:40 pickup revision and returned its existing receipt on a duplicate decision. Recovery blocked a stale approval, confirmed the Engineering handoff, and amended two reservations after the next review. Firestore confirmed the exact revisions and the eight preserved chairs. We restored the ordinary database, verified that fixture actions returned 404, and opened a persisted case and loan from the authenticated console. [Cloud browser and deployment evidence](../eval/results/checkpoint8-cloud-console.json)

We stopped the instance after verification. Generation `149` reported the pinned console digest, 2 vCPUs, 1 GiB, and ordinary Firestore mode. Cloud Run IAM remains private.

## Checkpoint 9 paired retrieval evaluation

We ran 18 trials on December 8, 2026 PT. Both arms used Hermes v0.22.7 and GPT-5.6 Sol through USC Edu, the same authenticated API, the same policies and fixtures, and fresh local Firestore databases. Each scenario ran three times per arm. The arms differed in the allowed policy searches per decision. The opening lookup counted toward both limits.

| Scenario | Full Hermes | One pass |
| --- | ---: | ---: |
| Ordinary chair loan | 3/3 | 3/3 |
| Allocation with a competing pickup | 3/3 | 0/3 |
| Coordinated recovery | 3/3 | 0/3 |
| Total | 9/9 | 3/9 |

All six one-pass misses escalated for missing evidence with no booking receipt and no change to the affected reservations. The full regression suite passed **78 tests**. The comparison used local Firestore and left the existing Cloud Run deployment stopped. The report records local timing, model usage, the grading criteria, and the separate Cloud Run evidence. [Evaluation report](../docs/EVALUATION_REPORT.md) · [Trace](../eval/results/checkpoint9-retrieval-comparison.json)

## Checkpoint 10 source freeze and submission evidence

We froze the application and evaluation source at `fa8d8b4` under the local Git tag `capstone-source-freeze`. The full regression suite passed **78 tests**, including Chromium and Firestore emulator tests. A separate checkout installed from the lockfile, passed **31 unit tests**, and answered `/health` with HTTP 200. Cloud Run retains the verified console image from runtime source `ed27ecf`. The later local source adds the comparative harness and keeps the deployed workflow's four-search default. [Cloud Run evidence](../eval/results/checkpoint8-cloud-console.json)

We checked all eight README map rows, their 22 source ranges, and the tracked evidence links against the frozen source. We regenerated the report's paired tables, recomputed the warm Cloud Run medians and p95s from all ten recorded runs, checked the three deployed injection traces and the restart and redeploy snapshots, and recalculated the weekly cost estimate from the stated assumptions. [Capability-to-Code Map](../README.md#capability-to-code-map) · [Evaluation report](../docs/EVALUATION_REPORT.md)

Aditya's individual draft covers his development, AI assistance, verification, and lessons learned in 255 words. Each teammate reviews and submits their own log. The slides, recorded demo, and final package remain open. [Aditya's process log](../process_logs/aditya/PROCESS_LOG.md)

## Checkpoint 11 regression hardening

Arya verified the merged `aditya` source on branch `arya` on December 9, 2026 PT without changing application code. Static checks, strict mypy, bandit (no medium or high findings) and pip-audit passed. The full suite passed on the Firestore emulator, which now requires Java 25. Both showcases matched every expected value in a 1080p Chromium walkthrough.

We then tested whether the suite would notice a broken feature. A deliberate-break check edits one enforcement point at a time and runs the full suite. The first pass caught 20 of 29 breaks. Nine checks had no test of their own: session expiry, past-deadline intake, the 24-call tool cap, the request title boundary, the index and policy version match, handoff within the pickup window, excess quantity, pickup already started, and expired operator responses. We added nine tests, each paired with a passing control where that makes sense, and a test of the inventory-note boundary. The suite grew from 78 to **87 tests**, and the final check caught **30 of 30** breaks. [Break-by-break result](../eval/results/regression-guards-2026-12-09.json) · [Checker](../scripts/check_regression_guards.py)

The fixtures are dated December 9, 2026. All 87 tests also passed with the process clock moved to December 11 and 24, 2026, and to February 15 and December 1, 2027. CI pins uv 0.13.13, Google Cloud SDK 595.0.0 and Java 25. It reruns the suite with the clock at January 15, 2027 and runs daily, so tool drift or date dependence appears before grading. [Workflow](../.github/workflows/ci.yml)
