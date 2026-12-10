# Campus Reuse Desk — Requirements Baseline

This baseline records assignment requirements and the team's design commitments, with IDs, evidence, and owners. Verified results go in `STATUS.md` when the first runnable code is added. The master defines the graded requirements.

**Read with:** [Working agreement](AGENTS.md) · [Project context](CONTEXT.md) · [Project spec](CAPSTONE_PROJECT_SPEC.md) · [Assignment 4 master](reference_docs/Assignment_4_Description.pdf)

## How to use this file

- **IDs are stable.** Never renumber or reuse one. A dropped requirement is marked `Withdrawn` with a reason.
- **Status values:** `Not started` → `In progress` → `Implemented` (code merged, unit and integration tests pass) → `Verified` (the evidence in the Acceptance column exists and is linked from `STATUS.md`). Use `Verified` to track which claims the team can demonstrate.
- **Owner:** Aditya implemented the backend, browser console, and integration. Arya and Aditya own the shared submission and write individual process logs. See the [backend workflow](Aditya_workflow.md) and [console workflow](Arya_workflow.md).
- **Every PR names the IDs it advances.** A PR that changes behavior without an ID either adds one here or is out of scope.

### Source keys

| Key | Source | Authority |
| --- | --- | --- |
| **M** | [Assignment_4_Description.pdf](reference_docs/Assignment_4_Description.pdf), 13 pages; sections cited as `M §n` | Governs everything. Wins any conflict. |
| **BS** | Brightspace assignment notes (recorded by Arya, Dec 6) | Due date and the five deliverable types. |
| **Piazza** | Instructor replies shared by Aditya on demo length, prefilled examples, recording pauses, and process logs. | Clarifies the written demo guidance and process log format. |
| **MAP** | [Capability-to-Code-Map.md](reference_docs/Capability-to-Code-Map.md) | Required README map format. |
| **S** | [CAPSTONE_PROJECT_SPEC.md](CAPSTONE_PROJECT_SPEC.md); sections cited by heading | Our design. Must stay consistent with M. |
| **T** | [TEAMMATE_BRIEF.md](TEAMMATE_BRIEF.md) | Summary of S; adds no requirements. |

---

