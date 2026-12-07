# Arya’s frontend workflow

**Working branch:** `arya` after the shared planning update is available. Own the interactive operations console, requester and reviewer pages, department operator queue, staff demo controls, and browser verification. Aditya owns the API, authentication and authorization, workflows, and durable state. Both teammates agree on the contracts and integrate after independently verifying their parts. Use the [project specification](CAPSTONE_PROJECT_SPEC.md), [requirements UI-01 to UI-14](REQUIREMENTS.md#23-operations-console-front-end--major-requirement), and [Assignment 4 master](reference_docs/Assignment_4_Description.pdf).

Build one live case workspace first. The viewer should be able to follow the request, evidence, plan, conflict, revision, decision, and resulting loan from the same screen. Use the API as the source of statuses, permissions, timing, and outcomes.

## 1. Agree on the contract and prepare independent development

Review the API and sample JSON with Aditya before the two tracks diverge. Confirm the proposed server-rendered approach with the team. Translate access roles, case states, revision IDs, cursor or case version, action payloads, and typed outcomes into a screen and interaction list.

- Build against the agreed sample payloads using a clearly labeled development fixture adapter. Include success, pending operator, changed revision, rejected, stale, escalated, expired, unauthorized, empty, and unavailable cases.
- Decide which fields each role sees. Staff and reviewers see only cases permitted by the server. An Engineering operator acts on assigned department requests. A requester sees their own request, relevant updates, and final loan.

**Check:** Both teammates can point each action to an agreed request and response example. Fixtures validate against the contracts. The console can render a complete allocation and recovery case while the live API is still being built.

## 2. Build the case workspace and requester flow

Give the requester a form for event date and deadline, venue, loan period, equipment and quantities, device or compatibility constraints, pickup preferences, and allowed substitutions or partial fulfillment. Use inline errors and preserve input on a validation failure. After submission, show the case ID and move into the live case workspace.

- At the top of the workspace show case type, current status, event deadline, and the next pending action. Clearly distinguish a draft, a proposal awaiting review, an accepted review, and a committed loan. Show simultaneous events separately in a recovery case.
- Show a chronological timeline with time, actor, status, and explanation. Update it from server events or cursor-based polling. Keep the current view stable when updates arrive, show a reconnect state if polling fails, and deduplicate entries by event ID.
- Keep the final loan or escalated items visible next to the plan. A confirmed loan shows the reservation ID, committed revision, equipment, pickups, and affected event.

**Check:** In fixture mode, submit a request, fix a missing field, watch progress update without refreshing, and reach a confirmed loan. Verify the timeline interleaves agent, app, operator, and reviewer events in order. Simulate a reconnect and verify events appear once.

## 3. Make retrieval, planning, conflicts, and changes inspectable

Use case panels that remain readable at 1080p. Give the viewer distinct sections for policy evidence, the plan, and the itinerary.

| Panel | Required interaction and evidence |
|---|---|
| Policy evidence | Open each query and its returned evidence IDs. Show the missing rule that prompted the next query and the new result. Link each citation to its department policy, section, and version. |
| Agent steps | Show useful, redacted tool input and result summaries, timestamps, duration, and refused calls where authorized. Display measured model-turn and session tokens separately. Show unavailable measurements explicitly. |
| Plan and revision | Select either revision, compare changed equipment or stops side by side, and show why old assumptions failed. Preserve prior versions and surface unresolved lines. |
| Itinerary | List ordered stops for each event with site, resources, appointment window, cart dependency, handoff, travel, setup, and deadline. Show a late stop in text and calculate no independent approval status in the browser. |
| Inventory and audit | Show visible slot capacity, available and blocked stock, reserved items, and before/after effects. Keep the state changes and guardrail outcome discoverable without reading raw logs. |

**Check:** Replay both fixture timelines. A viewer can identify the second lookup, the conflict, the changed slot or route, and the source evidence without leaving the case workspace. Verify the console renders 10:40 a.m. readiness for allocation, and 9:58 a.m. versus 10:18 a.m. for the recovery alternatives.

## 4. Build reviewer, operator, and staff interactions

- **Reviewer:** Show the exact proposal revision, citations, unresolved items, and changes against the prior revision beside Approve and Reject. Send the revision ID with the action. Disable repeat clicks while a request is pending. If the server returns stale, show the conflict and keep the prior approval attempt in the timeline. The next valid revision gets a fresh decision. Show a confirmed loan only after the commit result arrives.
- **Operator:** List assigned requests with department, asset, site, proposed handoff, status, and expiry. Confirm or decline the exact request and window. Show expired and replaced requests as read-only, and update the requester and reviewer views when the operator decision arrives. A confirmation reserves no equipment by itself.
- **Staff:** Add authorized controls to load a named demo fixture, record the closure, and request a competing booking at the documented checkpoint. Show the resulting event and state change. Render these controls only when the server exposes them for the current role and environment. Protect and audit the underlying actions on the server.
- **Accessibility and errors:** Label state with text as well as color. Ensure keyboard access, visible focus, clear loading and empty states, safe rendering of free text, and actionable messaging on stale data, failures, expired sessions, or denied actions.

**Check:** Exercise the fixture matrix with requester, reviewer, operator, and staff roles. Confirm that a rejection, expired confirmation, and stale approval can each be understood from the case screen. A repeated commit response displays one receipt. Test accidental duplicate clicks, missing permissions, and escaped text in the browser.

## 5. Walk each showcase before integration

1. **New equipment loan:** Submit a loan request and follow the two retrievals. Use the staff checkpoint to fill the 9:15 a.m. slot. Show the conflict and the change to 9:40 a.m. Review and approve the new proposal. Open the resulting confirmed loan and show the revised slot and readiness time.
2. **Coordinated recovery:** Show the affected reservations after North Hall closes. Open the recovery proposal, place the competing adapter booking, and attempt approval. Show the stale outcome and preserved state. Respond as the Engineering operator, return to the revised route with its new citation, approve the exact revision, and show both updated reservations and the one commit receipt.

Once both paths are usable, finish the deeper inventory, audit, and browser test coverage listed in UI-01 to UI-14. Include an operator decline or late-window case, a role denial, and a reconnect in verification.

**Check:** The other teammate can follow both paths from the browser without raw logs. Record browser test results and a dry-run timing. No browser errors appear on the showcase path. The fixture mode is clearly labeled in any screenshots used during development.

## 6. Integrate and record the real workflows

Swap the frontend fixture source for Aditya’s live API. Check each action and timeline update against real endpoint responses and persisted state. Reconcile contract changes with Aditya. Run both cases on the deployed Cloud Run Instance and capture the evidence needed for the video and report.

**Check:** Both deployed showcases show the intended follow-up retrieval, plan change, and human decision. The recovery flow confirms the operator through the real app queue. The console shows the loan only after the real Firestore commit and shows the same case after restart. Aim for roughly three minutes on allocation, four on recovery, and the remaining time on architecture, monitoring, and verified results. Keep the final MP4 within 5–10 minutes.
