# Campus Reuse Desk

Campus Reuse Desk is an equipment-loan application under development for CSCI 599 Assignment 4. It is designed for day-to-day use by requesters, equipment operators, and staff reviewers. Hermes will assemble multi-department equipment bundles and pickup itineraries. Staff will approve an exact proposal revision before the application changes any loans in Firestore. The recorded showcases will use synthetic campus data to demonstrate the same application workflows.

> **Status:** project scaffold. Setup, run and deployment instructions, and the completed Capability-to-Code Map, will be added as each part is implemented and verified.

## Documentation

| Document | Purpose |
| --- | --- |
| [agent_docs/CONTEXT.md](agent_docs/CONTEXT.md) | **Start here.** Current state, next tasks, session log, and the new-session prompt |
| [agent_docs/AGENTS.md](agent_docs/AGENTS.md) | Team working agreement: scope, rules, workflow, validation standard |
| [agent_docs/REQUIREMENTS.md](agent_docs/REQUIREMENTS.md) | Every graded requirement with ID, source, evidence, owner and status |
| [agent_docs/CAPSTONE_PROJECT_SPEC.md](agent_docs/CAPSTONE_PROJECT_SPEC.md) | Full design specification |
| [agent_docs/API_CONTRACT.md](agent_docs/API_CONTRACT.md) | Selected frontend/backend interface and sample responses for both showcases |
| [agent_docs/TEAMMATE_BRIEF.md](agent_docs/TEAMMATE_BRIEF.md) | Two-page project summary |
| [Aditya's workflow](agent_docs/Aditya_workflow.md) | Backend, Hermes, Firestore, Cloud Run, and verification checkpoints |
| [Arya's workflow](agent_docs/Arya_workflow.md) | Interactive operations console, contract fixtures, and browser verification checkpoints |
| [agent_docs/reference_docs/](agent_docs/reference_docs/) | Assignment 4 master and the Capability-to-Code Map template (unchanged) |

Aditya will implement and verify the full backend, including the deployed Hermes workflows, before handing it to Arya. Arya will then build the console against the verified API and use the sample exchanges for browser regression tests.

## Planned demo

1. **New equipment loan.** Hermes retrieves a missing cart-release rule, verifies pickup availability, and revises the itinerary when an early loading slot becomes unavailable. A reviewer approves the revised proposal and the console shows the confirmed loan.
2. **Two-event recovery.** A North Hall closure displaces two approved loans. A competing booking makes the reviewed proposal stale, so Hermes searches for an alternative, obtains an Engineering operator confirmation, and replans. Staff approve the new revision and the app applies the coordinated amendments once.

## Setup

_To be added._

## Run locally

_To be added._

## Deploy

_To be added._

## Capability-to-Code Map

_To be completed against the final commit with verified file paths and line ranges._

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Agentic RAG with iterative retrieval | | | |
| Advanced Feature 2 | Multi-step planning with self-correction | | | |
| Advanced Feature 3 | Human-in-the-loop approval | | | |
| Guardrail 1 | | | | |
| Adversarial Evals | 3+ prompt injection tests | | | |
| Evaluation Harness | Custom task-success harness | | | |
| Deployment / Persistence | Cloud Run Instance + Firestore | | | |
