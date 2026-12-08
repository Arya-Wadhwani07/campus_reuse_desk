# Checkpoint 5 backend handoff for Arya

The backend is ready for console development. Start from the verified backend source `e3815f45d84006891a41b866414ff936dff624c4`. The handoff commit on `aditya` contains the latest contract notes, evidence, and deployment instructions. The portable Git bundle pairs those documents with the verified runtime source and includes the expected merge of Arya's recorded branch. The later call-reduction experiment remains in the benchmark record. [Handoff verification](../eval/results/checkpoint5-backend-handoff.json)

## Start on your branch

Install Python 3.12, `uv`, and Git. Save the private `campus-reuse-checkpoint5.bundle` from Aditya and run this from your existing clone in the VS Code PowerShell terminal. Begin with a clean working tree. The prepared branch is based on the recorded `arya` tip `8112bc2`.

```powershell
git status -sb
$bundle = Read-Host 'Path to campus-reuse-checkpoint5.bundle'
git bundle verify "$bundle"
git fetch "$bundle" refs/heads/checkpoint5-arya-ready:refs/remotes/handoff/arya-ready
git switch arya
git merge --ff-only handoff/arya-ready
uv sync --locked --python 3.12
uv run --locked pytest -q tests/unit/test_api_contract.py
```

The fast-forward check protects any newer work on your branch. If it reports a divergence, coordinate the merge with Aditya using your current branch tip. Start with the fixture provider in [Arya's workflow](Arya_workflow.md#1-verify-the-backend-handoff-and-set-up-the-console). The [allocation fixture](../fixtures/contracts/v1/new_loan.json) and [recovery fixture](../fixtures/contracts/v1/coordinated_recovery.json) supply repeatable sample exchanges and local test roles. Fixture-based frontend work can begin with the repository and the local Python setup.

The [local backend runbook](LOCAL_BACKEND.md#run-the-local-verification) gives the Firestore emulator setup for a full API run. Aditya reran all 66 tests on an export of the verified source, including the API fixture contracts and both authenticated showcase paths with scripted model decisions. The deployed traces below contain the live Hermes runs.

## Access for a live walkthrough

| Item | Verified ordinary configuration |
| --- | --- |
| Instance | `campus-reuse-desk` in `project-1-511601`, `us-west1` |
| Resources | 2 vCPUs, 1 GiB |
| Image digest | `sha256:b397870570ee0781734efb73faeed892e7e4ab0faf9dd8b12564e18404a6961c` |
| Firestore | `campus-reuse-eval-ordinary`, with the bundled policy and fixture controls disabled |
| Planner | Hermes v0.22.7 with GPT-5.6 Sol via the deployment's USC Edu OAuth |
| Lifecycle | Stopped after verification. Aditya starts it for a scheduled live session. |

Use your own Google Cloud identity with access to invoke the capstone instance. Aditya confirms your IAM access and supplies fresh, expiring application test grants privately. Grant names in the verifier are `requester`, `other`, `staff`, `reviewer`, `operator`, and `wrong_operator`. Terminal requests send the Cloud Run identity in `X-Serverless-Authorization` and the application role token in `Authorization`. The provider login belongs to the Cloud Run deployment. The service account and Firestore access stay with the backend operator. [Deployed access and replay runbook](DEPLOYED_SHOWCASES.md#set-up-a-run)

For the console, use the session exchange and `X-CSRF-Token` on cookie-authenticated writes. Follow the server's returned role, scope, and allowed actions. Use the case event cursor `next_after` and deduplicate on `event_id` after reconnect. Display other sources such as policy prose as escaped text. [API v1 contract](API_CONTRACT.md)

## Replay both showcases

Aditya prepares a fresh isolated Cloud Firestore database for each workflow and confirms the active image and scenario clock. Run only after they confirm the selected database. The ordinary database contains the durable smoke-test record. Expect fixture controls to return 404 there.

```powershell
$endpoint = 'https://campus-reuse-desk-99344028053.us-west1.run.app'
$grantFile = Read-Host 'Path to the private application test grants JSON'
New-Item -ItemType Directory -Path .cache -Force | Out-Null
$env:CAPSTONE_RUN_ID_TOKEN = (gcloud auth print-identity-token).Trim()
try {
    uv run --locked python scripts/verify_deployed_showcase.py allocation --url $endpoint --grants "$grantFile" --output .cache/arya-allocation.json
    if ($LASTEXITCODE -ne 0) { throw 'Allocation verifier failed' }
} finally {
    Remove-Item Env:CAPSTONE_RUN_ID_TOKEN -ErrorAction SilentlyContinue
}
```

After Aditya selects the fresh recovery database, repeat with `recovery` as the workflow and `.cache/arya-recovery.json` as the output. Refresh the identity token for that run. Aditya checks the resulting receipt and loan revisions directly in the selected Firestore database, then restores and stops the ordinary instance.

| Workflow | What the console should make visible |
| --- | --- |
| **Allocation** | Hermes retrieves the Facilities cart rule and drafts the 09:15 Annex pickup. Staff claims the synthetic slot. The capacity conflict leads to 09:40 and a 10:40 ready time. The loan appears after the assigned reviewer approves the revised ID. Replaying that decision returns the same receipt. |
| **Coordinated recovery** | A staff closure affects two active loans. The competing adapter booking makes the original approval return 409 `STALE_REVISION` while both loans remain intact. Hermes retrieves the Engineering rule. Engineering confirms 09:30. The complete Event B route is ready at 09:58, and reviewer approval of that revision amends both loans once and preserves the eight chairs. |

Show the operator response and the final reviewer decision as distinct events. Show pending review, stale revisions, and committed loans from their server states. Keep the same `decision_id` for a retry of the same reviewer action. After a stale response, refresh the case and wait for a reviewable revision. [Verified live case and receipt traces](../eval/results/checkpoint5-final-retention-warm-p95.json)

## Latency and integration checks

On the verified 2-vCPU image, five warm runs per workflow yielded **34.5 s allocation p95** and **59.5 s recovery p95**. Our goals are 30 s and 45 s. The API acknowledged intake within 187 ms at p95, recorded first planning progress within 1.083 s, and returned reviewer approval within 390 ms at p95 across the two workflows. The console should show progress while planning is running. Measure actual browser visibility during integration. [Latency evidence](../eval/results/checkpoint5-final-retention-warm-p95.json)

The separate call-reduction image had a partial recovery that failed the showcase verifier before approval. Both original reservations were preserved. The verified image above is the starting point for integration. Remaining shared work includes browser verification, the comparative evaluation, and the final submission evidence. [Current verification and limitations](STATUS.md#ordinary-deployment-at-2-vcpus)
