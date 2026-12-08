# Campus Reuse Desk API contract v1

Aditya implements and verifies this interface through the complete Hermes backend before handing it to Arya. A **request payload** is the JSON the app receives for an action. A **response** is the JSON it returns. For example, approval sends the exact revision and a decision ID. The response tells the console whether the loan was committed or the proposal had gone stale.

The two sample exchanges are executable design examples for the frontend fixture adapter. They describe expected behavior and contain synthetic data.

- [Showcase 1 · New loan](../fixtures/contracts/v1/new_loan.json)
- [Showcase 2 · Coordinated recovery](../fixtures/contracts/v1/coordinated_recovery.json)

## Implementation boundary

Use Python 3.12, FastAPI, and Pydantic 2 for versioned JSON under `/api/v1`. Aditya owns the schemas in `src/campus_reuse_desk/contracts/`, the JSON routes in `web/api/`, authentication, and the service that reads or changes durable state. Arya owns `src/campus_reuse_desk/console/`, including its HTML routes, templates, and static assets. Both tracks use the versioned response shapes below.

The production FastAPI process serves both surfaces on the same origin. JSON routes and HTML routes call the same authenticated application service using the current request's actor and scope. Jinja renders the service response and HTMX requests HTML fragments. Arya's standalone development app injects a fixture provider behind that same interface. Switching to production changes the provider wiring and preserves the templates. The production entry point uses the live provider and cannot select the fixture provider by a browser parameter.

The browser exchanges an assigned application bearer grant at `POST /api/v1/session`. The server returns the session as a Secure, HttpOnly, SameSite=Strict cookie and a CSRF value in the JSON body. Cookie-authenticated writes require `X-CSRF-Token`, and `DELETE /api/v1/session` clears the cookie. Direct API clients use an application bearer grant. The Hermes USC Edu login is separate. Live form actions enforce role, case scope, and CSRF checks on the server. Case actions are hints for what to render. Aditya rechecks the authorization and state on every write. Requesters never receive other organizations' records, operators see only assigned requests, and a Hermes disruption run gets only the affected reservations enumerated by the server.

## Routes

All paths in the table are relative to `/api/v1`. A role in the table still requires its case or department scope. Reads use GET and errors use the envelope defined below.

| Method and path | Input | Success response | Who uses it |
|---|---|---|---|
| GET `/session` | Authenticated session | `200` with `actor_id`, `display_name`, `roles[]`, `allowed_demo_actions[]`, and `csrf_token` | Any signed-in console user |
| POST `/session` | Authorized application bearer grant | `200` with the session view and a session cookie | Application grant holder |
| DELETE `/session` | Active session | `204` and the session cookie cleared | Any signed-in console user |
| POST `/loan-requests` | `LoanRequest` | `202` with durable `case_id` and `state: planning` | Requester |
| POST `/disruptions` | `DisruptionRequest` | `202` with durable `case_id` and `state`. The app escalates if there are no affected loans or the scope exceeds the planning limit. | Authorized staff |
| GET `/cases` | Optional `state` filter | `200` with scoped `cases[]` of `CaseView` | Requester, reviewer, or staff |
| GET `/cases/{case_id}` | Case ID | `200` with `CaseView` | Authorized requester, reviewer, or staff |
| GET `/cases/{case_id}/events?after=0` | Last cursor. Start at 0. | `200` with `case_id`, `events[]`, and `next_after` | Authorized requester, reviewer, or staff |
| GET `/cases/{case_id}/revisions/{revision_id}` | Exact revision ID | `200` with `RevisionView` | Authorized requester, reviewer, or staff |
| GET `/cases/{case_id}/evidence/{evidence_id}` | Exact evidence ID | `200` with `Evidence` | Authorized requester, reviewer, or staff |
| GET `/cases/{case_id}/loans` | Case ID | `200` with `case_id` and `loans[]` | Authorized requester, reviewer, or staff |
| GET `/cases/{case_id}/inventory` | Case ID | `200` with `case_id` and scoped `items[]` | Reviewer or staff |
| POST `/cases/{case_id}/review-decisions` | `revision_id`, `decision_id`, `decision` of `approve` or `reject`, optional `reason` | `200` with `ReviewResult`. Stale approval returns `409`. | Assigned reviewer |
| GET `/operator-requests` | Current actor's department and assignment, checked on server | `200` with scoped `requests[]` | Department operator |
| POST `/operator-requests/{request_id}/decision` | `decision` of `confirm` or `decline`, exact `asset_id` and `window_start`, optional `reason` | `200` with updated `OperatorRequest`. Expired or changed requests return `409`. | Assigned operator |
| POST `/demo/actions` | `action`, `fixture_version`, `case_id` for a competing booking | `200` with `action`, `fixture_version`, and affected `case_id` and `booking_id` where applicable | Staff in demo/evaluation mode |

