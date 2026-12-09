# Process log — Aditya

I used Codex to help build, debug, and review Campus Reuse Desk. Codex generated parts of the Firestore workflow, the API and console, and the test and evaluation code. I worked through those changes step by step and checked what they did before moving to the next checkpoint.

I learned how Firestore works and how to design a schema for cases, proposal revisions, operator confirmations, and loans. Writing the campus policies and the API contract made me think about what information the planner needs from each department. I learned how to connect Hermes to the workflow and where human judgment belongs. Hermes can retrieve policies and revise a plan. An operator confirms the handoff, and a reviewer decides whether to approve that exact revision before Firestore updates the loans.

I learned to write tests that check the records after a decision, including when an approval is stale or repeated. I worked on a custom evaluation harness for campus loans and recovery. It compares full Hermes with one-pass retrieval using the same cases and safeguards. I verified the workflows locally and checked the Cloud Run evidence for restarts, guardrails, and three prompt-injection tests.

The biggest thing I learned was how to investigate latency. I broke the wait down by planning phase and looked at the traces to see where Hermes repeated work. I tested changes that reused policy evidence and preserved pickups that were still valid. Rerunning both showcases helped me check that faster planning still produced valid proposals and kept the human approval step intact.
