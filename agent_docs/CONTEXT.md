# Campus Reuse Desk — Shared Project Context

This file is the handoff between every working session, human or AI, for **Arya** and **Aditya**. A new Claude Code, Codex or other assistant session should be able to read it and continue the project with no context loss. It is short on purpose: the rules live in [AGENTS.md](AGENTS.md), the requirements in [REQUIREMENTS.md](REQUIREMENTS.md), and this file says **where things stand right now**.

> **Mandatory rule for every session, whoever runs it.** Any change made in a session, whether by Arya, by Aditya, or by an assistant working for either of them, must update **this `CONTEXT.md`** and **every other Markdown file the change affects** (`AGENTS.md`, `REQUIREMENTS.md`, `STATUS.md`, `README.md`, the spec, and so on) **in the same commit or PR**. That means updating the "Current state" section, the requirement statuses, the open decisions, and adding a line to the session log below. A PR that changes code or decisions without these updates is incomplete and should not be merged.

## Start a new session here

1. Clone the repository and open its root folder in your editor.
2. Paste this into your assistant as the first message:

   ```text
   You are joining the Campus Reuse Desk capstone (CSCI 599 Assignment 4) as an expert
   applied-AI / agentic-systems engineer. Before doing anything, read in order:
   agent_docs/CONTEXT.md, agent_docs/AGENTS.md, agent_docs/REQUIREMENTS.md,
   agent_docs/CAPSTONE_PROJECT_SPEC.md, and agent_docs/reference_docs/Assignment_4_Description.pdf.
   Follow AGENTS.md as the working agreement. Make changes only inside this repository.
   Ask me before any decision you are unsure of. Every change you make must also update
   CONTEXT.md (current state + session log) and any other Markdown it affects, in the same commit.
   Then summarize the current state and the next tasks for <your name> before writing code.
   ```