Both intake routes persist the case and queue work before returning. The UI opens the case immediately and polls for progress while Hermes works asynchronously. Use the normal disruption route to report a closure in both operational and showcase runs.

Demo actions are `reset_fixture`, `take_loading_slot`, and `take_usb_c_adapter`. An explicitly configured scenario clock enables those actions for assigned staff in a named loopback emulator database or a named Cloud Firestore evaluation database. The ordinary deployment returns `404` for this route. Use a fresh evaluation database for each `reset_fixture` call. An existing dataset returns `409`. A competing booking updates that environment's reservation ledger through the same service. The new-loan showcase pauses after its first draft so staff can claim the slot before validation. A successful competing booking resumes that check. Ordinary requests continue directly to validation. [Backend handoff](BACKEND_HANDOFF.md#replay-both-showcases)

## Data shapes

Use snake_case JSON keys, opaque string IDs, ISO 8601 date-times with an offset, and whole minutes for itinerary durations. Return empty lists as `[]`. Use `null` for absent revisions, receipts, optional timestamps, and unreported measurements. The console shows timestamps in campus time (`America/Los_Angeles`). Fixture dates are illustrative. The demo reset uses a coherent fixture clock for planning and expirations.

| Shape | Required fields |
|---|---|
| `LoanRequest` | `title`, `venue_id`, `setup_deadline`, `loan_start`, `loan_end`, `items[]` with `category`, `quantity`, `requirements[]`, `allow_substitutions`, `allow_partial`, and `pickup_preferences[]`. Optional `pickup_not_before` is the earliest allowed collection time. Use null when pickup can begin earlier. Backend validates times, quantities, and supported values. |
| `DisruptionRequest` | `kind` of `site_closure` or `asset_unavailable`, `effective_at`, and `reason`. For a site closure include `site_id`; for unavailable equipment include `asset_id`. The service determines the affected reservations from current state. |
| `CaseView` | `case_id`, `kind` (`allocation` or `recovery`), `title`, `state`, `current_revision_id`, `previous_revision_id`, `affected_reservation_ids[]`, `next_action` (short text or null), and `allowed_actions[]`. Supported actions are `approve`, `reject`, and the returned demo-action names. |
| `TimelineEvent` | `event_id`, `seq`, `occurred_at`, `run_id`, `actor`, `kind`, `summary`, and `data`. Actors are `requester`, `hermes`, `app`, `operator`, `reviewer`, or `staff`. Sort by `seq` and resume from `next_after`. A filtered result can have numeric gaps. |
| `RevisionView` | `case_id`, `revision_id`, `previous_revision_id`, `state`, `assumptions[]`, `plans[]`, `citations[]`, and `unresolved[]`. Each plan has `event_id`, nullable `reservation_id`, `venue_id`, `loan_start`, `loan_end`, `setup_deadline`, `ready_at`, `travel_to_venue_minutes`, `setup_minutes`, `stops[]`, and `allocations[]`. Allocation entries give `resource_id`, `label`, `quantity`, and a `disposition` of `reserve` or `retain`. A revision's proposed equipment, route, and cited evidence remain immutable after creation. |
| Itinerary stop | `stop_id`, `site`, `resource_ids[]`, nullable `slot_id`, `window_start`, `window_end`, `handoff_minutes`, `travel_from_previous_minutes`, and `depends_on[]` containing preceding stop IDs. The server computes feasibility. |
| Citation and `Evidence` | A citation has `evidence_id`, `document_id`, `section`, and `version`. Evidence includes those fields plus `title` and role-filtered plain `text`. |
| `OperatorRequest` | `request_id`, `case_id`, `department`, `asset_id`, `site`, `window_start`, `window_end`, `expires_at`, `state`, and nullable `confirmation_id`. A managed window may also return `slot_id`. States are `pending`, `confirmed`, `declined`, and `expired`. Confirmation reserves no equipment by itself. |
| `ReviewResult` | `case_id`, `revision_id`, `decision_id`, `outcome` of `committed` or `rejected`, and nullable `receipt`. A receipt has `commit_id`, `committed_at`, and `loan_ids[]`. Repeating the same successful decision returns the same receipt. Reusing its ID for a different revision or action returns `409`. |
| Loan | `loan_id`, `event_id`, `status` of `confirmed`, `committed_revision_id`, `items[]` with `resource_id`, `label`, and `quantity`, plus `pickup_slot_ids[]`. The loans endpoint shows durable confirmed results. |
| Inventory row | `resource_id`, `label`, `department`, `site`, `status` of `available`, `reserved`, or `blocked`, and `available_quantity`. Pickup capacity can use the same row shape with a slot ID as the resource ID. |

