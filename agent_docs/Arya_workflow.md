# Arya’s frontend workflow

**Working branch:** `arya`. Start console implementation after Aditya completes and tests the full backend, including Hermes, and gives you the verified commit, startup instructions, API access, and both walkthroughs. Own the interactive operations console, requester and reviewer pages, department operator queue, staff demo controls, and browser verification. Use the [API contract](API_CONTRACT.md), [project specification](CAPSTONE_PROJECT_SPEC.md), [requirements UI-01 to UI-14](REQUIREMENTS.md#23-operations-console-front-end--major-requirement), and [Assignment 4 master](reference_docs/Assignment_4_Description.pdf).

Build one live case workspace first. The viewer should be able to follow the request, evidence, plan, conflict, revision, decision, and resulting loan from the same screen. Use the API as the source of statuses, permissions, timing, and outcomes.

## 1. Verify the backend handoff and set up the console

Use the [Checkpoint 5 backend handoff](BACKEND_HANDOFF.md) to import the tested backend and open the contract fixtures. Review the two recorded live walkthroughs, then start the fixture app below for repeatable browser checks. Coordinate a live replay with Aditya when the Cloud Run access and fresh role grants are ready. Check the returned revision IDs and receipts against the contract behavior.

Use **Python 3.12, a FastAPI router, Jinja2 3.1 templates, HTMX 2.0.11, plain CSS, and a small amount of vanilla JavaScript**. Use **pytest and Playwright for Python with Chromium** for browser checks. This lets us deploy HTML, static assets, and JSON routes in one FastAPI application on the Cloud Run Instance. HTMX can refresh a case timeline or submit a review without reloading the whole page. [FastAPI templates](https://fastapi.tiangolo.com/advanced/templates/) · [HTMX polling](https://htmx.org/docs/#polling) · [Playwright Python tests](https://playwright.dev/python/docs/test-runners)

- Work in `src/campus_reuse_desk/console/`. Put HTML routes in `routes.py`, the console provider interface in `gateway.py`, pages and partials in `templates/`, CSS and the small script in `static/`, and the standalone fixture app in `dev_app.py`. The provider follows the route and data shapes in the contract. Serve the pinned HTMX release locally under `static/vendor/` with its license. Keep browser tests under `tests/e2e/console/`.
- Implement the fixture provider first. Use [new-loan samples](../fixtures/contracts/v1/new_loan.json) and [recovery samples](../fixtures/contracts/v1/coordinated_recovery.json). Use `exchanges` to drive each walkthrough and `alternatives` for error and alternate states. Show a visible **Development fixture** label. The fixture app uses fake identities locally. The live app supplies the role-scoped service provider to the same HTML routes.
- Provide pages at `/console/cases`, `/console/cases/new`, `/console/cases/{case_id}`, `/console/disruptions/new`, and `/console/operator`. Serve the timeline as an HTML partial at `/console/cases/{case_id}/timeline`. Forms post to the HTML routes, which call the same application service behind the JSON endpoints. The browser renders the server's allowed actions and outcomes.
- Use a two-second HTMX poll while a case is active. Update the timeline partial by cursor, preserve focus and open panels, and keep review forms stable while the user is interacting. Stop polling when the case reaches a terminal state. Refresh visible case state after an action and on reconnect.

After creating `dev_app.py`, run this from the repository root in the VS Code terminal to start the local fixture app:

```powershell
$env:UV_CACHE_DIR = "$PWD\.cache\uv"
$env:UV_PYTHON_INSTALL_DIR = "$PWD\.cache\python"
uv run --no-project --python 3.12 --with fastapi --with uvicorn --with "jinja2>=3.1,<3.2" --with python-multipart uvicorn campus_reuse_desk.console.dev_app:app --app-dir src --reload
```

Add the console dependencies to the shared `pyproject.toml` and update `uv.lock` on `arya`. Once Playwright and its pytest integration are in the locked dev group, set `PLAYWRIGHT_BROWSERS_PATH` to `$PWD\.cache\playwright`, run `uv run playwright install chromium`, and run `uv run pytest tests/e2e/console --browser chromium`.

**Check:** The local app opens at `http://127.0.0.1:8000/console/cases`. It renders both sample cases, lets you switch between fixture roles, and loads HTMX and CSS from local assets. Each action has an exact request and response example.

## 2. Build the case workspace and requester flow

Give the requester a form for event date and deadline, venue, loan period, equipment and quantities, device or compatibility constraints, pickup preferences, and allowed substitutions or partial fulfillment. Use inline errors and preserve input on a validation failure. After submission, show the case ID and move into the live case workspace.

- At the top of the workspace show case type, current status, event deadline, and the next pending action. Show **Request received** as soon as the case ID arrives. Use distinct **Planning**, **Awaiting operator confirmation**, **Awaiting staff approval**, **Replanning**, and **Loan confirmed** labels. Show each event on its own in a recovery case.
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

- **Reviewer:** At **Awaiting staff approval**, show the exact revision, citations, unresolved items, and changes against the prior revision. Show a message that the new booking or amendment is pending. Send the revision ID with Approve or Reject. Disable repeat clicks while a request is pending. If approval is stale, show the blocked action and leave it on the timeline. The next valid revision gets a fresh decision. Show **Loan confirmed** or **Amendment confirmed** only after the commit result arrives.
- **Operator:** List assigned requests with department, asset, site, proposed handoff, status, and expiry. Confirm or decline the exact request and window. Show expired and replaced requests as read-only, and update the requester and reviewer views when the operator decision arrives. A confirmation reserves no equipment by itself.
- **Staff:** Build a normal disruption form for a site closure or unavailable asset, with the effective time and reason. The form returns a recovery case. Add separate controls for loading fixtures and creating scripted competing bookings only when the server enables the isolated showcase environment.
- **Accessibility and errors:** Label state with text as well as color. Ensure keyboard access, visible focus, clear loading and empty states, safe rendering of free text, and actionable messaging on stale data, failures, expired sessions, or denied actions.

**Check:** Exercise the fixture matrix with requester, reviewer, operator, and staff roles. Confirm that a rejection, expired confirmation, and stale approval can each be understood from the case screen. A repeated commit response displays one receipt. Test accidental duplicate clicks, missing permissions, and escaped text in the browser.

## 5. Walk each showcase before integration

1. **New equipment loan:** Submit a loan request and follow the two retrievals. Use the staff checkpoint to fill the 9:15 a.m. slot. Show the conflict and the change to 9:40 a.m. Review and approve the new proposal. Open the resulting confirmed loan and show the revised slot and readiness time.
2. **Coordinated recovery:** Show the affected reservations after North Hall closes. Open the recovery proposal, place the competing adapter booking, and attempt approval. Show the stale outcome and preserved state. Respond as the Engineering operator, return to the revised route with its new citation, approve the exact revision, and show both updated reservations and the one commit receipt.

Once both paths are usable, finish the deeper inventory, audit, and browser test coverage listed in UI-01 to UI-14. Include an operator decline or late-window case, a role denial, and a reconnect in verification.

**Check:** The other teammate can follow both paths from the browser without raw logs. Record browser test results and a dry-run timing. No browser errors appear on the showcase path. The fixture mode is clearly labeled in any screenshots used during development.

## 6. Integrate and record the real workflows

Mount the console router in Aditya’s FastAPI app with the live service provider. Check each action and timeline update against real responses and persisted state. Update the contract and samples if integration reveals a required interface change. Run both cases on the deployed Cloud Run Instance and capture the evidence needed for the video and report.

**Check:** In both deployed showcases, show the validated revision and unchanged loan state at **Awaiting staff approval**, then the assigned staff decision and Firestore receipt. In recovery, show the operator confirmation and stale approval separately from final approval. Check the same case after restart. Measure the first visible update against the p95 target of three seconds. Aim for roughly three minutes on allocation, four on recovery, and the remaining time on architecture, monitoring, and verified results. Keep the final MP4 within 5–10 minutes.
