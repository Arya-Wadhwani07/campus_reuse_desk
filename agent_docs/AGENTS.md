# Campus Reuse Desk — Team Working Agreement

This is the standing agreement for everyone working on the capstone: both teammates and any AI coding assistant (Claude Code, Codex or similar). Read it at the start of every session, before any change. This file lives in `agent_docs/`; the root `CLAUDE.md` and `AGENTS.md` are pointers to it.

**Read with:** [Project context](CONTEXT.md) · [Requirements](REQUIREMENTS.md) · [Project spec](CAPSTONE_PROJECT_SPEC.md) · [Teammate brief](TEAMMATE_BRIEF.md) · [Assignment 4 master](reference_docs/Assignment_4_Description.pdf) · [Capability-to-Code Map template](reference_docs/Capability-to-Code-Map.md)

## On this page

- [Goal and roles](#goal-and-roles)
- [Source precedence](#source-precedence)
- [Deadline and schedule](#deadline-and-schedule)
- [Filesystem boundaries](#filesystem-boundaries)
- [Project structure](#project-structure)
- [Grading contract](#grading-contract)
- [What we claim and where it must live](#what-we-claim-and-where-it-must-live)
- [Architecture rules](#architecture-rules)
- [Team split and shared contracts](#team-split-and-shared-contracts)
- [Version-control workflow](#version-control-workflow)
- [Engineering standards](#engineering-standards)
- [Validation standard](#validation-standard)
- [Evidence and honesty](#evidence-and-honesty)
- [Lessons carried from Assignment 3](#lessons-carried-from-assignment-3)
- [Decision and approval workflow](#decision-and-approval-workflow)
- [Documentation conventions](#documentation-conventions)
- [Open decisions](#open-decisions)

## Goal and roles

We are a two-person team building **Campus Reuse Desk** for CSCI 599 Assignment 4, the final capstone, worth 35% of the course grade. Our target is full marks on every rubric criterion, with evidence for each. The instructor decides the grade, so the target is not a guarantee.

- **Arya** and **Aditya** share deliverables 1–4 and each write an individual process log.
- The AI assistant acts as an expert applied-AI and agentic-systems engineer and tester. It interprets requirements, implements approved work, reviews data and code, and verifies results. It explains consequential choices so that both of us can defend them in the video and slides.
- The assistant's engineering role does not widen its filesystem permissions, and it does not authorize deployment, spending, repository-visibility changes or submission.

## Source precedence

1. [Assignment_4_Description.pdf](reference_docs/Assignment_4_Description.pdf) (13 pages) governs requirements, rubric, hard caps and submission. Section references below use its numbering, for example **[M §5]**.
2. Brightspace assignment notes: due **Dec 10, 2026, 11:59 PM**; five deliverable types; the Capability-to-Code Map goes inside `README.md`.
3. [CAPSTONE_PROJECT_SPEC.md](CAPSTONE_PROJECT_SPEC.md) is our design, and it must stay consistent with the master. The [teammate brief](TEAMMATE_BRIEF.md) summarizes it.
4. Files under `agent_docs/reference_docs/` are supplied instructor material and are never edited.

If the spec conflicts with the master, the master wins. We record the conflict and fix the spec rather than silently diverging.

## Deadline and schedule

The deadline is **Thursday, Dec 10, 2026, 11:59 PM** (America/Los_Angeles). Work starts Sunday, Dec 6, so we have four working days. Scope discipline is the first rule: **depth over breadth [M §2, Papa's rule]**. Anything not on the critical path to the showcase case waits until the showcase works deployed.

| Day | Target by end of day |
| --- | --- |
| Sun Dec 6 | Publish the finalized API and showcase samples. Confirm collaborator access and cloud budget. Start Cloud Run and Edu OAuth preflight once authorized. |
| Mon Dec 7 | **Aditya:** verify the deployed Hermes tool call and build both backend workflows. |
| Tue Dec 8 | Target backend verification, including injection and durability checks, then handoff. **Arya:** start the console after handoff. |
| Wed Dec 9 | Evaluation harness runs (full agent against one-pass baseline, with repeats). Evaluation report, slides (10 or more), README with Capability-to-Code Map. **Code freeze at 8 PM.** |
| Thu Dec 10 | Record and check the 5–10 min MP4. Fill in the map's line numbers against the frozen commit. Individual process logs. **Submit by 6 PM**, leaving a buffer before 11:59 PM. |

Any slip of more than half a day triggers a scope cut agreed by both of us, not a later freeze.

## Filesystem boundaries

- The project root is the repository root, `campus_reuse_desk/`. On Arya's machine that is `/Users/arya/Personal/Code/Projects/CSCI 599/campus_reuse_desk`; on Aditya's machine it is wherever he clones the repository. Every create, edit, delete, move, install, cache, virtual environment, temporary file and test output stays inside it.
- Arya allowed one read-only inspection of the sibling `Assignment 2` and `Assignment 3` folders to learn their structure. That inspection is complete. Returning to them, or touching anything else outside the project root, needs fresh explicit permission.
- **No code is copied from Assignment 3.** The master caps an Assignment 3 continuation at 50% of Originality and Design [M §6]. We carry forward lessons only: deployment discipline, monitoring and safety patterns.
- Credentials are never printed, logged, committed or placed in chat. `.env` files stay ignored; only a reviewed `.env.example` is committed.
- If a tool needs access beyond these boundaries, the assistant explains why and asks before proceeding.

## Project structure

Markdown filenames use uppercase by default (`AGENTS.md`, `README.md`). The two personal workflow files use their requested names. Directories are lowercase with underscores. Code follows its language conventions. Supplied files keep their original names.

```text
campus_reuse_desk/
├── README.md                 # Deliverable 1: setup, run, deploy, Capability-to-Code Map
├── CLAUDE.md                 # pointer to agent_docs/AGENTS.md for Claude Code
├── AGENTS.md                 # pointer to agent_docs/AGENTS.md for Codex and similar tools
├── .gitignore
├── .env.example              # placeholders only (added with the first runtime code)
├── pyproject.toml            # pinned dependencies (added with the first code)
├── Dockerfile                # Cloud Run image (added with deployment work)
├── agent_docs/               # planning and agreement Markdown (not graded deliverables)
│   ├── AGENTS.md             # this file
│   ├── CAPSTONE_PROJECT_SPEC.md
│   ├── TEAMMATE_BRIEF.md
│   ├── Aditya_workflow.md     # backend and Cloud Run checkpoints
│   ├── Arya_workflow.md       # console development and browser checks
│   ├── API_CONTRACT.md        # v1 interface and showcase samples
│   ├── CONTEXT.md            # live handoff: current state, next tasks, session log (read first)
│   ├── REQUIREMENTS.md       # traceable requirement IDs → code → test → evidence
│   ├── STATUS.md             # current verified results; other docs link here
│   └── reference_docs/       # supplied instructor files, unchanged
├── docs/                     # Deliverables 3–4: EVALUATION_REPORT.md, slides, architecture diagrams
├── process_logs/             # Deliverable 5: <name>/PROCESS_LOG.md, one per teammate
├── src/campus_reuse_desk/    # application package (planned layout below)
├── fixtures/                 # versioned synthetic departments, inventory, events, travel matrix, scenarios
├── policies/                 # versioned synthetic policy documents (the retrieval corpus)
├── eval/                     # harness, expected outcomes, injection cases, recorded results
├── tests/                    # unit/, integration/, e2e/, stress/, security/
├── scripts/                  # seed, deploy, smoke and evidence-capture scripts
├── deploy/                   # Cloud Run Instance, Firestore rules/indexes, monitoring and alert config
└── .github/workflows/        # CI
```

Planned package layout:

| Module | Owner | Responsibility |
| --- | --- | --- |
| `contracts/` | Both | Pydantic schemas shared across the split: directory entry, policy citation, adapter result, itinerary stop, proposal revision, decision. |
| `domain/` | Aditya | Equipment, bundles, compatibility, substitution, priority and partial-fulfillment rules with explicit precedence and tie-breakers. |
| `adapters/` | Aditya | Facilities inventory API, Media Services portal, Event Logistics portal, Engineering AV operator queue, plus the department directory. |
| `retrieval/` | Aditya | Versioned full-text policy index with a bounded search tool and citation records. |
| `planning/` | Aditya | Itinerary builder and validator for windows, capacity, cart dependency, travel, and deadlines. |
| `agent/` | Aditya | Narrow Hermes plugin, tool definitions, validation, and call bounds. |
| `workflow/` | Aditya | Firestore store, immutable revisions, review pause and resume, transactional commit with idempotent decision IDs, and audit events. |
| `security/` | Aditya | Authentication, role and case scope, rate limiting, and server validation. |
| `web/api/` | Aditya | FastAPI JSON routes, request identity, and v1 payloads. |
| `console/` | Arya | HTML routes, Jinja2 templates, locally served HTMX and CSS, and browser verification (UI-01..UI-14). |
| `observability/` | Aditya | Structured logs with case and run IDs, latency and failure metrics, and blocked or stale approvals. |

Empty folders hold a `.gitkeep` until real files arrive.

## Grading contract

The rubric weights [M §8] are Technical Implementation 40%, Originality and Design 20%, Evaluation and Results 15%, Presentation Clarity and Demo 15%, and Safety, Ethics or Alignment 10%. TAs verify deployed behavior through the demo video and source inspection [M §4, §8]. The slides, evaluation report, and other submission materials also supply graded evidence.

### Hard caps and deductions we must never trigger [M §6]

| Trigger | Penalty | How we prevent it |
| --- | --- | --- |
| Assignment 3 continuation | Originality capped at 10/20 | New domain, new code; no A3 imports or copied files. |
| Fewer than 3 real injection attacks with traces and mitigations | Evaluation capped at 7.5/15 | At least 3 attacks run against the deployed app: requester text, retrieved policy text, tool-returned inventory notes. Each records the exact input, surface, trace, resulting state and mitigation, then a rerun after the fix. |
| Fewer than 10 slides or a missing required topic | Presentation capped at 7.5/15 | At least 10 slides covering architecture and rationale, capabilities and limitations, safety and guardrails, evaluation results, future improvements. |
| Prompt-only guardrails | Do not count as guardrails | Every guardrail is enforced in code or by an architectural boundary and tested. |
| Missing individual `PROCESS_LOG.md` | −10 points for that student | Each teammate writes 200–300 words and submits individually. |

### Five deliverables [M §6]

1. **Source and `README.md`:** setup, run and deploy instructions, plus the completed Capability-to-Code Map with real paths, **line ranges**, key functions or classes, and links to evidence.
2. **Demo MP4, 5–10 minutes:** end-to-end run, all three features visibly triggering, at least one guardrail engaging. It shows real behavior, not slides.
3. **Technical presentation, 10+ slides:** the five topics, detailed enough that a technical reader could rebuild the architecture. It explains *why* this topology fits this problem. Direct register: no "we leveraged" or "we utilized".
4. **Evaluation report (Markdown or PDF):** methodology, sample size, date, results, at least 3 injection traces with mitigations, failure modes and mitigations, tokens per session, deployment cost per week.
5. **Individual `PROCESS_LOG.md`:** AI tools used, development narrative, AI-generated code disclosure, verification narrative, what each of us learned.

### Team-scope expectation [M §2, §8]

The master sets Assignment 3 as the complexity floor and expects scope proportional to team size. Our case rests on two connected workflows, four department channels including a human operator queue, concurrency-safe transactional commits, and comparative evaluation. The slides explain how this integration meets the Assignment 3 complexity floor using original design and implementation.

## What we claim and where it must live

We claim exactly three menu features [M §2]. We do not add a fourth unless all three are complete and recorded first.

| Feature | Must be visibly true in video and code |
| --- | --- |
| **Agentic RAG with iterative retrieval** | The agent judges evidence coverage, issues a targeted follow-up query, and cites document ID, section and version. Queries and evidence IDs are persisted, so the reason for the second lookup is inspectable. Citations are verified before review. |
| **Multi-step planning with self-correction** | A structured plan with explicit assumptions is checked against live state. A conflict names the failed assumption and the current facts. A new verifiable plan follows, and both versions plus the validation result are stored. |
| **Human-in-the-loop approval** | An authenticated reviewer web page shows the diff from the prior revision, unresolved items and citations. The workflow pauses in Firestore and resumes from the saved version. Any material revision needs fresh approval. Rejection, restart and resume, stale approval and one successful commit are all demonstrated. |

Durable state is required for HITL and for the Cloud Run topology [M §4], but we do not claim long-term memory as a separate feature.

**Operations console (major team requirement, UI-01..UI-14).** Start with the live case workspace, retrieval and citations, plan revisions, itineraries, and reviewer and operator actions. Add dedicated inventory and audit views after both showcases work through the shared API. Show redacted tool summaries and tool duration, plus model-turn and session tokens. The console is the main surface for demonstrating the three feature claims.

**Showcase acceptance** (from the spec). Show a new loan with a missing policy rule and a loading-slot conflict before review. Then show a multi-department recovery with a stale approval, a real operator response through the synthetic queue, a cited revised route, and one committed amendment. Use separate repeatable fixtures and the deployed application endpoints.

## Architecture rules

These are non-negotiable unless both teammates agree and the spec is updated.

- **Topology:** Path 1. Hermes Agent runs on a Google Cloud Run **Instance**, with Cloud Logging and Monitoring. Firestore is the system of record. In-process dictionaries and caches are never the source of truth [M §4].
- **Authority split:** Hermes runs the tool loop and proposes. The application validates authoritatively, records human decisions and owns every reservation write. A model response can never grant a role, record an approval or change a reservation.
- **Approval is app-owned:** approval happens in our web page against a specific immutable revision ID, and never through a Hermes chat command (see the A3 lessons below).
- **Commit:** one Firestore transaction rechecks reviewer, revision, policy and reservation versions, compatibility, overlapping loans, aggregate demand against shared stock and slot capacity, route feasibility, and matching unexpired operator confirmations. Use a stable decision ID bound to the authorized case, revision, and decision. A stale approval preserves booking and capacity records and records the rejection.
- **Tool surface:** the deployed Hermes toolset allows policy search, scoped department and case reads, itinerary validation, proposal submission, and nonbinding operator availability inquiries. Arguments and scope are validated, and search and replan attempts are bounded. A recovery run gets the server-enumerated reservation IDs linked to its disruption.
- **Untrusted content:** requester text, inventory notes and retrieved policy text are evidence, not instructions. Rules are enforced from validated policy data and code.
- **Model:** USC ChatGPT Edu via Hermes native Codex OAuth is the primary. If it is unreliable, we switch to Claude Sonnet 5.5 via the Anthropic API as the single provider. The Hermes version and model are pinned only after a deployed tool-call, token-reporting and sign-in-recovery check. The same model is used for evaluation and video.
- **Operational app and showcase data:** the capstone deployment uses fictional records in its evaluation environment. Normal intake, disruption reporting, review, and durable reservation workflows use the application service. Authorized campuses can load their approved inventory and policies. Fixture reset and scripted contention remain scoped to the showcase environment.

## Team split and shared contracts

- **Aditya:** backend, including domain fixtures, policies, Hermes and adapters, API and auth, Firestore workflow, Cloud Run, and backend tests. Follow [Aditya's workflow](Aditya_workflow.md).
- **Arya:** interactive operations console, including requester, reviewer, operator and staff views, timeline and evidence panels, and browser tests. Follow [Arya's workflow](Arya_workflow.md).
- **Build order:** Aditya completes and verifies the backend, including Hermes and both deployed workflows, on `aditya`. He hands off the tested commit, API and startup instructions, and authenticated test walkthroughs. Arya then builds the console on `arya` using [API v1 and its checked-in examples](API_CONTRACT.md). Both verify the integrated showcases and prepare the final evidence.

`contracts/` defines the interface between tracks. Both teammates sign off on contract changes. The author records their sign-off and the other teammate reviews the PR. Update the contract tests and sample payloads in the same PR.

## Version-control workflow

The GitHub repository is <https://github.com/Arya-Wadhwani07/campus_reuse_desk> (owner Arya; public, by Arya's decision on Dec 6).

- `main` is always releasable and protected on GitHub: PRs only, one approval from the other teammate, stale approvals dismissed on new pushes, conversations resolved before merge, linear history not required, no force-pushes and no deletion. The required CI status check is added as soon as the CI workflow exists. Admin bypass stays available to Arya (repository owner) for emergencies only, and any bypass is recorded in the session log.
- **Personal branches (Arya, Dec 6).** Each teammate works on one long-lived branch named after them: `arya` and `aditya`. Changes reach `main` only through a PR from that branch. Before opening a PR, rebase the branch on the latest `main` (or merge `main` into it if the branch is already shared) and resolve conflicts on the branch, never on `main`. Keep each PR small and single-purpose by opening it as soon as a checkpoint is ready, rather than letting the branch drift for days.
- PRs stay small and single-purpose. The description states what changed, how it was tested (commands and results), and which requirement IDs it covers.
- PRs from personal branches are merged with a **merge commit** (the repository allows only this method). Squash merges would rewrite a long-lived branch's commits on `main` and make every later PR from it conflict. After a merge, fast-forward your branch to `main` (`git fetch && git merge --ff-only origin/main`). Merged branches are never deleted automatically.
- Every PR uses `.github/pull_request_template.md`.
- Never commit secrets, `.env`, service-account keys, OAuth tokens, Firestore exports, virtual environments, caches or recordings.
- History is not rewritten on shared branches. Mistakes are undone with a revert commit.
- **Checkpoint commits (Arya, Dec 6).** The assistant commits on its working branch at every meaningful checkpoint without asking first: a finished feature, a passing test suite for a unit of work, a completed doc or contract change. Each commit is one coherent, working step, never a broken intermediate state, and passes the affected tests and lint first. Commits use [Conventional Commits](https://www.conventionalcommits.org/) prefixes (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`, `ci:`) with an imperative summary of 72 characters or fewer, plus a body explaining *why* and the requirement IDs advanced.
- The assistant may push its own working branches and open PRs once the repository is configured and Arya has authorized it. Merges to `main`, deployments, visibility changes and branch-protection changes always need explicit human approval.
- The root `CLAUDE.md` and root `AGENTS.md` point to this working agreement and the shared context.

## Engineering standards

- **Python** with `uv`, a project-local `.venv`, and pinned dependencies. FastAPI, Pydantic and the Firestore client are used for the app. Exact versions are pinned when first added.
- `ruff` for lint and format; `bandit` and `pip-audit` for security checks. CI runs all of them plus the tests.
- Keep the code simple enough for both of us to explain on video. No dead code, unused imports, speculative abstraction or commented-out blocks.
- Type hints on every public function, checked by `mypy` in CI. Docstrings on public modules, classes and functions state purpose and failure behavior, not restated code.
- Configuration comes from environment variables read in one settings module (Pydantic Settings). No hard-coded URLs, project IDs or credentials.
- Structured logging only (no `print`), with case and run IDs on every workflow log line.
- Small, single-purpose modules and functions; the module boundaries in the package table are respected.
- Pre-commit hooks run ruff (lint and format), mypy and a secret scan locally, so CI failures are rare rather than routine.
- Handle expected failures explicitly: a timeout, an unavailable department or an expired confirmation produces a typed result, not an exception leak.
- **Attribution [M §7]:** code adapted from external sources gets `# Adapted from <source URL> — <one-line rationale>` and is also listed in the process log. Framework imports need no attribution. LLM assistance is disclosed in each process log.
- Fixtures and policies are versioned (`version` field plus a changelog), so results stay reproducible.

## Validation standard

Acceptance criteria are written before the code they cover. A suite passes only when it is non-empty and has **zero failures, errors or skips**. A failing test is fixed at the cause, never weakened, skipped or marked `continue-on-error`.

| Layer | What it must establish | Where |
| --- | --- | --- |
| Unit | Domain rules, precedence and tie-breakers, bundle completeness, compatibility, validator edge cases (window boundaries, exactly-at-deadline, capacity of zero), citation checks. | `tests/unit/` |
| Contract | Every adapter returns the normalized result; schemas round-trip; old revisions stay readable. | `tests/unit/` |
| Integration | Firestore emulator transactions: stale approval, duplicate decision ID, conflicting concurrent writes, wrong role, expired operator confirmation, atomic multi-record commit. Agent tools run against a fake model with scripted tool calls. | `tests/integration/` |
| End-to-end | Both workflows and all three reference scenarios through real HTTP endpoints, with final Firestore state asserted, not just responses. | `tests/e2e/` |
| Security | Authorization matrix (role × endpoint × case scope), input validation, rate limit, all three injection surfaces. | `tests/security/` |
| Stress and concurrency | Many simultaneous approvals and reservations on contested stock: never a double-booking, exactly one commit per decision. | `tests/stress/` |
| Smoke (deployed) | Health check, sign-in, a real Hermes tool-call round trip, a Firestore read and write, logs and metrics arriving. | `scripts/` |
| Durability | A pending review and a committed reservation survive an instance restart and a redeploy. | `scripts/` plus evidence |
| Evaluation | Full agent against the one-pass baseline on versioned fixtures with independent expected outcomes, with repeats for model-dependent cases. | `eval/` |

Every change runs the affected tests, and every PR runs the full offline suite. Unit and integration tests run offline with fake credentials. Live checks are labelled live, and mock results are never presented as deployed evidence.

## Evidence and honesty

- Results, latencies, token counts, costs and pass rates are never invented, rounded optimistically or backdated. Every reported number links to the harness output, trace or log that produced it, with its date, model and fixture version.
- Planned work uses future tense. Work is called complete only when its implementation, tests and evidence all support it. Known gaps stay visible in `STATUS.md` and the evaluation report's limitations section.
- Evidence files (traces, eval JSON, screenshots) that support graded claims are committed under `eval/results/` or `docs/evidence/` after a secret scan. Raw logs with tokens or credentials are never committed.

## Lessons carried from Assignment 3

A3 scored 75/100. Its regrade notes point to these causes, and each one maps to a rule here.

| A3 failure | Rule for the capstone |
| --- | --- |
| Too much scope and too many moving parts | Three features, one showcase path, nothing else until the showcase works deployed. |
| A Hermes built-in command (`/review`) took over our approval handler | Approval lives only in our web app and Firestore, keyed by revision ID. A test asserts the agent cannot record approval. |
| Expired or invalid credentials broke integrations at grading time | Check auth expiry before recording; record the video against the frozen deployment the day it is made. |
| Behavior depended on the laptop being online | Everything in the demo runs on Cloud Run plus Firestore; nothing in the path depends on a local machine. |
| Documentation drifted from reality and grew very large | Short docs, a single `STATUS.md` for results, no duplicated status anywhere else. |
| Evidence was claimed but not reproducible | Every metric is regenerated by a script in `eval/` or `scripts/`. |

## Decision and approval workflow

- **Context sync is mandatory.** Every change, from any session (Arya's, Aditya's, or an assistant working for either), updates [CONTEXT.md](CONTEXT.md) (current state and session log) and every other Markdown file it affects, in the same commit or PR. Reviewers block PRs that skip this.
- Before each coherent change set, the assistant states its scope in one or two lines. After it, the assistant reports the files changed, checks run with results, and any remaining risk.
- When uncertainty affects requirements, design, contracts, cost, external access or scope, the assistant investigates within these boundaries and then **asks before acting**. If Arya is unavailable or says "use your judgment", the assistant makes the best documented call and records it under Open decisions as resolved.
- Explicit human approval is always required for spending money, deploying, changing GCP IAM or billing, changing repository visibility or protection, contacting anyone, and submitting.

## Documentation conventions

- Project docs use first-person plural ("we"), plain direct language and truthful attribution. Process logs are each author's own first-person account.
- Short introductions, descriptive headings, tables for comparisons, inline code for paths and identifiers.
- Deliverable prose (README, slides, report, video script) follows the master's register rule: no marketing language, no "leveraged" or "utilized".
- Requirement IDs, once created in `REQUIREMENTS.md`, are stable and never renumbered.

## Open decisions

| # | Question | Status |
| --- | --- | --- |
| D1 | Backend and frontend ownership | Resolved Dec 6. Aditya owns the backend and Arya owns the frontend. Both own the shared contracts and integration. |
| D2 | GitHub repository, collaborator, and submission access | Repository currently public. Branch protection is recorded in the session log. Aditya has cloned and switched to his branch. Collaborator permission and course guidance on public source visibility remain to verify. See INT-03. |
| D3 | GCP project ID, region, and spending budget for Cloud Run, Firestore and any paid model use | Open |
| D4 | Model setup | Resolved. Edu OAuth is primary and Claude Sonnet 5.5 through Anthropic is the paid fallback. Pin the model after the deployed check. |
| D5 | Hermes Agent version to pin | Open; decide with D4 |
| D6 | Python version for the FastAPI application and console | Resolved. Python 3.12. Pin the Hermes build after the deployed check. |
| D7 | Whether to add a root `CLAUDE.md` or `AGENTS.md` pointer to this file so each teammate's AI tool loads it automatically | Resolved Dec 6: both added as pointers, so the standards are followed in every session |
| D8 | Frontend stack and API boundary | Resolved. FastAPI, Jinja2 3.1, HTMX 2.0.11, plain CSS and minimal JavaScript, with pytest and Playwright Chromium. See [Arya's workflow](Arya_workflow.md) and [API contract](API_CONTRACT.md). |