Case states are `planning`, `replanning`, `awaiting_operator`, `awaiting_review`, `committed`, `rejected`, and `escalated`. Revision states are `draft`, `needs_operator`, `ready_for_review`, `stale`, `committed`, and `rejected`. Persist the validated revision at `awaiting_review` and release the agent run while waiting. Only an assigned human reviewer can approve or reject it. An operator confirmation supplies availability and cannot authorize a commit. The UI displays a confirmed new loan or amendment only after the approved revision's commit receipt or durable loan read.

### Timeline event details

Use the following `kind` values and relevant fields in `data`. Render unknown event kinds using the server's safe summary. Keep tool duration separate from model tokens.

| Event kind | Fields used by the console |
|---|---|
| `request_submitted`, `disruption_recorded` | `case_id`; disruption adds `affected_reservation_ids[]`. |
| `retrieval_completed` | `query`, `evidence_ids[]`, `missing_rule` (null when covered). |
| `tool_completed` | `tool`, `outcome` of `completed` or `refused`, `result`, `duration_ms`; safe summaries of inputs and results where authorized. |
| `model_turn_completed` | `scope` of `model_turn` or `session`, `input_tokens`, `output_tokens`, `session_input_tokens`, `session_output_tokens`, and `duration_ms`. Unreported values are null. |
| `plan_drafted`, `proposal_ready` | `revision_id`, with `previous_revision_id` where one exists. |
| `validation_conflict`, `approval_blocked` | `revision_id`, `code`, `resource_ids[]`, and a short description of the currently observed conflict. |
| `operator_requested`, `operator_decided` | `request_id`, `state`, nullable `confirmation_id`. |
| `review_recorded` | `revision_id`, `decision_id`, `decision`. |
| `loan_committed` | `revision_id`, `commit_id`, `loan_ids[]`. |
| `escalated` | `revision_id` or null, and `reason`. |

### Errors and replay

Use `{"error":{"code":"STALE_REVISION","message":"This proposal changed before approval.","details":{...}}}`. Details are scoped and can include a prior revision ID, safe conflict facts, or form-field errors. Return `401` for an expired or missing session, `403` for a forbidden role action, `404` for an unavailable case or revision within the actor's view, `409` for stale revisions, expired operator requests, and conflicting decision IDs, `422` for invalid payloads, `429` for rate limits, and `503` for temporary dependency failures. A stale review response creates no booking and causes a new plan or escalation through the application.

The console route generates a UUID for each rendered reviewer action and includes it as a hidden `decision_id` field. Preserve that value when retrying the same submission. The application checks actor, case, revision, and decision before honoring a replay.

## Read the fixtures as terminal-to-console examples

Each JSON file has a version, a scenario name, and chronological `exchanges[]`. Every item supplies a label, a test role, the method, path and optional JSON request body, and the expected HTTP status and body. A repeated GET may have a different response as the case advances. Advance the fixture's state using the listed actions and events. The `alternatives[]` array contains separately selectable response examples, so tests can exercise failures independently of the successful sequence.

In fixture mode render the expected states from these files and label the run as a development fixture. Advance to the next response state after the relevant action or scripted agent step. Repeat reads for that state should return the same snapshot. A timeline read returns events after the requested cursor. In the live app, consume actual service responses. For integration, replay both showcases against the API and assert matching status codes, required fields, transitions, revision IDs, and receipt behavior. Allow live IDs, timestamps, token counts, and measured latency to differ from the examples.
