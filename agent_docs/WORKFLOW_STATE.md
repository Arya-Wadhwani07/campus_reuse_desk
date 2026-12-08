# Firestore workflow state

The application owns booking changes. An authenticated route will pass a server-derived `Actor` and case assignment to `Workflow`. The planning worker receives a case-bound, expiring `PlanningRun` after it claims queued work. The tools receive this context from the worker. Proposal bodies supply selections and citations, and the application derives authoritative versions and validates eligibility.

| Firestore path | Contents |
| --- | --- |
| `cases/{case_id}` | Request owner, assigned reviewer and staff, exact target events and affected reservation IDs, current revision ID, active run lease, search count and exact retrieved citations for the planning decision, and queue or review state. |
| `cases/{case_id}/revisions/{revision_id}` | Immutable proposal, previous revision ID, exact cited policy sections, structured policy and resource and reservation versions, computed itinerary, permitted shortfalls, and any affected event left for escalation. |
| `cases/{case_id}/events/{seq}` | Append-only timeline records ordered by sequence. Updates to state and their corresponding events share a transaction. |
| `policies/active` and `blocks/{target}` | Versioned structured policy rules and effective staff-reported site or asset disruptions. |
| `resources/{resource_id}` | Equipment, transport, and pickup-slot capacity, available windows, stock and route constraints, operator assignment, resource version, and an incrementing booking epoch. |
| `resources/{resource_id}/holds/{reservation_id}` | Occupancy from an approved booking. Booking updates write the affected resource documents as a shared concurrency boundary. |
| `reservations/{reservation_id}` | Approved version, event and exact resource/time claims. An affected pickup remains recorded as blocked until an approved amendment replaces it. |
| `operator_requests/{request_id}` and `confirmations/{confirmation_id}` | Assigned department operator response and an expiring confirmation bound to a case, event, asset, site, and window. |
| `review_decisions/{decision_id}` | Reviewer, case, immutable revision, decision and recorded result or conflict. A matching replay returns the original result. |

Submitting a valid proposal moves the case to `awaiting_review` and releases the agent run. The assigned reviewer may reject the saved revision or approve it. The approval transaction checks live policy, resource and reservation versions, equipment requirements, route timing, operator confirmations, and aggregate equipment, transport and pickup capacity. Capacities use half-open intervals. Booking updates, capacity changes, the receipt, and audit events commit together. A stale approval records a typed conflict and requests replanning. A previously approved revision or a replay cannot create another booking.

The service's internal `blocked` review result includes the saved conflict. The HTTP adapter maps it to the contract's `409` error and publishes only the versioned role-safe projection. The policy loader and four department adapters supply current facts for preview, proposal submission, and approval. An approved recovery can commit the feasible events while explicitly preserving an escalated event's prior bookings and pickup blocks. Authentication and HTTP transport and the Hermes tool bindings follow in the backend workflow. Resource and policy writers must increment their configuration versions on edits. The booking epoch tracks contention independently of configuration versions.

The v1 API reads this service through expiring application grants. The queue reads both planning states in one indexed query and prioritizes replans, then earlier intake within each state. A time-limited lease prevents two workers from planning the same case. Review, operator responses, and contention release the applicable case back to the queue. A worker records the reason when it reaches its attempt limit. Candidate drafts are stored under `cases/{case_id}/drafts/{revision_id}`; the reviewed proposals remain in `revisions`. Each event has a monotonic case cursor and a run identifier when available. The timeline separates queue time, redacted tool duration, per-turn usage, and session usage.

A case stores the exact document, section, and version returned by retrieval. If the active publication changes, a reused evidence ID requires retrieval of the new version. Older cases that stored IDs alone can establish an exact record through a fresh search. Existing review revisions retain their original citations and version pins.

The emulator acceptance suite exercises this service with trusted test identities and synthetic versioned records. The direct workflow tests stay on a named loopback database with anonymous credentials. [Verification results](STATUS.md#backend-checkpoint-2)
