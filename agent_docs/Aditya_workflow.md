# Aditya’s backend workflow

**Working branch:** `aditya` after the shared planning update is available. Own Cloud Run, Firestore, authentication and role checks, the application API, Hermes, policy retrieval, department adapters, itinerary validation, reservation execution, and backend verification. Arya owns the browser console. Use the [project specification](CAPSTONE_PROJECT_SPEC.md), [requirements](REQUIREMENTS.md), and [Assignment 4 master](reference_docs/Assignment_4_Description.pdf) as the acceptance references.

Work through the checkpoints in order. Record the command or run ID, result, and any open issue in [CONTEXT.md](CONTEXT.md) and later in `STATUS.md`. Share the contract and sample payloads before starting independent development. Use role-checked test or demo environments for reset and contention controls.

## 1. Freeze the backend and frontend contract together

Agree on the first version of the case, loan request, itinerary, evidence, plan revision, conflict, operator confirmation, reviewer decision, and commit receipt contracts. Start with the examples under [Shared API, read scope, and commit contract](CAPSTONE_PROJECT_SPEC.md#shared-api-read-scope-and-commit-contract). Define the authorized actor, action, request payload, state transition, error response, and expected durable effect for each endpoint.

- Agree on the read operations for the case summary, timeline, citations, inventory, and operator queue. Provide a timeline cursor or case version so updates can resume after reconnect.
- Agree on the action operations for request submission, review approval and rejection, operator confirmation and decline, and authorized demo events. Put the case and exact revision or operator request ID in write contracts. Give approved commits a stable decision ID.
- Provide example payloads for pending, ready, stale, revised, rejected, committed, escalated, unauthorized, unavailable, and empty views. Use fictional account identities and scrubbed traces.

**Check:** Both teammates review the same versioned sample JSON and can explain the allowed transitions for both showcases. Each example validates against the shared schema. Arya can render the examples without a running Hermes instance.

## 2. Prove the Cloud Run and provider path

After project, region, and budget are approved, create an isolated capstone environment for a **Cloud Run Instance**, Firestore, Logging, and Monitoring. Set up the runtime identity and secure credential storage. Use a minimal deployment with a health route, one scoped project tool, and a test Firestore write/read. Connect **USC ChatGPT Edu via Hermes’ native Codex OAuth**. Test GPT-5.6 Sol if the account offers it. Use **Claude Sonnet 5.5 via the paid Anthropic API** if Edu OAuth is unsuitable and paid use is approved.

- Verify the actual tool list exposed to the deployed Hermes run, a real tool call and result, model-turn and session token usage, a workable sign-in recovery path, and a correlated log event. Pin the verified build and model after that check.
- Keep local Hermes state out of Git. Record the cloud resource identifiers, deployment method, and cost assumptions without including credentials.

**Check:** A real deployed Hermes turn completes the project tool round trip. The app can read its own test write after an instance restart. The tool list, non-sensitive usage record, and logging evidence are available before feature implementation proceeds.

## 3. Build role scope, durable workflow, and commit behavior

Implement case and revision storage, operator requests and decisions, approvals, booking records, and audit events. Keep approval attached to one immutable revision. Keep requester, operator, reviewer, and staff projections distinct. Scope each recovery run to the reservation IDs calculated from its disruption. Use the authenticated, server-derived context on each tool and API call.

- Route reservation writes through the application. The agent may propose changes and request nonbinding operator availability. The authorized operator confirms only the specified asset and window, and the confirmation expires.
- Validate current versions, approved rules, compatibility, exact operator confirmations, and aggregate equipment and pickup demand in the transaction. Use shared records so competing booking paths check the same state. Commit the complete set and receipt together. Return the existing receipt for a matching replay.
- Publish the immutable revision, typed conflict, and commit result to the case timeline. Keep rejection and stale attempts inspectable.

**Check:** With the Firestore emulator, demonstrate denial for wrong roles or unrelated cases, authorized reads across affected reservations, rejection of a mismatched confirmation, zero allocation changes for stale or over-capacity approvals, rejection of combined demand that exceeds capacity even when each line fits, and exactly one write set for repeated or concurrent decisions.

## 4. Build the policy corpus, department channels, and itinerary validator

Seed versioned synthetic contracts, policies, inventories, equipment compatibility, travel times, and special pickup rules. Create adapters for Facilities, the two department portals, and the Engineering operator queue. Use the corpus for bounded full-text retrieval with document, section, and version IDs. Define expected outcomes independently of Hermes before running the fixtures.

- Keep authoritative travel times, pickup windows, precedence, and event deadlines in fixture or server data. Use them when validating ordered stops, required carts, equipment bundles, and setup deadlines.
- Arrange both fixtures so a useful required rule is absent from the first result. Set explicit resource quantities and slot capacities so a greedy early allocation to Event A leaves Event B short in the recovery case.

**Check:** Fixtures validate against the contracts. Adapter and policy tests cover wrong channels, fabricated citations, incompatible bundles, boundary times, missing rules, late routes, and authorized partial recovery. The 9:30 a.m. Engineering handoff produces a 9:58 a.m. ready time. A 9:50 a.m. handoff is too late.

## 5. Connect the Hermes workflows and verify each separately

Use a limited project toolset. Hermes starts from the request or disruption, chooses resources and searches, records assumptions, asks for the relevant validation, and revises from returned facts. Persist each tool summary, citation, validation outcome, and revision so the interface can show progress. Keep tool timing separate from model usage.

1. **Allocation:** Use the [Showcase 1 fixture](CAPSTONE_PROJECT_SPEC.md#reference-scenarios). Hermes retrieves the missing cart rule and drafts a route using the 9:15 a.m. slot. Use a demo-only checkpoint after that draft so staff can place the competing booking before validation. Resume the workflow and let Hermes validate the draft and revise to 9:40 a.m. The revised plan is ready by 10:40 a.m. and only the approved revision creates a confirmed loan.
2. **Recovery:** Close North Hall through the application. Open the proposal for the two affected events, then place the booking for the only USB-C adapter. Verify stale approval leaves allocations unchanged. Hermes retrieves the Engineering pickup evidence, waits for the operator response, and submits the revised route. Approve that revision and replay the same decision.

**Check:** Both flows work through the API using deterministic integration tests and real model runs. Each model trace shows the reason for the follow-up search, the observed conflict, and a consequential plan change. The operator decline, timeout, and late-window variants end in the expected escalation. Application harnesses assert final Firestore state, including preserved chairs and one recovery commit receipt.

## 6. Hand off the backend and integrate

Share the tested branch, local startup instructions, the contract version, fixture reset procedure, demo accounts by role without credentials in Git, and where to see verification results. Arya connects the browser views to the same APIs. Review differences jointly and update contracts and test fixtures together.

**Check:** Each path works against the integrated backend without the frontend fixture adapter. A pending approval survives restart and redeploy. A scope denial through the browser leaves state unchanged. The browser and API show the same revision ID, decision, and resulting loan.

## 7. Capture grading evidence with Arya

Run the full agent and one-pass baseline on the same versioned fixtures and model with repeat runs. Record model and fixture versions, sample sizes, dates, latency, tokens, weekly cost assumptions, failure modes, and real traces for at least three injection tests against the operating demo environment. Keep detailed security evidence restricted as needed and curate the graded traces. Complete the README Capability-to-Code Map against the frozen source.

**Check:** Both deployed showcases replay reliably. The 5–10 minute video, slide deck, evaluation report, source map, and individual process logs match the verified behavior. Each teammate reviews the grading claims and supplies their own process log.
