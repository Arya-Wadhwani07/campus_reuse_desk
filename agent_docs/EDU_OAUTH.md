# USC Edu OAuth on Cloud Run

The capstone instance is `campus-reuse-desk` in `project-1-511601`, `us-west1`. The dedicated runtime identity has Secret Accessor on `campus-reuse-desk-edu-oauth`. Cloud Run mounts a numbered secret version under `/var/run/capstone-edu`. On each boot, Hermes imports the dedicated Codex CLI grant into its private native store using [the startup script](../deploy/hermes/start_with_edu.sh). The application starts after import. An unreadable, malformed or expired grant causes startup to fail with a short error message.

The planner uses the imported grant in read-only mode. A capstone operator renews the grant through the approved USC browser login and publishes a new secret version. Use a numbered version so the active credential changes when the operator explicitly updates the instance. The secret version survives a stop, restart and image replacement when the mount and startup command are retained.

## Set or renew the capstone login

1. Use the Codex CLI browser login on the operator's computer with the dedicated `CODEX_HOME` at `%LOCALAPPDATA%\CampusReuseDesk\cloud-codex` and file-based credential storage. Sign in to USC ChatGPT Edu. Use the normal browser flow because the Edu workspace disables device-code authentication.
2. From the Google Cloud SDK Shell, publish the file directly to the existing secret. Use the version number Google Cloud reports.

   ```bat
   gcloud secrets versions add campus-reuse-desk-edu-oauth --project=project-1-511601 --data-file="%LOCALAPPDATA%\CampusReuseDesk\cloud-codex\auth.json"
   ```

3. Update the capstone mount to the new version. Replace `VERSION` with the number from the previous step. The update restarts a running instance. Start the instance if it is stopped.

   ```bat
   gcloud beta run instances update campus-reuse-desk --project=project-1-511601 --region=us-west1 --update-secrets=/var/run/capstone-edu/auth.json=campus-reuse-desk-edu-oauth:VERSION
   ```

4. Confirm the boot log includes `CAPSTONE_EDU_AUTH_RESTORED`. Run [the single-tool smoke check](../scripts/check_edu_oauth.sh) through the instance's authenticated SSH session. It confirms one scoped Facilities lookup, the expected tool-derived values, and nonzero model usage. To test durability, stop the instance, start it again, and repeat the check. Use separate session IDs for the two checks.

If the first start immediately after stopping reports `Instance stopped`, check the instance condition and retry the start after the stop has settled.

Keep the grant file outside the repository. The CLI reads it directly from disk, and the probe records only the model, tool name, session ID, and usage. Renew before expiry or after revocation. A boot check confirms restoration and current access. Testing renewal requires publishing and verifying a new version.

## Restore the startup command on a replacement

The current instance uses the existing health-check image with the checked-in startup script supplied as its command. Preserve the mount and command when deploying the full backend. If a replacement needs these settings, run this from the repo root in PowerShell and set `$version` to the selected Secret Manager version. The flags file contains only the startup script.

```powershell
$version = '1'
$bootstrap = (Get-Content -LiteralPath deploy/hermes/start_with_edu.sh -Raw).Replace("`r`n", "`n")
$flags = @{ '--command' = '/bin/sh'; '--args' = ('^~^-ec~' + $bootstrap) }
$flagFile = Join-Path (New-Item -ItemType Directory -Path .cache -Force).FullName 'edu-start-flags.json'
[IO.File]::WriteAllText($flagFile, ($flags | ConvertTo-Json))
gcloud beta run instances update campus-reuse-desk --project=project-1-511601 --region=us-west1 "--flags-file=$flagFile" "--update-secrets=/var/run/capstone-edu/auth.json=campus-reuse-desk-edu-oauth:$version"
```