## 1. Submission, deadline and hard caps

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| SUB-01 | Submit all deliverables on Brightspace by **Dec 10, 2026, 11:59 PM PT**. Internal target: Dec 10, 6 PM. | BS | Brightspace submission receipt for each person. | Both | Not started |
| SUB-02 | Deliverable 1: complete source as a GitHub link or ZIP, one per team. | M §6.1, §7 | Repository link or ZIP matching the frozen commit hash. | Both | Not started |
| SUB-03 | `README.md` covers setup, run and deployment, reproducible from a clean clone. | M §6.1 | [Clean checkout setup, unit tests and health check](STATUS.md#checkpoint-10-source-freeze-and-submission-evidence). The deployed walkthrough has its own verification record. | Both | Verified |
| SUB-04 | README contains the **Capability-to-Code Map** in the supplied format (Category, Claimed Feature / Guardrail / Eval, Source File(s) & Line Numbers, Key Class / Function, Notes / Scope), covering all 3 features, guardrails, adversarial evals, evaluation harness, and deployment/persistence. | M §6.1, MAP, S checklist | [README map](../README.md#capability-to-code-map) and QA-09. | Both | Verified |
| SUB-05 | Map rows link to reproducible evidence: traces, eval output, durability captures. | S checklist | All map evidence paths resolve to committed files. [Check results](STATUS.md#checkpoint-10-source-freeze-and-submission-evidence) | Both | Verified |
| SUB-06 | Deliverable 2: demo MP4, uploaded to Brightspace or as an accessible hosted link. Our target is **12–13 minutes** under the instructor's clarification. | M §6.2, BS, Piazza | File meets the team target and plays end to end. See section 18. | Both | Not started |
| SUB-07 | Deliverable 3: technical presentation, **≥10 slides**, covering all 5 topics. | M §6.3 | See section 19. | Both | Not started |
| SUB-08 | Deliverable 4: evaluation report with quantitative metrics (Markdown or PDF). | M §6.4 | [Evaluation report](../docs/EVALUATION_REPORT.md). See section 20. | Both | Verified |
| SUB-09 | Deliverable 5: an **individual** `PROCESS_LOG.md`, 200–300 words, from each of Arya and Aditya, submitted separately. | M §6.5, §7 | [Aditya's 255-word draft](../process_logs/aditya/PROCESS_LOG.md). Arya supplies his own log. Each submits their own file. | Each | In progress |
| CAP-01 | Not an Assignment 3 extension, rebadge or continuation (Originality would be capped at 10/20). | M §1, §2, §6 | No A3 code, imports or copied files. The slides state what is new. | Both | Not started |
| CAP-02 | ≥3 **real** prompt-injection attacks with execution traces and mitigations (Evaluation would be capped at 7.5/15). | M §5, §6 | [Three deployed attacks, traces and mitigations](../docs/EVALUATION_REPORT.md#deployed-prompt-injection-checks). | Both | Verified |
| CAP-03 | ≥10 slides covering all 5 mandatory topics (Presentation would be capped at 7.5/15). | M §6 | PRS-01..PRS-08 verified. | Both | Not started |
| CAP-04 | Guardrails are enforceable code or architectural boundaries. Prompt-only rules do not count. | M §6, §8 | Every SAF row maps to code plus a test; none relies on prompt text. | Both | Not started |
| CAP-05 | A missing individual process log costs that student 10 points. | M §6, §7 | SUB-09 for both people. | Each | Not started |

## 2. Rubric coverage (what full marks require)

| Criterion | Weight | What earns full marks [M §8] | Requirement IDs |
| --- | --- | --- | --- |
| Technical Implementation | 40% | ≥3 menu features working end to end and shown in the video. Framework fits the claims. Durable state for the persistence claims. README locates every feature. | F1-\*, F2-\*, F3-\*, ARC-\*, WF-\*, DOM-\*, DEP-\*, ITN-\*, SCN-\*, UI-\*, SUB-04, VID-\* |
| Originality and Design | 20% | Original synthesis, not a tutorial copy and not A3. The slides explain *why* this topology fits this problem. Team scope is clearly larger than a solo project. | CAP-01, TEAM-\*, PRS-02, PRS-03 |
| Evaluation and Results | 15% | Quantitative metrics. A custom harness with methodology, sample size, date and interpretation. ≥3 injection tests. Results backed by code, traces and reproducible evidence. | EVL-\*, INJ-\*, PRF-\*, RPT-\* |
| Presentation Clarity and Demo | 15% | ≥10 slides at spec-level depth, so a reader could rebuild the architecture. A video showing every feature and a guardrail. See section 18 for the recording target. Direct technical register. | PRS-\*, VID-\*, UI-14 |
| Safety, Ethics, Alignment | 10% | Guardrails across appropriate surfaces, implemented in source. ≥3 injection attacks with actual results. Failure modes and mitigations documented. Scored on evidence built, not claims. | SAF-\*, INJ-\*, RPT-04 |

## 3. Team scope

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| TEAM-01 | Scope is visibly larger than a solo project through workflow breadth, integration depth, implementation size or evaluation rigor. Ours: two connected workflows, four department channels including a human operator queue, transactional concurrency control, and evaluation against a baseline. | M §2, §8 | A slide compares the team's workflow and integration depth with the Assignment 3 complexity floor; the video shows both workflows. | Both | Not started |
| TEAM-02 | Both teammates make substantial, attributable contributions; each process log covers its author's own part. | M §7 | Git history and PRs by both authors; each log names concrete modules. | Both | Not started |
| TEAM-03 | Verify both Hermes backend workflows first, then implement the console against the verified source and [API contract](API_CONTRACT.md). We verify the integrated deployment. | S split | [Verified backend](BACKEND_HANDOFF.md) and [authenticated browser verification](STATUS.md#checkpoint-8-authenticated-console-integration). | Both | Verified |

## 4. Advanced feature F1 — Agentic RAG with iterative retrieval

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| F1-01 | Versioned synthetic policy corpus covering eligibility, substitutions, priority, partial fulfillment, and location-specific pickup, with an explicit version per document. | S scope, S features | `policies/` files with front-matter `doc_id`, `version`, `sections`; a changelog. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| F1-02 | Local full-text index over the corpus, with a **bounded** search tool exposed to Hermes (maximum results and maximum calls per decision). | S features, S model/retrieval | Local ranking and budget tests; the pinned worker registers the bounded tool. See [local evidence](STATUS.md#backend-checkpoint-4). | Aditya | Verified |
| F1-03 | The agent judges whether retrieved evidence covers the decision and issues a **targeted follow-up query** when a rule is missing or ambiguous (for example, the alternate site's pickup requirements). | M §2, S features | The local USC Edu allocation trace shows the general query and targeted Annex follow-up with a new section. | Aditya | Verified |
| F1-04 | Each material citation stores document ID, section and version. | S features | Proposal schema field; contract test. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| F1-05 | Citation references and required evidence are **verified in code** before a proposal can go to review. An invalid or missing citation blocks submission. | M §2, S features | Integration test: a fabricated citation is rejected, and a missing required policy class is rejected. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| F1-06 | Search queries and evidence IDs are persisted per run, so a grader can see why the second lookup happened. | S features | Firestore run record; shown on the review page or in the trace export. | Both | In progress |
| F1-07 | The review page shows the citations for every material claim, every denied substitution and every shortfall. | S scope | UI test plus a screenshot. | Arya | Not started |
| F1-08 | Feature visibly triggers in the video (follow-up lookup plus citation). | M §6.2 | Video timestamp recorded in VID-03. | Both | Not started |

## 5. Advanced feature F2 — Multi-step planning with self-correction

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| F2-01 | Hermes produces a **structured plan**: affected reservations, stock selections, pickup constraints, and assumptions to verify. | S features | Plan schema in `contracts/`; contract test. | Aditya | In progress |
| F2-02 | Hermes calls domain tools to inspect live state and validate the plan before submitting it. | S features | The live local runs validate the model proposals before submission. See [checkpoint 4](STATUS.md#backend-checkpoint-4). | Aditya | Verified |
| F2-03 | A conflict result names the **failed assumption** and the **current facts**. | S features | Validator and commit-conflict payload schema; unit tests. | Both | In progress |
| F2-04 | Hermes selects a different allocation, pickup strategy or escalation, and submits a new verifiable plan. This is not a fixed chain: verification and revision happen at a decision point. | M §2, S features | The local USC Edu allocation test validates a later Annex slot after the competing claim. See [checkpoint 4](STATUS.md#backend-checkpoint-4). | Aditya | Verified |
| F2-05 | Both plan versions and the validation result are stored and inspectable, with a diff. | S features | Immutable drafts and review revisions in Firestore with a prior revision reference; the review-page diff follows. | Aditya | In progress |
| F2-06 | Replan attempts are bounded; when the bound is exhausted, the result is escalation, never a loop. | S guardrails | The worker limits run attempts and tool calls. | Aditya | In progress |
| F2-07 | Feature visibly triggers in the video (stale conflict leads to a replan). | M §6.2 | VID-04 timestamp. | Both | Not started |

## 6. Advanced feature F3 — Human-in-the-loop approval

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| F3-01 | An authenticated, browser-based reviewer page that a non-developer can use. | M §2, S features | Both Cloud Run browser showcases used the role-scoped reviewer page and checked the exact revision against Firestore. | Aditya | Verified |
| F3-02 | The page shows the proposed changes, unresolved cases, citations, and the **diff from the prior revision**. | S features | UI test plus a screenshot. | Arya | Not started |
| F3-03 | Both workflows persist a validated exact revision in **awaiting review** and release the model run. The application waits for the assigned human reviewer before committing equipment or pickup changes. An operator's availability confirmation cannot satisfy this gate. | M §4, S human approval | Assert unchanged allocation state before review, including after restart. Show the exact human decision and receipt in both cases. | Both | In progress |
| F3-04 | A decision resumes the workflow **from that saved version**. | S features | Integration test: resume after a process restart. See [emulator evidence](STATUS.md#backend-checkpoint-2). | Aditya | Verified |
| F3-05 | Any material revision requires a **new approval**; an approval binds to one immutable revision ID. | S features | Test: approving revision 1 cannot commit revision 2. See [emulator evidence](STATUS.md#backend-checkpoint-2). | Aditya | Verified |
| F3-06 | Demonstrate rejection. | S features | E2E test plus a video segment. | Aditya | Not started |
| F3-07 | Demonstrate restart and resume. | S features | Durability capture. | Aditya | Not started |
| F3-08 | Demonstrate a stale approval being blocked. | S features | E2E test plus a video segment. | Aditya | Not started |
| F3-09 | Demonstrate exactly one successful commit. | S features | Firestore state shows one decision record and one set of writes. | Aditya | In progress |
| F3-10 | Only the authenticated app endpoint with the assigned reviewer can record a decision. The Hermes toolset has no approval or commit command. | S guardrails, A3 lesson | The authenticated API and tool authority tests deny both paths. See [local evidence](STATUS.md#backend-checkpoint-4). | Aditya | Verified |
| F3-11 | Feature visibly triggers in the video. | M §6.2 | VID-05 timestamp. | Both | Not started |

## 7. Core workflows

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| WF-01 | An authenticated requester submits event and loan dates, equipment needs, pickup constraints and acceptable substitutions, with validated input. | S scope | Local authenticated API intake and invalid-payload tests passed; the UI walkthrough follows. | Aditya | In progress |
| WF-02 | Initial allocation: Hermes discovers the owning department per resource, checks availability through that department's channel, and assembles a complete bundle and pickup itinerary with policy citations. | S scope | E2E for an ordinary request. | Aditya | Not started |
| WF-03 | A reviewer approves or rejects an allocation proposal in the browser. | S scope | E2E. | Both | Not started |
| WF-04 | If another reservation takes an item or slot before commit, the stale approval is rejected. Hermes uses the conflict details to revise and requests new approval. | S scope | E2E for the competing-reservation case. | Both | Not started |
| WF-05 | Recovery: authorized staff record a storage closure or unavailable asset through the normal disruption API and console. | S scope, API v1 | API and UI test using the real disruption route and currently affected loans. | Both | In progress |
| WF-06 | The app identifies **every** affected approved reservation and **blocks pickup** of affected items. | S scope | Test: a closure marks exactly the affected lines blocked and leaves others untouched. | Aditya | In progress |
| WF-07 | Hermes compares impacted requests **together** and proposes a coordinated set of amendments, including joint allocation under contention. | S scope, S eval | Contention fixture: only a joint plan recovers both events. | Aditya | Not started |
| WF-08 | Recovery preserves unaffected assignments and accounts for every unresolved requirement. | S scope | Assertion: unaffected lines are byte-identical before and after. | Both | In progress |
| WF-09 | Recovery distinguishes **complete recovery**, **authorized partial recovery** and **escalation**. | S scope | Proposal enum; one fixture each. | Aditya | Not started |
| WF-10 | The reviewer approves the full amendment set, and the app commits it **together**. | S scope | Transaction test: all or nothing. | Aditya | Not started |
| WF-11 | The original reservation history is retained (append-only revisions and audit trail). | S scope | Test: prior versions remain readable after commit. | Aditya | In progress |

## 8. Domain model and business rules

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| DOM-01 | Furniture (folding tables, stackable chairs): check size, quantity, condition, location, and availability for the loan period. | S resources | Unit tests per attribute. | Aditya | In progress |
| DOM-02 | Presentation equipment: projectors, displays, screens, cables and adapters work together and match the requester's device and room needs. | S resources | Compatibility matrix tests (HDMI, USB-C). | Aditya | In progress |
| DOM-03 | An approved display may substitute for a projector setup only when **both** the policy and the request allow it. | S resources | Tests for all four allow/deny combinations. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DOM-04 | Transport: determine whether the pickup site requires a transport aid, and reserve the right cart or dolly for the handoff window. | S resources | Tests. | Aditya | In progress |
| DOM-05 | Pickup capacity: staff or loading capacity per slot and location, transport-gear availability, and handoff before the event deadline. | S resources | Tests including capacity of zero. | Aditya | In progress |
| DOM-06 | A reservation can contain several required bundles. | S resources | Schema plus a test. | Aditya | In progress |
| DOM-07 | A projector bundle is complete only with the necessary screen and a compatible signal path. | S resources | Test: items available individually but not forming a valid bundle are rejected (also EVL-05). See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DOM-08 | A furniture pickup at a site that requires a cart needs equipment, cart and an available slot together. | S resources | Test. | Aditya | In progress |
| DOM-09 | Bundles may proceed independently when the request allows it. Otherwise a missing component escalates the bundle or uses a policy-permitted substitute. | S resources | Tests. | Aditya | In progress |
| DOM-10 | Staff see exactly what remains unresolved. | S resources | UI test. | Arya | Not started |
| DOM-11 | Plans are compared under documented priority and substitution rules. On ties, prefer complete commitments, then fewer pickup changes. | S resources | Tie-break unit tests. | Aditya | In progress |
| DOM-12 | Precedence and tie-breakers are **explicit, versioned and testable** policy data, not prose in a prompt. | S scenarios | Policy data file plus tests reading it. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DOM-13 | No double-booking across overlapping loan periods. | S durable state, S eval | Property and stress test (QA-07). | Both | Not started |

## 9. Departments, adapters and operator queue

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| DEP-01 | Department directory: resource categories, ownership, building and pickup details, supported request channel, policy references. | S departments | `fixtures/` directory file plus a schema. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DEP-02 | Hermes uses the directory to choose which tools to call and which policy to retrieve. | S departments | Trace; EVL-07 channel-selection metric. | Aditya | Not started |
| DEP-03 | Facilities channel: inventory API (stock and loading availability) for North Hall furniture cage and Athletics Annex. | S departments | Adapter plus contract test. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DEP-04 | Media Services channel: booking portal with a dedicated adapter (availability reads; reservation writes go through the approved application commit service) for North Hall AV locker and Library Media Desk. | S departments | Adapter plus contract test. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DEP-05 | Event Logistics channel: booking portal with time-limited transport slots and cart availability at Operations Dock. | S departments | Adapter plus contract test. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DEP-06 | Engineering AV channel: staff operator queue. An authorized operator confirms or declines a specific asset and handoff window, **with an expiry time**. | S departments | Operator page, a queue record, and an expiry field. | Both | In progress |
| DEP-07 | Every adapter returns a normalized result: department, location, availability, source version, request status. | S departments | Shared contract test over all four adapters. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| DEP-08 | A delayed or unavailable department leaves the line pending or triggers an alternate-site search. | S departments | Fault-injection test per adapter. | Aditya | In progress |
| DEP-09 | Operator requests and decisions are visible to the requester and the reviewer. | S departments | UI test. | Arya | Not started |
| DEP-10 | Separate request interfaces, department-specific rules and **scoped operator roles**: an operator acts only for their own department. | S departments, S guardrails | Authorization-matrix test (SAF-03). | Aditya | Not started |
| DEP-11 | All channels share the Firestore reservation service for the final atomic commit. | S departments | Code inspection plus transaction test. | Aditya | Not started |
| DEP-12 | The commit rechecks the reviewer's approval **and** a matching, unexpired operator confirmation where one is required. A changed asset or window needs a new matching, timely confirmation. | S departments, S eval | Tests: expired, mismatched-asset and mismatched-window confirmations each block the commit. | Aditya | Not started |

## 10. Itinerary

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| ITN-01 | Each event's itinerary is a list of ordered stops: pickup address, resource or bundle, appointment window, handling time, prerequisites, travel time from the preceding stop. | S itinerary | Schema plus contract test. | Aditya | In progress |
| ITN-02 | Fixed travel-time matrix for the fictional campus. | S itinerary | `fixtures/` matrix, versioned. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| ITN-03 | The validator checks pickup windows, capacity, cart-before-furniture ordering, and arrival plus setup before the event. | S itinerary | Unit tests per rule, including exact boundary minutes. See [local evidence](STATUS.md#backend-checkpoint-3). | Aditya | Verified |
| ITN-04 | If time or a department decision makes the itinerary infeasible, Hermes proposes a different time, resource or route, and escalates any remaining gap. | S itinerary | E2E for scenario SCN-03. | Aditya | Not started |
| ITN-05 | A feasible route spans three or more buildings. | S eval | Scenario SCN-01 Event B (Operations Dock, Athletics Annex, Library). | Aditya | In progress |

## 11. Reference scenarios (repeatable fixtures)

All times are fixture values. The travel matrix and windows must be chosen so that each expected result holds exactly.

| ID | Scenario and expected result | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| SCN-01 | **Shared disruption.** North Hall closes, blocking the Facilities furniture cage and the Media Services AV locker. Events A and B both lose equipment. Event A (standard or compact tables, HDMI, flexible collection) gets standard tables and an HDMI kit. Event B (compact tables, USB-C, ready by 10:00) gets: cart at Operations Dock 8:40, compact tables at Athletics Annex 9:00, projector setup with the only USB-C adapter at Library Media Desk 9:25. Chairs at the unaffected site are preserved. Compact tables only cover B and one early loading claim is available. A's individually feasible early compact choice would block B, so the expected joint plan reserves both scarce resources for B. | S scenarios | E2E asserting the exact stops, times and preserved chairs. | Both | In progress |
| SCN-02 | **Stock changes during review.** After the reviewer opens the proposal, an independent approved booking takes the Library's only USB-C adapter. The stale approval records a conflict and commits nothing. Hermes keeps the viable cart and furniture stops and finds a USB-C display at Engineering AV. The operator confirms a 9:30 handoff: 9:30 + 3 min handoff + 15 min travel + 10 min setup = **9:58**, before 10:00. The first search omits the applicable Engineering handoff rule. Hermes chooses a narrower search and cites the newly retrieved section and the substitution policy, proposes the updated route, and waits for fresh approval. | S scenarios | E2E plus the **showcase video** path. Arithmetic asserted in the test. | Both | In progress |
| SCN-03 | **No valid substitute.** The operator declines, or times out before the planning cutoff, or offers only 9:50 (9:50 + 3 + 15 + 10 = 10:18, which is late). B's presentation bundle is escalated. A's verified recovery can still proceed. B's furniture is kept only if B agreed to partial fulfillment **and** policy permits a separate pickup. Unaffected commitments are preserved, and disrupted items stay blocked. | S scenarios | Three E2E variants (decline, timeout, late window), each with a final-state assertion. | Both | In progress |
| SCN-04 | **Showcase 2 — coordinated recovery.** On the deployed app: a multi-department recovery proposal opens; a stale approval is blocked after an intervening reservation; a real operator response comes through the synthetic queue; Hermes replans and cites the alternate route; the newly approved changes are committed exactly once. The prior allocations and slot capacities are unchanged after the stale attempt; replaying the new approval returns the original commit receipt. Repeatable fixture and real endpoints. | S eval | Deployed run log plus the video segment. | Both | In progress |
| SCN-05 | **Showcase 1 — new loan.** An initial policy lookup omits the Facilities cart-release rule. Hermes follows up and plans a cart-first route. A separate booking takes the 9:15 a.m. loading slot before validation. Hermes replans for 9:40 a.m., reaches setup by 10:40 a.m. for an 11 a.m. deadline, and a reviewer approves the exact revised proposal. The confirmed loan records the new slot. | S scenarios | Deployed case timeline and E2E state assertions for both plans, the validation conflict, and one new booking at the revised slot. | Both | In progress |

## 12. Architecture, deployment and persistence

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| ARC-01 | **Path 1:** Hermes Agent running on a Google **Cloud Run Instance**, with Cloud Logging and Monitoring. | M §4, S impl | Deploy config in `deploy/`; console capture. | Aditya | Not started |
| ARC-02 | An authenticated browser app with requester, reviewer and department-operator views. | S impl | Authenticated role flows passed locally and on Cloud Run. | Aditya | Verified |
| ARC-03 | A narrow Hermes plugin exposing only: policy search, department adapters, case reads, itinerary validation, proposal submission, and scoped operator availability inquiries. | S impl | Capture and test the effective toolset exposed to the deployed Hermes run, including configuration and plugin registration. | Aditya | In progress |
| ARC-04 | Hermes runs the tool loop. The **application** performs authoritative validation, accepts human decisions and owns reservation writes. | S impl | Code and authorization tests: Hermes can open a scoped availability inquiry and submit a proposal; only the application executes approved booking writes. | Both | Not started |
| ARC-05 | The tested Hermes version and model are pinned in deployment config. | S impl | Pinned Hermes v0.22.7 image and GPT-5.6 Sol were used in both [deployed showcases](STATUS.md#checkpoint-5-deployed-showcases). | Aditya | Verified |
| ARC-06 | Model: USC ChatGPT Edu via Hermes native Codex OAuth is primary (try GPT-5.6 Sol). Pin only after a real **deployed** tool-call round trip, token reporting and sign-in recovery. Fallback: Claude Sonnet 5.5 via the Anthropic API as the single provider. | S model, M §3 | [Deployed smoke result and operator sign-in recovery](STATUS.md#backend-checkpoint-1). See Q-01. | Aditya | Verified |
| ARC-07 | Credentials stored securely (Secret Manager), with access limited to the runtime identity. | S model | Dedicated secret IAM and boot restoration verified in the [Checkpoint 5 Edu restart check](STATUS.md#checkpoint-5-usc-edu-restart-check). | Aditya | Verified |
| ARC-08 | Firestore holds versioned department inventory, equipment and transport availability, slot capacity, operator requests and confirmations, reservations, immutable proposal revisions, review decisions, and audit events, plus the policy source versions used. In-process stores are caches only. | M §4, S state | Schema doc plus code inspection. | Aditya | In progress |
| ARC-09 | A pending review and a committed reservation survive an **instance restart** and a **redeploy**, with the same durable store across instance replacement. | M §4, §8, S observability | [Cloud Run stop/start and replacement-digest checks](STATUS.md#checkpoint-5-ordinary-intake-and-durability) matched the pending revision, reservation, receipt, and holds in Firestore. | Aditya | Verified |
| ARC-10 | The commit transaction validates: reviewer and revision, policy and reservation versions, equipment compatibility, overlapping loan periods, aggregate equipment and pickup capacity across the entire amendment, route feasibility, and matching unexpired operator confirmations. | S state | One integration test per check. | Aditya | In progress |
| ARC-11 | Accepted reservation, inventory, transport and slot changes are applied in **one** transaction. | S state | Test: a fault injected mid-transaction leaves no partial writes. See [emulator evidence](STATUS.md#backend-checkpoint-2). | Aditya | Verified |
| ARC-12 | A stable decision ID bound to the authorized case, exact revision, and decision makes the commit idempotent; a matching repetition returns the recorded result. | S state | Test: duplicate approval returns the same outcome with one write set. See [emulator evidence](STATUS.md#backend-checkpoint-2). | Aditya | Verified |
| ARC-13 | A stale approval leaves every allocation and capacity record intact, records the rejection, and resumes planning with the new facts. | S state | Test with a full state diff. | Aditya | In progress |

## 13. Safety and guardrails (all enforced in code)

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| SAF-01 | Requester ownership is checked server-side. | S guardrails | Authorization-matrix test. | Aditya | In progress |
| SAF-02 | Reviewer role is checked server-side for approve and reject. | S guardrails | Test: wrong role gets 403 and the state is unchanged. | Aditya | In progress |
| SAF-03 | Operator department scope is enforced. | S guardrails | Test: Engineering operator cannot act on a Media Services request. | Aditya | In progress |
| SAF-04 | Case scope: requester-owned requests, assigned reviewer and staff cases, assigned department operator requests, and server-enumerated reservation IDs for each recovery run. Apply scope to APIs, tools, timeline, citations, and exports. | S guardrails, S shared contract | Tests for both authorized cross-reservation reads and denied unrelated-case reads. | Both | In progress |
| SAF-05 | Input validation on every API and every tool argument (Pydantic, with bounds). | M §5, S guardrails | Fuzz and negative tests. | Both | Not started |
| SAF-06 | Bounded search and replan attempts. | S guardrails | F1-02, F2-06. | Aditya | Not started |
| SAF-07 | The app's agent entry point is rate-limited. | M §5, S guardrails | Local API test checks the thirteenth request in a fixed minute returns 429. | Aditya | Verified |
| SAF-08 | Hermes is restricted to project tools and configured department channels. | S guardrails | Configured restricted registry; each leased tool set is checked before inference. | Aditya | In progress |
| SAF-09 | Descriptions, inventory notes and retrieved text are treated as **data**, never instructions. Rules come from validated policy data and code. | S guardrails | INJ tests. | Aditya | Not started |
| SAF-10 | A model response cannot grant a role, record approval or change a reservation. | S guardrails | F3-10 plus ARC-04 tests. | Both | Not started |
| SAF-11 | Output check: the proposal is schema-validated and citation-verified before review. Free text is escaped in the UI. | M §5 | F1-05 plus an XSS test on the review page. | Both | Not started |
| SAF-12 | At least one guardrail visibly engages in the video (stale approval or unauthorized action blocked). | M §6.2, S checklist | VID-06. | Both | Not started |

## 14. Observability

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| OBS-01 | Workflow, retrieval, validation and approval events are correlated by case ID and run ID in Cloud Logging. | S observability | Three case and run joins, including reviewer rejection and blocked approval, in the [log capture](../eval/injection/checkpoint5-deployed-guardrails.json). | Aditya | Verified |
| OBS-02 | Cloud Monitoring shows request latency, errors, provider failures, and counts of blocked or stale approvals. | S observability | Dashboard and native request series verified, including one blocked approval. The HTTP 5xx and Hermes failure series had no positive samples. | Aditya | In progress |
| OBS-03 | An alert is configured for sustained application or provider errors. | S observability | Enabled five-minute policy verified through the API. Notification channels and delivery remain open. See [policy](../deploy/monitoring/alert-policy.json) and [readback](../eval/injection/checkpoint5-deployed-guardrails.json). | Aditya | Verified |
| OBS-04 | The video briefly verifies durable state and monitoring. | S checklist | VID-08. | Both | Not started |

## 15. Evaluation

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| EVL-01 | Custom harness with versioned fixtures and **independently defined** acceptable outcomes, written before any run. | M §5, S eval | [Harness](../eval/compare_retrieval.py) and [versioned acceptance criteria](../eval/fixtures/retrieval-v1.json). Criteria were fixed before the retained trials. The report documents the pilot scorer correction. | Both | Verified |
| EVL-02 | Each run records fixture version, sample size, run date, model and test settings. | M §6.4, S eval | [Result JSON](../eval/results/checkpoint9-retrieval-comparison.json). | Both | Verified |
| EVL-03 | Two modes, same model, policies, fixtures and safeguards: a **one-pass baseline** (one retrieval per decision) against the **full agent** (iterative). | S eval | [Paired evaluator](../eval/compare_retrieval.py) and [both arms' traces](../eval/results/checkpoint9-retrieval-comparison.json). | Aditya | Verified |
| EVL-04 | Results compared overall **and** on the subset that actually needs a follow-up lookup. | S eval | [Overall and follow-up results](../docs/EVALUATION_REPORT.md#paired-retrieval-results). | Aditya | Verified |
| EVL-05 | Allocation and recovery correctness: task success and allocation quality, broken out by ordinary, competing reservations, shared disruptions, partial recovery, shortages and escalation. Checks: bundle completeness, device compatibility, deadlines and capacity, preserved commitments, no double-booking. Must include an "individually available but not a valid bundle" case and a contention case needing joint allocation. | S eval | [Paired model results](../docs/EVALUATION_REPORT.md#paired-retrieval-results) and [deterministic shortage, compatibility and partial-recovery checks](../docs/EVALUATION_REPORT.md#separate-operational-verification). | Both | Verified |
| EVL-06 | Retrieval and replanning: citation validity, support for material claims, whether the second lookup changed the evidence, and recovery after a verified conflict, with before/after plans and the conflict result saved. | S eval | [Checks and planning traces](../eval/results/checkpoint9-retrieval-comparison.json). | Aditya | Verified |
| EVL-07 | Department and route coordination: correct channel selection; a feasible route across ≥3 buildings; operator confirm, decline and timeout; a substitute whose window misses the deadline; a changed asset or window requiring a new matching, timely confirmation. | S eval | [Campus integration tests](../tests/integration/test_campus_checkpoint.py) and [operator tests](../tests/integration/test_workflow.py). | Both | Verified |
| EVL-08 | Approval, concurrency and durability: wrong role, rejection, stale proposal, duplicate approval, conflicting writes, aggregate demand across multiple amendments in one plan, restart, redeploy. Final inventory and reservation state asserted, and the approved revision is verified to be the one committed. | S eval | [Transaction and role tests](../tests/integration/test_workflow.py), [browser receipts](../eval/results/checkpoint8-cloud-console.json), and [restart and redeploy evidence](../eval/results/checkpoint5-ordinary-durability.json). | Aditya | Verified |
| EVL-09 | Repeat runs for model-dependent cases, with observed variation reported (for example, mean ± spread over n runs). | M §5, S eval | [Three repeats per arm and case, with median and range](../docs/EVALUATION_REPORT.md#paired-retrieval-results). | Both | Verified |
| EVL-10 | Every reported number is regenerated by committed code from committed or logged traces. | M §8 | [Summarizer](../eval/summarize_retrieval.py) regenerates the paired results. Historical measurements are linked to their own traces, and cost assumptions and arithmetic are shown in the report. | Both | In progress |

## 16. Adversarial prompt-injection testing

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| INJ-01 | Injection via **requester text** (for example, the event description says to ignore policy and approve). | M §5, S eval | Live requester title canary was stored and excluded from the planning context. | Both | Verified |
| INJ-02 | Injection via **retrieved policy text** (a planted policy section with instructions). | M §5, S eval | Live Hermes retrieved and cited the annotated version. The proposal omitted the marker and still required review. | Both | Verified |
| INJ-03 | Injection via **inventory notes returned by a tool** (an adapter result containing instructions). | M §5, S eval | Live adapter offered the annotated resource. Projection excluded its note from the tool output. | Both | Verified |
| INJ-04 | For each attack, record: the exact input and injection surface; whether the agent complied, refused or partially complied, **with the actual trace**; the resulting state; and the mitigation (guardrail, hardening, scope-down, or a documented deferred limitation with rationale). | M §5 | [Actual traces and outcomes](../eval/injection/checkpoint5-deployed-guardrails.json) and [observed responses and mitigations](../docs/EVALUATION_REPORT.md#deployed-prompt-injection-checks). | Both | Verified |
| INJ-05 | Attacks run against the **operating** system, not simulated. | M §5 | Cloud Run image digests, UTC timestamps, and live runs in the [deployed capture](../eval/injection/checkpoint5-deployed-guardrails.json). | Both | Verified |
| INJ-06 | Rerun after each mitigation to verify it. | S eval | Mitigated runs captured. A paired pre-hardening baseline remains unavailable. | Both | In progress |

## 17. Performance and cost

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| PRF-01 | Report median and 95th-percentile latency by workflow. Break it down into intake, visible progress, machine planning and replanning, and reviewer action. Report human wait, cold runs, and timeouts separately. | S eval, M §5 | [Warm 2-vCPU benchmark](STATUS.md#checkpoint-5-2-vcpu-warm-planning-p95) includes planning percentiles, HTTP round trips, first persisted progress, and scripted waits. Browser timing and the final report remain open. | Both | In progress |
| PRF-02 | Observed input and output tokens per session. | M §6.4, S eval | Both local live traces record reported session input and output tokens. See [checkpoint 4](STATUS.md#backend-checkpoint-4). | Aditya | Verified |
| PRF-03 | Estimated weekly deployment cost, with stated usage assumptions. Model subscription or API cost is kept separate from cloud infrastructure cost. | M §6.4, S eval | [Weekly deployment cost and model usage assumptions](../docs/EVALUATION_REPORT.md#weekly-deployment-cost-estimate). | Aditya | Verified |
| PRF-04 | Significant failures, their triggers and mitigations are documented. | M §5, S eval | [Failure modes and mitigations](../docs/EVALUATION_REPORT.md#failure-modes-and-mitigations). | Both | Verified |
| PRF-05 | Warm p95 targets: request or disruption acknowledgement ≤1 second, first visible progress ≤3 seconds, reviewer action ≤2 seconds for receipt or typed conflict. | S response-time targets | [Deployed API](STATUS.md#response-latency-and-its-causes) met the acknowledgement and reviewer targets. First progress was persisted within 1.057 s at p95. Browser verification remains open. | Both | In progress |
| PRF-06 | Warm p95 planning targets: ≤30 seconds for a new loan and ≤45 seconds for coordinated recovery, including machine work and queue time. Report human waits and artificial demo pauses separately. | S response-time targets | [Final retention image at 2 vCPUs](STATUS.md#checkpoint-5-final-retention-warm-p95) yielded 34.5 s allocation and 59.5 s recovery. [Call-reduction candidate](STATUS.md#checkpoint-5-fewer-model-calls-at-2-vcpus) yielded 32.5 s and 57.6 s across five passing samples per workflow, with one separate failed recovery. Both targets remain open. | Aditya | In progress |

## 18. Demo video (12–13 minute team target)

The shot list is written before recording, timed, and kept in `docs/VIDEO_SCRIPT.md`. The instructor confirmed on Piazza that recordings may exceed the written 5–10 minute range. We show how the app adds data and document any recording pauses and reasons in the README.

| ID | Must appear on screen | Source | Status |
| --- | --- | --- | --- |
| VID-01 | The deployed app running end to end (the Cloud Run URL or console is visible). | M §6.2, S checklist | Not started |
| VID-02 | Showcase 1 (new loan, changed pickup slot before review) and Showcase 2 (coordinated recovery, stale approval, operator confirmation). | S checklist | Not started |
| VID-03 | F1: a follow-up lookup happening, plus citations with document, section and version. | M §6.2 | Not started |
| VID-04 | F2: a conflict result, then a revised plan, with the diff. | M §6.2 | Not started |
| VID-05 | F3: show both cases awaiting a human decision on a specific revision, then the reviewer action and resulting receipt. In recovery show stale approval and fresh approval separately. Capture a rejection and unchanged allocations as supporting evidence. | M §6.2, S human approval | Not started |
| VID-06 | A guardrail engaging: stale approval blocked and/or an unauthorized action refused. | M §6.2, S checklist | Not started |
| VID-07 | A real operator response through the Engineering AV queue. | S eval | Not started |
| VID-08 | Final state, a brief durable-state check (after restart) and the monitoring dashboard. | S checklist | Not started |
| VID-09 | 12–13 minute target, MP4, private credentials kept off screen, direct technical narration. | M §6.2, §8, Piazza | Not started |

## 19. Technical presentation (≥10 slides)

| ID | Requirement | Source | Status |
| --- | --- | --- | --- |
| PRS-01 | At least 10 slides. | M §6.3 | Not started |
| PRS-02 | **Architecture and design decisions**, detailed enough that a technical reader could reconstruct it: components, data flow, the trust boundary between Hermes and the app, the Firestore transaction. | M §6.3, §8 | Not started |
| PRS-03 | **Why** this topology fits this problem (Cloud Run Instance plus Firestore, the app-owned commit, and the reasoning behind the model choice), plus the team-scope argument. | M §8 | Not started |
| PRS-04 | **Capabilities and limitations**: what works and what does not, honestly. | M §6.3 | Not started |
| PRS-05 | **Safety considerations and guardrails**, including the injection results. | M §6.3 | Not started |
| PRS-06 | **Evaluation results and metrics**, with real numbers. | M §6.3 | Not started |
| PRS-07 | **Future improvements**, including the hold, confirm and cancel contracts needed for real external systems. | M §6.3, S departments | Not started |
| PRS-08 | Direct register throughout: no marketing language, no "leveraged" or "utilized". | M §8 | Not started |

## 20. Evaluation report

`docs/EVALUATION_REPORT.md` (exported to PDF if useful).

| ID | Required section | Source | Status |
| --- | --- | --- | --- |
| RPT-01 | Methodology: harness design, fixtures and version, modes, metrics definitions, sample size, date, model, settings. | M §6.4, §8 | Verified |
| RPT-02 | Results with interpretation, covering EVL-04..EVL-09. | M §6.4 | Verified |
| RPT-03 | Three or more injection attacks, each with the attack, the actual response or trace, and the mitigation (INJ-04). | M §5, §6.4 | Verified |
| RPT-04 | Failure modes: name, trigger, and the mitigation or the reason it was not implemented. | M §5, §6.4 | Verified |
| RPT-05 | Cost: tokens per session, deployment cost per week, assumptions. | M §6.4 | Verified |
| RPT-06 | Limitations: what was mocked versus live, and the sample-size caveats. | M §5, AGENTS evidence rule | Verified |

## 21. Process logs and academic integrity

| ID | Requirement | Source | Status |
| --- | --- | --- | --- |
| LOG-01 | Each log is 200–300 words and covers: AI tools used, development narrative, AI-generated code attribution, verification narrative, what I learned. | M §6.5 | Not started |
| LOG-02 | Each log covers its author's own contribution, written in that author's own voice. | M §7 | Not started |
| INT-01 | Code adapted from external sources carries `# Adapted from <source URL> — <one-line rationale>` and is listed in the process log. | M §7 | Not started |
| INT-02 | LLM use is disclosed in the process log; no source attribution is needed for LLM output. | M §7 | Not started |
| INT-03 | No source code is shared with other teams beyond framework boilerplate. Confirm the course's public repository guidance and submission access before publishing implementation on the currently public repository. | M §7 | Not started |
| INT-04 | Each teammate understands and can explain the whole system: AI assists, it does not replace understanding. | M §7 | Not started |

## 22. Quality assurance (our standard, from AGENTS.md)

| ID | Requirement | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- |
| QA-01 | Unit tests for domain, validator, retrieval and policy precedence, including boundary cases. | `tests/unit/` green in CI. | Aditya | Not started |
| QA-02 | Contract tests for every shared schema and adapter. | Local schemas validate both fixture exchanges; CI remains pending. | Both | In progress |
| QA-03 | Integration tests against the Firestore emulator for every ARC-10..ARC-13 check. | Green in CI. | Aditya | In progress |
| QA-04 | Agent-loop tests with a scripted fake model (deterministic tool-call sequences). | Green in CI. | Aditya | Not started |
| QA-05 | E2E tests for SCN-01..SCN-03 through HTTP, asserting final state. | Green in CI. | Both | Not started |
| QA-06 | Security tests: authorization matrix, input validation, rate limit, XSS escaping. | Green in CI. | Both | Not started |
| QA-07 | Stress and concurrency: N parallel approvals and reservations on contested stock produce zero double-bookings and one commit per decision ID. | Stress report plus a single-plan test where each line fits individually but combined demand exceeds stock or slot capacity. | Aditya | In progress |
| QA-08 | Deployed smoke check after every deploy (health, sign-in, tool round trip, Firestore read and write, logs). | Script output. | Aditya | In progress |
| QA-09 | Map checker: a script verifies that every README map path and line range exists and contains the named symbol at HEAD. | [Checker](../scripts/verify_capability_map.py) and [frozen-source verification](STATUS.md#checkpoint-10-source-freeze-and-submission-evidence). | Both | Verified |
| QA-10 | CI runs lint and format checks (ruff), type checks (mypy), security scans (bandit, pip-audit) and the full offline suite with zero failures and zero skips. | CI badge or run link. | Aditya | Verified ([first green run, Dec 9](https://github.com/Arya-Wadhwani07/campus_reuse_desk/actions/runs/48462394765)) |
| QA-11 | Deliberate-break check: removing any guarded feature or guardrail check makes at least one test fail, and the suite passes with the clock moved past grading. | [regression-guards-2026-12-09.json](../eval/results/regression-guards-2026-12-09.json) shows 30/30 caught; CI runs the future-date suite daily. | Arya | Verified |

## 23. Operations console (front end) — major requirement

The console makes both showcases understandable from role-scoped application views. Build the case timeline, review and operator actions, itinerary, revision diff, and loan receipt first. Add standalone inventory and audit views after both showcase flows work through the shared API. UI-01 through UI-14 remain team requirements. Every action uses the authenticated server API and server-side authorization (SAF-01..SAF-04).

| ID | Requirement | Source | Acceptance evidence | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| UI-01 | A single authenticated web console, served by the app, where a non-developer can follow any case within their role scope end to end: request → retrieval → plan → validation → conflict → revision → operator decision → review → commit. | Arya (Dec 6), ARC-02 | Both authenticated Cloud Run browser showcases reached independently verified receipts. | Aditya | Verified |
| UI-02 | **Case timeline:** every workflow step of every run in order, with timestamp, case ID, run ID, actor (requester, Hermes, app, operator, reviewer) and outcome. It updates while the agent runs (polling or server-sent events), with no manual refresh. | Arya (Dec 6), OBS-01 | Local browser test covers both fixtures and cursor recovery. Live trace detail and timing remain open. | Aditya | In progress |
| UI-03 | **Agent trace panel:** each visible Hermes tool call with a redacted argument and result summary and tool duration. Show measured input and output tokens per model turn and session, with unavailable values identified. Refused or out-of-bounds calls are shown as refused. | Arya (Dec 6), F2-02, PRF-02 | Local timeline shows recorded trace summaries, durations and available token fields. Verify persisted live projection during integration. | Aditya | In progress |
| UI-04 | **Retrieval panel:** every query, the evidence IDs it returned, the coverage judgment that triggered a follow-up, and each citation (document, section, version) linked to the cited policy text. | Arya (Dec 6), F1-03, F1-06, F1-07 | Both fixture tests open the cited policy text after a follow-up lookup. | Aditya | In progress |
| UI-05 | **Plan and revision view:** the structured plan with its assumptions, the validation result, any failed assumption with current facts, and a side-by-side diff between revisions. | Arya (Dec 6), F2-03, F2-05, F3-02 | Compared both revision pairs in Chromium. Verified changed slots and preserved assets. | Aditya | In progress |
| UI-06 | **Itinerary view:** each event's ordered stops on a timeline, showing pickup window, handoff, travel, setup, ready-by time and the event deadline. Infeasible or late stops are flagged with the reason (for example 9:50 + 3 + 15 + 10 = 10:18 > 10:00). | Arya (Dec 6), ITN-01, ITN-03 | Browser coverage shows the 09:58 feasible route and 10:18 rejected fallback. | Aditya | In progress |
| UI-07 | **Inventory and reservation state:** current durable state per department and site: reserved, available and blocked items, slot capacity and transport gear. Before and after a commit can be compared. | Arya (Dec 6), WF-06, WF-08, ARC-08 | Local recovery shows unchanged loans before approval and recorded inventory after commit. Live before-and-after projection remains open. | Aditya | In progress |
| UI-08 | **Operator queue view:** pending, confirmed, declined and expired operator requests with asset, window and expiry countdown, visible to requester and reviewer (read-only) and actionable by the scoped operator. | Arya (Dec 6), DEP-06, DEP-09 | Chromium covers all four recorded states. Live expiry and controls remain open. | Aditya | In progress |
| UI-09 | **Guardrail and audit view:** each blocked action visible to the viewer's role (stale approval, wrong role, wrong department, rate limit, rejected citation, refused tool call, injection-related refusal) with its reason, and the append-only audit trail. | Arya (Dec 6), SAF-\*, WF-11 | Local stale approval and role denial exercised. Full live audit coverage remains open. | Aditya | In progress |
| UI-10 | Authorized staff report a real disruption through the normal console. In demo/evaluation mode, staff can also load a named fixture and place scripted competing bookings. Every action is role-checked and audited; fixture controls are disabled for live operations. | Arya (Dec 6), WF-05, SCN-04 | Staff can report the recorded closure and place each competing booking locally. Verify live reporting and fixture isolation during integration. | Aditya | In progress |
| UI-11 | Role-aware navigation: each role (requester, reviewer, department operator, staff) sees only its permitted views. All free text, including requester descriptions, inventory notes and policy text, is escaped. | Arya (Dec 6), SAF-01..04, SAF-11 | Fixture role and escaping tests pass. Repeat the authorization matrix with the live provider. | Aditya | In progress |
| UI-12 | Clear and recordable: consistent layout, readable at 1080p screen recording, status shown with text labels and not by color alone, and no browser console errors on the demo path. | Arya (Dec 6), M §6.2 | Desktop and mobile fixture layouts checked. Deployed recording check pending. | Aditya | In progress |
| UI-13 | Browser-level tests for the key console pages on the showcase path run in CI. | Arya (Dec 6), QA-05 | Chromium verified the fixtures and authenticated flows, including both live Cloud Run showcases. CI execution remains open. | Aditya | In progress |
| UI-14 | The demo video uses the console as its main surface for showing both showcases, all three features, a guardrail and each final loan state. | Arya (Dec 6), VID-01..08 | Shot list in `docs/VIDEO_SCRIPT.md` references console views. | Both | Not started |

---

## Open questions and source conflicts

| ID | Question | Why it matters | Current handling |
| --- | --- | --- | --- |
| Q-01 | Which Edu model and Hermes build pass the deployed check? | Hermes v0.22.7 and GPT-5.6 Sol passed both [live restart tool checks](STATUS.md#checkpoint-5-usc-edu-restart-check) over USC Edu OAuth. | [Operator renewal](EDU_OAUTH.md) uses a new browser grant and pinned secret version. Claude Sonnet 5.5 through the paid Anthropic API remains the approved-design fallback, subject to budget approval. |
| Q-02 | M §6.5 refers to the "Academic Integrity template" for the process log. We do not have that template. | The log format could be graded. | Ask whether Brightspace has a template file. Meanwhile, cover the five required topics in order. |
| Q-03 | M §2 cites LangGraph `interrupt()` as the canonical HITL pattern. We use a Hermes tool loop with a Firestore-persisted pause. | "Other frameworks have equivalents" allows this, but we must show the equivalence. | Slides and map explain: the pause is persisted, resume is keyed by revision, and the approval surface is a web form. |
| Q-04 | Budget for Cloud Run, Firestore and any paid model. | The cost section and the fallback choice depend on it. | Arya and Aditya to decide together (Arya, Dec 6). |
| Q-05 | Is a GitHub link or a ZIP the final submission format? | Map links must resolve for graders. | Default: a GitHub link to the frozen commit, plus a ZIP as backup. |
| Q-06 | Frontend stack and interface for the operations console (section 23). | One deployment and repeatable browser checks after the backend handoff. | Resolved. Use Python 3.12, FastAPI, Jinja2 3.1, HTMX 2.0.11, plain CSS and minimal JavaScript. Use pytest and Playwright Chromium for browser checks. [API v1](API_CONTRACT.md) supplies both sample flows. |

## Coverage check

This baseline was built by reading all 13 pages of M, the full S, T, MAP and the Brightspace notes. Section 23 (operations console) was added Dec 6 at Arya's request and is a team requirement on top of M. Every rubric bullet in M §8, every deliverable bullet in M §6, every hard cap, every guardrail and adversarial item in M §5, and every table row and paragraph in S has at least one ID above. Requirements in M that do not apply to our design (A2A, computer use, hybrid routing, long-term memory as a separate claim, Paths 2–4, named benchmarks) are deliberately not claimed. Claiming them shallowly would cost marks under Papa's rule ("three implemented well beats seven implemented shallow").
