# Campus Reuse Desk

## Page 1 · The project and what we’re building

We’re building an agent that arranges short-term loans for student events at a fictional campus. **Facilities** handles tables and chairs through an inventory API. **Media Services** handles projector kits and adapters through a booking portal. **Event Logistics** handles carts, dollies, and dock slots. **Engineering AV** uses a staff queue for portable displays. Each department has its own pickup locations and rules.

### Two connected workflows

1. **New equipment loan.** Hermes retrieves the missing Facilities cart rule and proposes an itinerary. Another booking fills the loading slot before validation. Hermes finds a later slot, rechecks setup time, and presents the revision for staff approval. The console shows the confirmed loan.
2. **Coordinated recovery.** North Hall closes and disrupts two events. Another booking takes the only USB-C adapter mid-review, so the app blocks stale approval. Hermes finds an alternative, retrieves the Engineering pickup rule, and waits for the operator. Staff approve the revised route and the app commits the amendment once.

### Three advanced features

| Feature | What we’ll show |
|---|---|
| **Agentic RAG with iterative retrieval** | The agent spots a missing rule, chooses a follow-up search, and cites the applicable policy section and version. |
| **Multi-step planning with self-correction** | A live inventory check invalidates the plan. Hermes uses the new facts to change the allocation or escalate. |
| **Human-in-the-loop approval** | Staff approve or reject an exact proposal in a browser. A revised proposal needs fresh approval. |

The demo shows why stock availability alone is insufficient. An eligible replacement can still fail the plan if the department cannot release it in time.

<div style="break-before: page; page-break-before: always;"></div>

## Page 2 · Setup, verification, and team split

### Setup

- **Path 1 deployment.** Run Hermes Agent on a **Google Cloud Run Instance**. The fictional department portals and operator queue share Firestore for reliable commits and durable state. Cloud Logging and Monitoring show latency, errors, and blocked approvals.
- **Model and tools.** Use **USC ChatGPT Edu via Hermes’ native Codex OAuth**. Test GPT-5.6 Sol if our account exposes it and pin the model after a deployed tool-call check. If OAuth or quota is unreliable, use **Claude Sonnet 5.5 via the paid Anthropic API**. Search the versioned policy corpus with a local full-text index. Both models run remotely.
- **Write protections.** The app checks reviewer authority, proposal version, live availability, route feasibility, and any required operator confirmation. Firestore commits equipment and pickup claims together. Repeated approvals produce one recorded update.

### What we’ll verify and submit

Compare the full agent with a one-pass retrieval baseline on fixtures with known outcomes. Check complete bundles, correct department routing, operator decline or delay, and pickup deadlines. Measure success, citation correctness, latency, tokens per session, and weekly deployment cost. Verify restart recovery. Run three or more real prompt-injection tests and record traces, outcomes, and mitigations.

Submit the source and README with the completed **Capability-to-Code Map**, a **5–10 minute deployed demo**, a **10+ slide technical presentation** covering the five required topics, and the evaluation report. Each person submits their own **200–300 word process log**.

### Team split

[Aditya](Aditya_workflow.md) owns the backend, agents, Firestore, and Cloud Run. [Arya](Arya_workflow.md) builds the console with FastAPI, Jinja2, and HTMX. Both use the [API contract and sample responses](API_CONTRACT.md) to build and verify independently before integration.

[Full project specification](CAPSTONE_PROJECT_SPEC.md) · [Assignment 4 master](reference_docs/Assignment_4_Description.pdf)
