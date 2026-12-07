# Campus Reuse Desk

## Page 1 · The project and what we’re building

We’re building an agent that arranges short-term loans for student events at a fictional campus. **Facilities** handles tables and chairs through an inventory API. **Media Services** handles projector kits and adapters through a booking portal. **Event Logistics** handles carts, dollies, and dock slots. **Engineering AV** uses a staff queue for portable displays. Each department has its own pickup locations and rules.

### Two connected workflows

1. **Allocate equipment.** Hermes finds each owner and request channel, assembles compatible equipment, and plans the order and timing of pickups. The itinerary accounts for travel, loading windows, dependencies such as getting the cart first, and setup before the event. Staff approve the exact plan.
2. **Recover approved reservations.** North Hall closes and disrupts two events. Hermes coordinates replacement tables, a cart, and AV pickups across three sites. Another booking takes the only USB-C adapter mid-review, so the app blocks the stale approval. Hermes checks the substitution policy, gets an Engineering operator’s confirmation for an alternate display, and replans the route for fresh approval. A handoff that misses the deadline triggers escalation.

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

### Suggested split

One of us can own department adapters, policy retrieval, and itinerary planning. The other can own operator and reviewer workflows, Firestore transactions, and deployment. We’ll agree on the proposal format, then integrate and test the demo together.

[Full project specification](CAPSTONE_PROJECT_SPEC.md) · [Assignment 4 master](reference_docs/Assignment_4_Description.pdf)
