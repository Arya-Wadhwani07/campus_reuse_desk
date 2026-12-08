# Aditya’s backend workflow

**Working branch:** `aditya` after the shared planning update is available. Own Cloud Run, Firestore, authentication and role checks, the application API, Hermes, policy retrieval, department adapters, itinerary validation, reservation execution, and backend verification. Arya owns the browser console. Use the [project specification](CAPSTONE_PROJECT_SPEC.md), [requirements](REQUIREMENTS.md), and [Assignment 4 master](reference_docs/Assignment_4_Description.pdf) as the acceptance references.

Work through the checkpoints in order. Record the command or run ID, result, and any open issue in [CONTEXT.md](CONTEXT.md) and later in `STATUS.md`. Finish and test the entire backend, including Hermes and both deployed workflows, before Arya starts the console. Use role-checked test or demo environments for reset and contention controls.

## 1. Use the defined API contract

Use [API_CONTRACT.md](API_CONTRACT.md) as the implementation reference. The feature work in phases 3–5 includes the v1 FastAPI routes and Pydantic 2 models. Put schema types in `src/campus_reuse_desk/contracts/` and JSON routes in `src/campus_reuse_desk/web/api/`. Keep authorization and workflow rules in the application service used by both the JSON router and the console router.

- Implement normal intake for loan requests and staff disruption reports. Persist and queue each case before returning its ID. Build case reads, timeline cursors, citations, inventory, loans, and operator queue to match the API.
- Bind reviewer and operator writes to the exact revision or request. Validate permissions and state using current durable data. Return the listed status codes and typed errors.
- Translate the checked-in [new-loan samples](../fixtures/contracts/v1/new_loan.json) and [recovery samples](../fixtures/contracts/v1/coordinated_recovery.json) into route and contract tests during implementation.

**Check:** During implementation, validate both examples with Pydantic and test that the application returns the required fields, status codes, and outcome transitions. Update the contract and examples from verified results before handing them off.

## 2. Prove the Cloud Run and provider path

After project, region, and budget are approved, create an isolated capstone environment for a **Cloud Run Instance**, Firestore, Logging, and Monitoring. Set up the runtime identity and secure credential storage. Use a minimal deployment with a health route, one scoped project tool, and a test Firestore write/read. Connect **USC ChatGPT Edu via Hermes’ native Codex OAuth**. Test GPT-5.6 Sol if the account offers it. Use **Claude Sonnet 5.5 via the paid Anthropic API** if Edu OAuth is unsuitable and paid use is approved.

- Verify the actual tool list exposed to the deployed Hermes run, a real tool call and result, model-turn and session token usage, a workable sign-in recovery path, and a correlated log event. Pin the verified build and model after that check.
- Keep local Hermes state out of Git. Record the cloud resource identifiers, deployment method, and cost assumptions without including credentials.
- USC Edu has device codes disabled. Use the Codex CLI's interactive browser login with a separate `CODEX_HOME` outside the repository and file-based credential storage. Select USC ChatGPT Edu, then transfer the fresh grant privately to the approved capstone instance and import it into the pinned Hermes auth store. The checkpoint used a temporary private import. Track durable credential storage and refresh recovery before unattended operation.

**Check:** A real deployed Hermes turn completes the project tool round trip. The app can read its own test write after an instance restart. The tool list, non-sensitive usage record, and logging evidence are available before feature implementation proceeds.

## 3. Build role scope, durable workflow, and commit behavior

Implement case and revision storage, operator requests and decisions, approvals, booking records, and audit events. Keep approval attached to one immutable revision. Keep requester, operator, reviewer, and staff projections distinct. Scope each recovery run to the reservation IDs calculated from its disruption. Use the authenticated, server-derived context on each tool and API call.

- Route reservation writes through the application. The agent may propose changes and request nonbinding operator availability. The authorized operator confirms only the specified asset and window, and the confirmation expires.
- Validate current versions, approved rules, compatibility, exact operator confirmations, and aggregate equipment and pickup demand in the transaction. Use shared records so competing booking paths check the same state. Commit the complete set and receipt together. Return the existing receipt for a matching replay.
- Persist the validated revision as `awaiting_review`, release the model run, and resume only through the assigned human review action. Publish the revision, typed conflict, and commit result to the timeline. Keep rejection and stale attempts inspectable.

**Check:** With the Firestore emulator, assert that an operator-only confirmation and a pending review both leave allocations unchanged. Test rejection, wrong roles, unrelated cases, mismatched confirmations, stale or over-capacity approvals, and aggregate demand that exceeds capacity even when each line fits. Repeated or concurrent decisions produce exactly one write set.

