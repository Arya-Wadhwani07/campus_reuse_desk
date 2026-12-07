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

3. Check out your personal branch (`arya` or `aditya`) and confirm you are on it. Never work directly on `main` (see [AGENTS.md → Version-control workflow](AGENTS.md#version-control-workflow)).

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
| Arya | A or B (to confirm) | — |
| Aditya | A or B (to confirm) | — |

- **Track A:** fixtures, policies and retrieval, department adapters, itinerary planning, Hermes tools.
- **Track B:** Firestore workflow and transactional commit, auth and roles, reviewer, operator and requester UI, Cloud Run deployment, monitoring.
- **Shared:** `src/campus_reuse_desk/contracts/` (changes need both approvals), integration, injection tests, evaluation, slides, video.
- **Individual:** each person writes and submits their own `process_logs/<name>/PROCESS_LOG.md` (200–300 words).

## Current state

_Last updated: 2026-12-06 by Arya's Claude Code session._

**Done**
- Read the master PDF, the spec, the brief and the Capability-to-Code Map template.
- Created the folder skeleton (see [AGENTS.md → Project structure](AGENTS.md#project-structure)), `.gitignore` and a README stub with an empty Capability-to-Code Map.
- Wrote `AGENTS.md` (working agreement), `REQUIREMENTS.md` (176 requirement IDs plus 5 open questions, all `Not started`) and this file.
- Renamed the local project folder from `Capstone` to `campus_reuse_desk`.

- GitHub repository created: <https://github.com/Arya-Wadhwani07/campus_reuse_desk> (public). Local git initialized on `main` with `origin` set; first commit `a40f1a6` (scaffold).
- Added the **operations console** as a major team requirement (REQUIREMENTS §23, UI-01..UI-14), reflected in the spec and AGENTS.md.
- Tightened standards in AGENTS.md: checkpoint commits with Conventional Commits, typing/mypy, settings module, structured logging, pre-commit hooks. Added root `CLAUDE.md` and `AGENTS.md` pointers (D7 resolved).

**Not done yet**
- Repository set up (Dec 6): `main`, `arya` and `aditya` branches exist; the first PR from `arya` merged into `main`; branch protection on `main` (1 approval, no force-push or deletion); merge-commit-only merges; PR template added. Aditya (GitHub `Artsyadi`) has been invited as a collaborator; the invite is pending his acceptance.
- **No code starts until Aditya is set up.** Arya will say when.
- Front-end stack not confirmed (D8 / Q-06; proposed FastAPI + Jinja + HTMX).
- No code, no `pyproject.toml`, no CI, no GCP resources.

**Next tasks, in order**
1. Aditya: accept the GitHub invite, clone, `git switch aditya`, and start the assistant with the new-session prompt above.
   Then add the CI status check to `main`'s protection once the CI workflow exists.
2. Both: confirm the Track A / Track B assignment (update the Team table above).
3. Both: agree on and commit the shared contracts in `contracts/`, with contract tests.
4. Both: settle the budget and model choice (Q-01, Q-04 in REQUIREMENTS.md), then do the deployed Hermes tool-call check on Dec 7.
5. Then follow the Dec 7 track work in the schedule.

## Key decisions

| Date | Decision | Where recorded |
| --- | --- | --- |
| 2026-12-06 | Claim exactly three features: Agentic RAG, Planning with self-correction, HITL approval. | AGENTS.md, REQUIREMENTS.md §4–6 |
| 2026-12-06 | Path 1: Hermes on a Cloud Run Instance, Firestore as the system of record, the app owns all writes and approvals. | AGENTS.md → Architecture rules |
| 2026-12-06 | Custom evaluation harness comparing the full agent with a one-pass retrieval baseline. | REQUIREMENTS.md §15 |
| 2026-12-06 | No code copied from Assignment 3; only lessons carried over. | AGENTS.md |
| 2026-12-06 | Python with `uv`, FastAPI, Pydantic, Firestore. Exact versions pinned when added. | AGENTS.md → Engineering standards |
| 2026-12-06 | Folder and repository name: `campus_reuse_desk`, matching the Python package name. | This file |
| 2026-12-06 | The operations console is a major team requirement: everything the system does is visible in the web app, not only in chat or logs. | REQUIREMENTS.md §23, AGENTS.md |
| 2026-12-06 | Assistants commit at every meaningful checkpoint on their working branch, using Conventional Commits. | AGENTS.md → Version-control workflow |

## Open decisions

The source of truth is [AGENTS.md → Open decisions](AGENTS.md#open-decisions) and [REQUIREMENTS.md → Open questions](REQUIREMENTS.md#open-questions-and-source-conflicts). Most urgent: the Track A/B assignment, the GitHub repository, the budget, and the primary model versus the fallback.

## Session log

Append one line per session, newest last. Say who, what changed, and what is left half-done.

| Date | Who | What changed | Left open |
| --- | --- | --- | --- |
| 2026-12-06 | Arya + Claude Code | Scaffolded the project; wrote AGENTS.md, REQUIREMENTS.md and CONTEXT.md; moved the spec and brief into `agent_docs/` and the supplied files into `reference_docs/`; renamed the folder to `campus_reuse_desk`. | GitHub repo, A/B split, budget, model choice. |
| 2026-12-06 | Arya + Claude Code | Recorded the GitHub repo URL; initialized local git on `main` with `origin`; updated AGENTS.md D2 and the version-control section. | Initial push, collaborator, branch protection, visibility. |
| 2026-12-06 | Arya + Claude Code | First commit on `main`. On branch `arya/frontend-and-standards`: added the operations console requirement (UI-01..UI-14, Q-06, D8), checkpoint-commit and coding standards, root `CLAUDE.md`/`AGENTS.md` pointers. | Push and PR pending the visibility decision; D8 front-end stack. |
| 2026-12-06 | Arya + Claude Code | Pushed `main` publicly; renamed the working branch to the long-lived personal branch `arya` and pushed it; switched the branch convention in AGENTS.md to personal branches. Coding paused until Aditya is set up. | Aditya onboarding, branch protection, D8, PR from `arya` to `main`. |
| 2026-12-06 | Arya + Claude Code | Added the PR template; switched to merge-commit-only merges; opened and merged the first PR (`arya` → `main`); enabled branch protection on `main`; created the `aditya` branch. | Aditya's collaborator invite; CI check to require once CI exists; D1, D8. |
| 2026-12-06 | Arya + Claude Code | Recorded that Aditya (`Artsyadi`) was invited. Waiting for him to set up before any code. | Aditya's setup; D1, D8. |
