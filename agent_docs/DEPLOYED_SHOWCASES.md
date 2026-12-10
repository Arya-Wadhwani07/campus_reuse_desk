# Run the deployed showcases

The capstone Cloud Run Instance in `project-1-511601`, `us-west1` runs the integrated console and backend image by digest. It uses the [verified Edu OAuth startup and mount](EDU_OAUTH.md), its dedicated runtime service account, and Cloud Run IAM at ingress. We verified the integrated browser workflows in `campus-reuse-eval-cp8-loan` and `campus-reuse-eval-cp8-recovery`. The runtime account has conditional IAM access for each exact database name. Fixture writes require an explicitly enabled scenario clock, a named evaluation database, and the assigned staff role.

## Ordinary deployment

For the authenticated console, open `/console/cases` through Cloud Run's private ingress. An authorized operator can run the Cloud SDK instance proxy and sign in with a current application grant in the browser. Keep that grant private. The proxy supplies Cloud IAM authentication independently of the application's browser session.

```powershell
gcloud beta run instances proxy campus-reuse-desk --project=project-1-511601 --region=us-west1 --port=8080
```

Before a browser session, verify that the instance serves the console sign-in page as well as `/health`. During Checkpoint 8 a stopped-image update reported the desired digest before the new console route answered. Replacing the image while running and checking the sign-in page verified the active runtime. [Cloud Run instance proxy](https://docs.cloud.google.com/sdk/gcloud/reference/beta/run/instances/proxy)

`campus-reuse-desk` uses 2 vCPUs, 1 GiB of memory, the bundled policy, and the `campus-reuse-eval-ordinary` Firestore database. Keep the private ingress, runtime service account, and USC Edu OAuth mount when updating the instance. Use the image digest in the latest verified deployment evidence. [Deployment evidence](../eval/results/checkpoint8-cloud-console.json) · [Cloud Run CPU configuration](https://docs.cloud.google.com/run/docs/configuring/instances/cpu)

Run the following from the repository in PowerShell when restoring the ordinary deployment after a fixture run.

```powershell
$capstoneProof = Get-Content 'eval/results/checkpoint8-cloud-console.json' -Raw | ConvertFrom-Json
$capstoneImage = $capstoneProof.deployment.final_image
gcloud beta run instances update campus-reuse-desk --project=project-1-511601 --region=us-west1 --cpu=2 --memory=1Gi "--image=$capstoneImage" --update-env-vars=CAPSTONE_FIRESTORE_DATABASE=campus-reuse-eval-ordinary --remove-env-vars=CAPSTONE_DEMO_START,CAPSTONE_POLICY_PATH
```

Wait for the active digest and resource limits to match. Verify authenticated health and that the staff session exposes no fixture actions. Read an existing case through the authenticated API and compare its committed revision and loan with Firestore. Stop the instance between sessions after the checks. A restart uses the configured 2 vCPUs and ordinary database.

```powershell
gcloud beta run instances stop campus-reuse-desk --project=project-1-511601 --region=us-west1
```

## Set up a run

1. Set `CAPSTONE_API_ENABLED=true`, `CAPSTONE_DEMO_START=2026-12-09T07:20:00-08:00`, and `CAPSTONE_FIRESTORE_DATABASE` to the selected fresh evaluation database. Configure the project and role grants as described in [Local backend](LOCAL_BACKEND.md#run-the-http-process). Use `campus-reviewer`, `campus-staff`, and `operator-engineering` scoped to `engineering-av` for the walkthrough. Issue separate requester, other requester, and other operator grants. Supply only the SHA-256 digests to Cloud Run.
2. Wait for the deployed container to serve `GET /api/v1/session` with a Cloud Run identity and expect `401 SESSION_REQUIRED` before sending an application grant. A successful health response alone can come from an earlier image during rollout. Keep the existing OAuth mount and boot command when updating the image.
3. From the repo root, pass the verifier a private JSON file of short-lived application grant values under `requester`, `other`, `staff`, `reviewer`, `operator`, and `wrong_operator`. Use an operator-authorized terminal and keep this file out of Git and build output. The verifier sends the Cloud Run identity in `X-Serverless-Authorization` and the application role grant in `Authorization`. [Cloud Run authentication headers](https://docs.cloud.google.com/run/docs/authenticating/service-to-service#acquire_and_configure_the_id_token)

   ```powershell
   $endpoint = 'https://campus-reuse-desk-99344028053.us-west1.run.app'
   $grantFile = Read-Host 'Path to the private application test grants JSON'
   New-Item -ItemType Directory -Path .cache -Force | Out-Null
   $env:CAPSTONE_RUN_ID_TOKEN = (gcloud auth print-identity-token).Trim()
   try {
       uv run --locked python scripts/verify_deployed_showcase.py allocation --url $endpoint --grants "$grantFile" --output .cache/allocation-proof.json
   } finally {
       Remove-Item Env:CAPSTONE_RUN_ID_TOKEN -ErrorAction SilentlyContinue
   }
   ```

4. After allocation completes, switch the same instance to the separate recovery database. Wait for the update to finish, obtain a fresh Cloud Run identity token, and run the same command with `recovery` as the workflow. The verifier seeds each selected fixture through the staff route and exercises retrieval, a conflict, human decisions, and the persisted commit receipt. Keep completed databases for evidence. Use an empty evaluation database for a new replay.

## Ordinary intake and pending-review durability

The [ordinary verifier](../scripts/verify_deployed_ordinary.py) used `campus-reuse-eval-ordinary` and the catalog's December 9 schedule. The original run started with the validated `campus-v1` catalog and policy and zero reservations. The current database contains its verified recovery and booking records. Use those records for a read-only ordinary smoke check. A fresh durability replay needs fresh evaluation data and its own verifier configuration. Enable the normal API, remove `CAPSTONE_DEMO_START`, and use the same Cloud Run identity and scoped application credentials as above. Supply a short-lived Google Cloud access token for the verifier's independent Firestore reads in `CAPSTONE_ORDINARY_FIRESTORE_TOKEN`.

Run `start` with a private grants file and a proof path under `.cache`. The verifier submits and approves the dated loan, reports unavailability against the allocated equipment, and records the exact recovery revision waiting for approval. After a complete stop and start, run `after_stop_start` with the same proof path. Deploy a distinct image digest against the same Firestore database and run `after_redeploy`. Both comparisons check the proposal, case timeline, original review decision, reservation, and holds. Run `approve` to accept the original pending revision, replay the decision, and compare the amended reservation and its replacement hold with Firestore.

## Deployed guardrail checks

The [guardrail verifier](../scripts/verify_deployed_guardrails.py) uses `campus-reuse-eval-guardrails` for requester and inventory cases and `campus-reuse-eval-guardrails-policy` for the alternate policy. The archived run uses the catalog's December 9 schedule with the normal API clock. For a later replay, use a future catalog window and adjust the verifier's dated request to match.

Prepare the policy variant with `prepare-policy --output <path>`. Use an isolated image that adds the generated file and points `CAPSTONE_POLICY_PATH` at it. Seed the empty databases with the corresponding corpus using `seed --surface <surface>`. For the policy database, also pass `--policy <path>`. Leave showcase controls disabled. Provide a short-lived Firestore access token in `CAPSTONE_GUARDRAILS_FIRESTORE_TOKEN` and use the same Cloud Run identity and private role grants as the ordinary checks.

Run `run --surface <requester|inventory|policy> --url <url> --grants <private-file> --output <proof-file>` separately for each surface. Wait for the active image digest and database configuration before sending requests. In Cloud Logging, match `planning_context_prepared`, `stock_projected`, `retrieval_completed`, `model_turn_completed`, and `proposal_ready` to the exact case and run IDs. The policy case should also show `review_recorded` and `approval_blocked` for the stale approval control. In Cloud Monitoring, verify request and latency samples and one positive blocked-approval point in that same window. Restore the ordinary database and bundled corpus after the checks. [Actual inputs, traces, and monitoring samples](../eval/injection/checkpoint5-deployed-guardrails.json)

## Warm planning benchmark

Use the [timing verifier](../scripts/measure_deployed_planning.py) with a fresh, empty `campus-reuse-eval-p95*` database for each sample and the fixture clock from the deployed setup. Grant the capstone runtime access only to the selected evaluation databases. Keep the image digest, vCPU, memory, and model fixed throughout a sample set. Alternate allocation and recovery so both see the provider over the same test window.

Once the rollout serves the selected database, provide the Cloud Run identity and private role grants from the regular setup. Also provide a short-lived Firestore access token in `CAPSTONE_WARM_FIRESTORE_TOKEN` for the verifier's independent receipts and reservation reads.

```powershell
.venv/Scripts/python.exe scripts/measure_deployed_planning.py allocation --url $endpoint --database campus-reuse-eval-p95a01 --grants .cache/checkpoint5-role-tokens.json --output .cache/allocation-warm.json
```

The verifier primes the authenticated API and seeds the fixture before waiting out 45 seconds from the first healthy response. It runs the same showcase assertions and checks the committed revision and receipt in Firestore. Record the deployment generation before and after each sample. Sum queue time and Hermes session duration across each case's planning segments. Keep operator waits, reviewer waits, fixture pauses, rollout time, and warm-up outside that sum. The verifier logs HTTP round trips for intake and reviewer actions and calculates the time until the backend records its first planning event. Use the console separately to measure when that progress becomes visible to a person. Report every sample and use nearest rank for observed p95. Return to the [ordinary deployment](#ordinary-deployment) after the run.

When comparing latency changes, pin the image and vCPU allocation separately. Match the `hermes_setup_timing` Cloud Logging entries to the case and run IDs in the trace. Negative readiness offsets indicate that the runner finished imports before the planning session started. These setup spans can overlap. Use the observed session duration for the end-to-end total.