See the [implemented Firestore schema](WORKFLOW_STATE.md) and [checkpoint 2 results](STATUS.md#backend-checkpoint-2). Durable Edu OAuth setup can follow the local workflow and adapter checks. Complete private credential provision and refresh recovery before unattended live operation.

## 4. Build the policy corpus, department channels, and itinerary validator

Load the campus directory, policies, inventory, equipment compatibility, travel times, and pickup rules through validated configuration or imports. Seed synthetic records in the isolated evaluation environment. Create adapters for Facilities, the two department portals, and the Engineering operator queue. Use bounded full-text retrieval with document, section, and version IDs. Define expected outcomes independently of Hermes before running the fixtures.

- Keep authoritative travel times, pickup windows, precedence, and event deadlines in fixture or server data. Use them when validating ordered stops, required carts, equipment bundles, and setup deadlines.
- Arrange both fixtures so a useful required rule is absent from the first result. Set explicit resource quantities and slot capacities so a greedy early allocation to Event A leaves Event B short in the recovery case.

**Check:** Fixtures validate against the contracts. Adapter and policy tests cover wrong channels, fabricated citations, incompatible bundles, boundary times, missing rules, late routes, and authorized partial recovery. The 9:30 a.m. Engineering handoff produces a 9:58 a.m. ready time. A 9:50 a.m. handoff is too late.

See the [versioned campus data and adapter contract](CAMPUS_DATA.md) and the [checkpoint 3 emulator results](STATUS.md#backend-checkpoint-3).

## 5. Connect the Hermes workflows and verify each separately

Use a limited project toolset. Hermes starts from the persisted request or disruption, chooses resources and searches, records assumptions, asks for validation, and revises from returned facts. Persist progress as it occurs. Batch independent lookups, reuse the versioned policy index, and keep the evidence passed to Hermes focused. Measure queue, model, retrieval, and validation time separately.

1. **Allocation:** Use the [Showcase 1 fixture](CAPSTONE_PROJECT_SPEC.md#reference-scenarios). Hermes retrieves the missing cart rule and drafts a route using the 9:15 a.m. slot. Use a demo-only checkpoint after that draft so staff can place the competing booking before validation. Resume the workflow and let Hermes validate the draft and revise to 9:40 a.m. The revised plan is ready by 10:40 a.m. and only the approved revision creates a confirmed loan.
2. **Recovery:** Report the North Hall closure through the normal staff disruption route. Open the proposal for the two affected events, then place the scripted booking for the only USB-C adapter in the isolated evaluation environment. Verify stale approval leaves allocations unchanged. Hermes retrieves the Engineering pickup evidence, waits for the operator response, and submits the revised route. Approve that revision and replay the same decision.

**Check:** Both flows work through the API using deterministic integration tests and real model runs. Each model trace shows the reason for the follow-up search, the observed conflict, and a consequential plan change. The operator decline, timeout, and late-window variants end in the expected escalation. Application harnesses assert final Firestore state, including preserved chairs and one recovery commit receipt.

See the [local API and Hermes walkthrough](LOCAL_BACKEND.md) and [checkpoint 4 verification record](STATUS.md#backend-checkpoint-4).

## 6. Verify the full backend and hand it off

Backend verification is closed for the pinned retention image. The [handoff for Arya](BACKEND_HANDOFF.md) gives the source, access steps, walkthroughs, and open evaluation findings.

Start with the [USC Edu credential and restart check](EDU_OAUTH.md). Verify the dedicated secret at boot and run the scoped Hermes tool before and after a full instance stop and start.

Use a separate named Cloud Firestore evaluation database for each [deployed showcase](DEPLOYED_SHOWCASES.md). Confirm the full API is serving before seeding either fixture, and compare the committed case and receipt with a separate Firestore read.

For the [ordinary-workflow durability check](DEPLOYED_SHOWCASES.md#ordinary-intake-and-pending-review-durability), record the exact pending recovery revision and original booking before stopping the instance. Recheck both on restart, then deploy a new image digest and recheck again before approving the same revision.

Before handoff, use the deployed authenticated API to run a new, independently entered loan request and a disruption affecting an existing loan, plus both showcase cases. Verify real Hermes tool calls and follow-up retrieval, itinerary revision, operator confirmation, the pending-review gate, stale and repeated approvals, durable receipts, and restart recovery. Complete the backend security tests, including the three real injection runs against the operating evaluation environment. Record the observed API and planning latency, security traces, and any remaining limitations.

Use the [deployed guardrail evidence](../eval/injection/checkpoint5-deployed-guardrails.json) to match each case and run ID in Cloud Logging. Check the dashboard for request latency and the blocked-approval count and read back the alert policy. The [verification notes](STATUS.md#checkpoint-5-cloud-logging-and-monitoring) give the observed signals and the remaining alert checks.

Use the [warm planning benchmark](DEPLOYED_SHOWCASES.md#warm-planning-benchmark) for repeated deployed planning measurements. Include every initial plan and replan in the same case total and separate human waits from elapsed machine time. Share the [verified deployment measurements](STATUS.md#checkpoint-5-final-retention-warm-p95), [candidate comparison](STATUS.md#checkpoint-5-fewer-model-calls-at-2-vcpus), and [ordinary deployment runbook](DEPLOYED_SHOWCASES.md#ordinary-deployment) with the backend handoff.

Share the tested commit, startup instructions, deployed API access procedure, API contract and sample exchanges, role-based test account instructions, fixture reset procedure, and verification results. Share credentials through the authorized private channel. Arya begins console implementation after receiving this handoff.

**Check:** Each workflow works through real endpoints and Firestore with the verified Hermes model. A pending review survives restart and redeploy, allocations stay unchanged until approval, and approved replays return one receipt. Arya can independently reproduce both API walkthroughs using the handoff.

## 7. Capture grading evidence with Arya

After Arya builds the console, compare visible case state, revision IDs, and receipts with the verified backend. Run the full agent and one-pass baseline with the same versioned fixtures and model. Target warm p95 ≤1 second for intake, ≤3 seconds for visible progress, ≤30 seconds of machine planning for allocation or ≤45 seconds for recovery, and ≤2 seconds for the reviewer result. Track human waits, cold/restarted runs, and timeouts separately. Combine observed results, model and fixture versions, sample sizes, dates, tokens, weekly cost assumptions, failures, and the verified injection traces in the report. Complete the README Capability-to-Code Map against the frozen source.

**Check:** Both deployed showcases replay reliably. The 5–10 minute video, slide deck, evaluation report, source map, and individual process logs match the verified behavior. Each teammate reviews the grading claims and supplies their own process log.