3. For implementation, check out your personal branch (`arya` or `aditya`) after it includes the shared planning update. Confirm your working branch and follow the [version-control workflow](AGENTS.md#version-control-workflow).

## Reading order

| Order | File | Why |
| --- | --- | --- |
| 1 | `agent_docs/CONTEXT.md` | Where we are, what is next, who is doing what. |
| 2 | [agent_docs/AGENTS.md](AGENTS.md) | Rules: boundaries, structure, git workflow, testing standard, honesty rules. |
| 3 | [agent_docs/REQUIREMENTS.md](REQUIREMENTS.md) | Every graded requirement with an ID, owner, evidence and status. |
| 4 | [agent_docs/CAPSTONE_PROJECT_SPEC.md](CAPSTONE_PROJECT_SPEC.md) | The full product and technical design. |
| 5 | [agent_docs/reference_docs/Assignment_4_Description.pdf](reference_docs/Assignment_4_Description.pdf) | The professor's master spec and rubric. It wins any conflict. |

## Project in one paragraph

**Campus Reuse Desk** is an agentic equipment-loan coordinator for a fictional campus. Hermes Agent, running on a Google Cloud Run Instance, plans equipment bundles and pickup itineraries across four departments: Facilities, Media Services, Event Logistics, and Engineering AV, which has a human operator queue. When a disruption happens, Hermes recovers approved reservations. A staff reviewer approves or rejects each exact proposal revision in a web page. The application, not the model, validates and commits all changes in one Firestore transaction, and it blocks stale approvals. We claim three advanced features: **agentic RAG with iterative retrieval**, **multi-step planning with self-correction**, and **human-in-the-loop approval**.

## Deadline and plan

**Due Thursday, Dec 10, 2026, 11:59 PM PT.** Internal targets: code freeze Wed Dec 9 at 8 PM; submit Thu Dec 10 by 6 PM. The day-by-day plan is in [AGENTS.md → Deadline and schedule](AGENTS.md#deadline-and-schedule).

## Team

| Person | Track | Owns (see the module table in AGENTS.md) |
| --- | --- | --- |
| Arya | Team submission | Shared deliverables and his individual process log. |
| Aditya | Implementation | Verified backend on `aditya`; console and integration on `aditya-console`. [Backend workflow](Aditya_workflow.md) · [Console workflow](Arya_workflow.md) |

- **Shared:** use the selected [API contract and fixture responses](API_CONTRACT.md) and verify the integrated app and final grading evidence. Aditya is implementing the console after verifying the backend.
- **Individual:** each person writes and submits their own `process_logs/<name>/PROCESS_LOG.md` (200–300 words).

## Current state

_Last updated: 2026-12-08 by Aditya and Codex._

**Done**
- Read the master PDF, the spec, the brief and the Capability-to-Code Map template.
- Created the folder skeleton (see [AGENTS.md → Project structure](AGENTS.md#project-structure)), `.gitignore` and a README stub with an empty Capability-to-Code Map.
- Wrote the working agreement, requirements baseline, and this handoff. Requirement statuses remain tied to runtime evidence.
- Renamed the local project folder from `Capstone` to `campus_reuse_desk`.

- GitHub repository created: <https://github.com/Arya-Wadhwani07/campus_reuse_desk> (public). Local git initialized on `main` with `origin` set; first commit `a40f1a6` (scaffold).
- Added the **operations console** as a major team requirement (REQUIREMENTS §23, UI-01..UI-14), reflected in the spec and AGENTS.md.
- Tightened standards in AGENTS.md: checkpoint commits with Conventional Commits, typing/mypy, settings module, structured logging, pre-commit hooks. Added root `CLAUDE.md` and `AGENTS.md` pointers (D7 resolved).
- Aditya cloned the repository and verified a local `aditya` branch tracking `origin/aditya`. The shared planning update was prepared on his local `main` by request.
- Addressed the documentation audit: server-scoped recovery reads, app-owned commits with aggregate validation, evidence and timing requirements for the console, model constraints, and two showcase fixtures. Added both personal workflows.
- Finalized the console stack and API v1. Added versioned sample exchanges for both showcases.
- Clarified operational workflows, added normal staff disruption intake, and set measurable speed targets and the durable reviewer gate for both workflows.
- The planning PR merged into `main` at `1656cd7`, and Aditya synced `aditya` to that merge.
- Aditya provisioned the independent `campus-reuse-desk` Cloud Run Instance and named Firestore database in `project-1-511601`, `us-west1`, with the dedicated `campus-reuse-runtime` identity. The Instance was stopped after the placeholder check.
- Added the minimal backend, one Facilities-only Hermes tool, and an operator-run Firestore probe. The deployed health check and the runtime service account's Firestore write and read after restart passed. The pinned Hermes build exposed and dispatched one project tool. See [verification status](STATUS.md).
- Verified the USC Edu sign-in path using a fresh, dedicated browser login and a private import into the restarted Cloud Run Instance. Hermes v0.22.7 ran GPT-5.6 Sol, completed the Facilities tool call, and recorded session usage.
- Implemented the scoped Firestore workflow, operator handoff, exact-revision review gate, and atomic reservation commits. Named Firestore emulator tests verified approvals, competing capacity claims, and a two-loan amendment. See [checkpoint 2](STATUS.md#backend-checkpoint-2) and [workflow state](WORKFLOW_STATE.md).
- Implemented and verified the synthetic campus catalog, bounded versioned policy retrieval, four department channels, and itinerary and bundle validation. The emulator scenarios covered both reference paths and the decline, timeout, and late handoff alternatives. See [checkpoint 3](STATUS.md#backend-checkpoint-3).

- Connected the authenticated v1 API and the case-scoped Hermes tool loop. Added durable draft, queue, model usage, and timeline records. Both showcases passed locally through the API with scripted decisions and real GPT-5.6 Sol tool calls. Scripted API tests also covered operator decline, timeout, and a late handoff. See [checkpoint 4](STATUS.md#backend-checkpoint-4).

- Reduced model turns by providing scoped stock and conflict facts up front, submitting managed routes by ID, and handing off to humans directly from the tool result. See [local planning timing](STATUS.md#planning-latency-follow-up).

- Audited Checkpoints 1–4 before the deployed phase. The worker now uses one planning-state query, and case-scoped retrieval requires the exact policy version. See [the audit](STATUS.md#pre-deployment-backend-audit).

- Prewarmed a single-use Hermes process. Both authenticated live showcases passed locally with 32.3 seconds for allocation and 74.8 seconds for recovery. See [the startup timing trial](STATUS.md#hermes-startup-timing-trial) for the on-demand comparison and pending deployed measurements.

- Completed the first Checkpoint 5 step. Cloud Run restores USC Edu OAuth at boot from a dedicated Secret Manager version. The real Hermes Facilities tool passed before and after a full stop and start. See [deployment and renewal instructions](EDU_OAUTH.md).

- Deployed the full backend and verified both showcases with live Hermes in separate Cloud Firestore evaluation databases. Independent reads matched the approved cases, receipts, and loan records. See [deployed results](STATUS.md#checkpoint-5-deployed-showcases).

- Profiled slow Hermes startup on Cloud Run and moved Python compilation to the image build and lazy imports into the single-use standby. Both deployed showcases passed again at 85.3 seconds and 139.9 seconds. See [the performance follow-up](STATUS.md#cloud-run-planning-latency-follow-up).

- Verified normal loan and disruption intake on Cloud Run with showcase controls disabled. The exact pending recovery revision and original Firestore booking survived a full stop and start and a separate image redeploy. Approving the same revision amended the loan once. See [ordinary intake and durability](STATUS.md#checkpoint-5-ordinary-intake-and-durability).

- Ran three deployed instruction-following canaries and confirmed that all three proposals reached human review with zero reservations. Matched Cloud Logging events by case and run ID, verified live request metrics and the blocked-approval counter, and confirmed the sustained-error alert configuration. See [guardrail and monitoring results](STATUS.md#checkpoint-5-deployed-prompt-injection-checks).

- Measured five warm Cloud Run showcases per workflow. Baseline p95 was 112.2 seconds for allocation and 186.5 seconds for recovery. Ran a separate 2-vCPU comparison and verified the managed pickup ordering correction on both workflows at 1 vCPU. See [warm planning and optimization](STATUS.md#checkpoint-5-warm-planning-p95).

- Repeated five runs per workflow with the pickup fix at 2 vCPUs. Allocation p95 was 28.6 seconds and recovery p95 was 78.6 seconds. Traced model waits and the retained-booking repair loop, added runner setup telemetry, and validated shared proposal preparation for both submission tools. See [2-vCPU planning and response analysis](STATUS.md#checkpoint-5-2-vcpu-warm-planning-p95).

- Repeated five warm runs per workflow on the final retention image at 2 vCPUs. All ten passed the showcase checks. Allocation p95 was 34.5 seconds and recovery p95 was 59.5 seconds, with zero retained-booking retries. See [final retention benchmark](STATUS.md#checkpoint-5-final-retention-warm-p95).

- Removed avoidable policy and route repair turns in a candidate image. Five passing samples used three model calls per allocation and five per recovery. A separate recovery proposed a partial route after a travel conflict, so the deployment kept the verified final-retention image at the new 2-vCPU default. See [benchmark and ordinary configuration](STATUS.md#checkpoint-5-fewer-model-calls-at-2-vcpus).

- Closed Checkpoint 5 backend verification. Rechecked the pinned 2-vCPU deployment, reran the full test suite on the verified runtime source, and prepared [Arya's handoff](BACKEND_HANDOFF.md) for private delivery.
- Implemented the local case list, requester intake, and cursor-based workspace on the verified backend base. Both recordings use the standalone [development fixture console](../README.md#development-fixture-console).
- Added policy evidence, pickup itineraries, revision comparison, commit receipts, and interactive staff, reviewer and operator fixture actions. We verified both local browser showcases through their final outcomes.
- Wired the console to the authenticated Firestore service. Both local browser showcases and an ordinary Viterbi Club Showcase request passed with live Hermes through USC Edu. [Local evidence](../eval/results/checkpoint8-local-console.json)
- Verified both authenticated browser showcases on private Cloud Run. We restored ordinary Firestore mode and checked existing records without reseeding. [Cloud console evidence](../eval/results/checkpoint8-cloud-console.json)
- Evaluated full Hermes and one-pass retrieval over 18 live-model trials with the same policies, safeguards, and local Firestore fixtures. Full Hermes passed 9 of 9 and one pass passed 3 of 9. All six baseline misses escalated without altering reservations. [Evaluation report](../docs/EVALUATION_REPORT.md)
- Froze the verified application and evaluation source at `fa8d8b4` (`capstone-source-freeze`), checked the README map against the frozen code, and verified the evaluation report against the saved traces. Aditya's individual draft is in [his process log](../process_logs/aditya/PROCESS_LOG.md). [Release verification](STATUS.md#checkpoint-10-source-freeze-and-submission-evidence)

**Not done yet**
- The application browser grants were extended to noon PT on Dec 11. The capstone operator owns any new USC Edu provider login and secret version.
- Both planning p95 targets remain open. Repeated browser timing and alert delivery evidence are pending.
- Arya's verification on Dec 9 (branch `arya`, same tree as `aditya` at `27c1084`): ruff, format, strict mypy, bandit (no medium or high findings) and pip-audit clean; 39/39 unit and console browser tests; 78/78 full suite on the Firestore emulator (Java 25 required by the current emulator); capability map 8 rows and 22 ranges verified; both showcases walked in Chromium at 1080p with every value in the testing guide matching. Added GitHub Actions CI ([first run green](https://github.com/Arya-Wadhwani07/campus_reuse_desk/actions/runs/48462394765)) and verbatim attack records in the evaluation report.
- Regression hardening (Dec 9, `arya`): a deliberate-break check showed 9 of 29 enforcement points had no test. We added 9 tests (78 → 87) and the checker now catches 30/30 breaks. The suite also passes with the clock moved to 2027. CI pins its tools, runs a future-date pass, and runs daily until grading. See [STATUS checkpoint 11](STATUS.md#checkpoint-11-regression-hardening).
- The `capstone-source-freeze` tag cited in the README and STATUS exists only in Aditya's local clone. Aditya should push it (`git push origin capstone-source-freeze`) so graders can resolve it.
- Arya listed the remaining security and consistency work for Aditya in [ADITYA_FOLLOWUPS.md](ADITYA_FOLLOWUPS.md): freeze tag push, PR review, a high-stakes deployed injection attack, browser security headers, an authorization-matrix test, stale requirement statuses, and the missed p95 targets.
- **Open submission risks:** the technical slides are not started (hard cap: Presentation at most 7.5/15); Arya's process log is missing (−10 points for Arya); the demo target of 12–13 minutes conflicts with the master's 5–10 minutes unless the Piazza clarification is confirmed in writing.

**Next tasks, in order**
1. Use the frozen source and verified deployment to prepare the technical slides and rehearse the 12–13 minute demo. Document any recording pauses in the README.
2. Review the shared materials, finish each teammate's own process log, and prepare the Brightspace package.

## Key decisions

| Date | Decision | Where recorded |
| --- | --- | --- |
| 2026-12-06 | Claim exactly three features: Agentic RAG, Planning with self-correction, HITL approval. | AGENTS.md, REQUIREMENTS.md §4–6 |
| 2026-12-06 | Path 1: Hermes on a Cloud Run Instance, Firestore as the system of record, the app owns all writes and approvals. | AGENTS.md → Architecture rules |
| 2026-12-06 | Custom evaluation harness comparing the full agent with a one-pass retrieval baseline. | REQUIREMENTS.md §15 |
| 2026-12-06 | No code copied from Assignment 3; only lessons carried over. | AGENTS.md |
| 2026-12-06 | Python with `uv`, FastAPI, Pydantic, Firestore. Exact versions pinned when added. | AGENTS.md → Engineering standards |
| 2026-12-06 | Folder and repository name: `campus_reuse_desk`, matching the Python package name. | This file |
| 2026-12-06 | Build the role-scoped case workspace first. Use it for the new-loan and coordinated-recovery showcases. | REQUIREMENTS.md §23, AGENTS.md |
| 2026-12-06 | Assistants commit at every meaningful checkpoint on their working branch, using Conventional Commits. | AGENTS.md → Version-control workflow |
| 2026-12-06 | Aditya owns backend and Arya owns frontend. Edu OAuth is primary, and Claude is the paid fallback. | Personal workflows, REQUIREMENTS.md Q-01 |
| 2026-12-06 | Use FastAPI, Jinja2, HTMX, plain CSS, and a small browser script. Build the frontend and backend against API v1 with two fixture exchanges. | API_CONTRACT.md, Arya_workflow.md, REQUIREMENTS.md Q-06 |
| 2026-12-07 | Pin Hermes v0.22.7 and GPT-5.6 Sol after the deployed USC Edu tool test. Use a dedicated local browser login for operator-assisted recovery. | STATUS.md, deploy/hermes/config.yaml |

## Open decisions

The source of truth is [AGENTS.md → Open decisions](AGENTS.md#open-decisions) and [REQUIREMENTS.md → Open questions](REQUIREMENTS.md#open-questions-and-source-conflicts). Priority items are course guidance on public source, durable OAuth provision, and budget approval for any paid fallback.

## Session log

Append one line per session, newest last. Say who, what changed, and what is left half-done.

| Date | Who | What changed | Left open |
| --- | --- | --- | --- |
| 2026-12-06 | Arya + Claude Code | Scaffolded the project; wrote AGENTS.md, REQUIREMENTS.md and CONTEXT.md; moved the spec and brief into `agent_docs/` and the supplied files into `reference_docs/`; renamed the folder to `campus_reuse_desk`. | GitHub repo, A/B split, budget, model choice. |
| 2026-12-06 | Arya + Claude Code | Recorded the GitHub repo URL; initialized local git on `main` with `origin`; updated AGENTS.md D2 and the version-control section. | Initial push, collaborator, branch protection, visibility. |
| 2026-12-06 | Arya + Claude Code | First commit on `main`. On branch `arya/frontend-and-standards`: added the operations console requirement (UI-01..UI-14, Q-06, D8), checkpoint-commit and coding standards, root `CLAUDE.md`/`AGENTS.md` pointers. | Push and PR pending the visibility decision; D8 front-end stack. |
| 2026-12-06 | Arya + Claude Code | Pushed `main` publicly; renamed the working branch to the long-lived personal branch `arya` and pushed it; switched the branch convention in AGENTS.md to personal branches. Coding paused until Aditya is set up. | Aditya onboarding, branch protection, D8, PR from `arya` to `main`. |
| 2026-12-06 | Arya + Claude Code | Added the PR template; switched to merge-commit-only merges; opened and merged the first PR (`arya` → `main`); enabled branch protection on `main`; created the `aditya` branch. | Aditya's collaborator invite; CI check to require once CI exists; D1, D8. |
| 2026-12-06 | Arya + Claude Code | Recorded the collaborator invitation for Aditya. | Acceptance and local setup. |
| 2026-12-06 | Aditya + Codex | Completed the audit follow-up on local `main`. Set ownership and model choices, clarified permission and transaction requirements, added two demo cases and both personal workflows. | Shared contract sign-off, collaborator access, cloud setup, and implementation. |
| 2026-12-06 | Aditya + Codex | Selected the frontend stack, fixed the v1 API and browser boundaries, and wrote two versioned fixture exchanges and independent setup steps. | Publish the planning changes, then start console work and Cloud Run setup on the personal branches. |
| 2026-12-06 | Aditya + Codex | Clarified operational scope, separated showcase controls, and documented p95 response-time targets and the exact approval gate. | Implement and measure those behaviors after setup. |
| 2026-12-06 | Aditya + Codex | Recorded backend-first delivery. Aditya will verify the complete backend and Hermes before Arya starts the console. | Publish planning changes, sync `aditya`, then begin Cloud Run setup. |
| 2026-12-07 | Aditya + Codex | Synced `aditya`, implemented and deployed the health route, scoped Hermes plugin and Firestore probe. Verified IAM-protected HTTP, the Hermes registry dispatch, and runtime Firestore persistence across restart. | Deployed Edu OAuth tool turn, usage, and authentication recovery. |
| 2026-12-07 | Aditya + Codex | Verified a fresh capstone-specific USC Edu browser login and private import on Cloud Run. GPT-5.6 Sol ran one project tool and reported usage. | Durable credential provision and refresh recovery for unattended operation. |
| 2026-12-07 | Aditya + Codex | Implemented and verified role-scoped Firestore state, the operator wait, exact-revision review, and atomic booking behavior against the local emulator. | Policy corpus, department adapters, HTTP identity wiring, and live Hermes orchestration. |
| 2026-12-07 | Aditya + Codex | Added the campus policy corpus and catalog, all four channels, and validated itineraries. Verified both scripted showcase paths and partial recovery on the local Firestore emulator. | Live Hermes choices and authenticated HTTP, durable OAuth, and deployed showcase verification. |
| 2026-12-07 | Aditya + Codex | Added authenticated API routes, role and CSRF checks, and the pinned Hermes tool loop. Verified both local walkthroughs with the real model and with scripted decisions. | Planning latency, durable OAuth, and deployed backend verification. |
| 2026-12-07 | Aditya + Codex | Streamlined scoped stock reads, candidate submission, and review handoff. Measured local planning sessions against the Checkpoint 4 traces. | Deployed repeated warm latency, durable OAuth, and deployed verification. |
| 2026-12-07 | Aditya + Codex | Audited the existing backend, pinned retrieved citations to exact policy versions, and reduced planning-queue queries. | Configured cloud evaluation data, durable OAuth and deployed verification. |
| 2026-12-07 | Aditya + Codex | Compared single-use Hermes standby and on-demand startup through both real local showcases. Kept prewarming after the workflow and lifecycle checks passed. | Checkpoint 5 deployment, memory and warm p95 measurements, and durable OAuth. |
| 2026-12-07 | Aditya + Codex | Provisioned the dedicated Edu secret and verified two Cloud Run boots with live Hermes tool calls and a complete stop between them. | Deploy the full API, verify workflows and persistent records, and test operator renewal when a fresh grant is provisioned. |
| 2026-12-07 | Aditya + Codex | Released the full authenticated API, preserved the Linux Hermes virtual environment at launch, and verified allocation and recovery in isolated Firestore databases with independent receipt and loan checks. | Ordinary intake, pending-review restart and redeploy, deployed performance profiling, and security evidence. |
| 2026-12-08 | Aditya + Codex | Profiled cloud startup, precompiled Hermes dependencies, and preloaded first-turn imports in the isolated standby. Both live reruns and independent Firestore checks passed faster. | Repeated latency measurements, ordinary intake, pending-review durability, and remaining security evidence. |
| 2026-12-08 | Aditya + Codex | Verified an ordinary two-table loan, a staff-reported asset disruption, and matching pending-review and booking snapshots after Cloud Run restart and redeploy. Approved the original revision once. | Remaining security and monitoring evidence, repeated latency measurements, and console handoff. |
| 2026-12-08 | Aditya + Codex | Recorded three deployed injection probes, case-correlated Cloud logs, native Monitoring samples, a verified blocked-approval counter, and the enabled alert configuration. Restored and stopped the instance. | Repeated latency measurements, alert activation and delivery, evaluation report, and console handoff. |
| 2026-12-08 | Aditya + Codex | Recorded ten warm baseline timings and two comparison pairs. Fixed managed pickup ordering and verified it through the emulator and both deployed showcases. | Updated-image p95, remaining API and browser timings, evaluation report, and console handoff. |
| 2026-12-08 | Aditya + Codex | Measured five warm runs per workflow at 2 vCPUs, captured HTTP and Hermes setup timing, and checked retained pickups in both proposal paths. | Recovery target, repeated measurements on the final image, browser timings, evaluation report, and console handoff. |
| 2026-12-08 | Aditya + Codex | Verified five warm runs per workflow at 2 vCPUs on the final retention image. Captured the p95s, setup evidence, and exact Firestore results for all ten runs. | Both planning p95 targets, browser timings, evaluation report, and console handoff. |
| 2026-12-08 | Aditya + Codex | Verified fewer model calls across five passing samples per workflow and captured a failed partial recovery separately. Verified the ordinary Firestore database and approved image at 2 vCPUs and stopped the instance. | Both p95 targets and candidate release acceptance. |
| 2026-12-08 | Aditya + Codex | Reverified the pinned source and 2-vCPU deployment, reconciled the API notes with the runtime, and prepared Arya's private handoff. | Arya's live access check, console development, and joint integration evidence. |
| 2026-12-08 | Aditya + Codex | Built the Checkpoint 6 console foundation and two local fixture replays on the verified backend base. | Checkpoint 7 console actions and evidence panels, then authenticated integration. |
| 2026-12-08 | Aditya + Codex | Verified interactive allocation and recovery browser replays, including stale approval, exact operator confirmation, fresh reviewer approval, failure alternatives, and receipts. | Checkpoint 8 authenticated integration and deployed verification. |
| 2026-12-08 | Aditya + Codex | Verified authenticated console intake, operator confirmation, and review in three local real-Hermes browser runs with Firestore receipts. | Verify the pinned console build in Cloud Run. |
| 2026-12-08 | Aditya + Codex | Verified both private Cloud Run browser showcases at 2 vCPUs and confirmed ordinary Firestore mode with fixture controls disabled. | Comparative evaluation and final submission evidence. |
| 2026-12-08 | Aditya + Codex | Compared full Hermes with one-pass retrieval over 18 live-model trials, recorded the traces and evaluation report, and passed 78 local regression tests. | Release verification and final submission evidence. |
| 2026-12-08 | Aditya + Codex | Froze the verified source, checked the README map and evaluation evidence, verified a fresh local setup, and drafted Aditya's individual log from his reflections. | Slides, 12–13 minute demo, individual review, and submission packaging. |
| 2026-12-09 | Arya + Claude Code | Merged `aditya` into `arya` without changing `aditya`. Reran all checks and the full suite, walked both showcases in the browser, added CI (`.github/workflows/ci.yml`) and verbatim injection records in the evaluation report. | Slides, Arya's process log, video length confirmation, CI status check on `main`. |
| 2026-12-09 | Arya + Claude Code | Ran deliberate-break testing over all features and guardrails. Added 9 regression tests (87 total, 30/30 breaks caught), the committed checker, the clock-shift plugin, pinned and scheduled CI, and STATUS checkpoint 11. No application code changed. | Freeze tag push (Aditya), PR `arya` → `main`, slides, Arya's log, video. |
| 2026-12-10 | Arya + Claude Code | Wrote `agent_docs/ADITYA_FOLLOWUPS.md` with prioritized security, evidence and documentation follow-ups for Aditya. No code changed. | All nine checklist items in that file. |
