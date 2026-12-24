# Hosted acceptance and release evidence

Run commands from the reviewed checkout using Bash, Python 3.11 with the API extra, Node 22 and the installed Playwright Chromium. Follow [installation](RELEASE_ACCEPTANCE.md#candidate-verification) and [staging operations](../ops/README.md). Run acceptance only on an authorized isolated target. The probes create spatial audit rows. The worker probes also create job records. Never send credentials to the public viewer.

## Viewer

Use bare origins without a trailing slash. The frontend must be built with `NEXT_PUBLIC_DHARA_API_URL` set to the API origin. Set `DHARA_CORS_ORIGINS` to the exact viewer origin on the server. Keep the public jobs boundary locked. For a protected preview set `DHARA_PREVIEW_STATE` to a private Playwright storage-state file for that origin outside the repository. Keep SSO enabled.

```bash
set -euo pipefail
read -rp "Authorized HTTPS frontend origin: " VIEWER
read -rp "Authorized HTTPS API origin: " ORIGIN
export VIEWER ORIGIN
(cd frontend && node scripts/check-staging.mjs)
```

The suite rejects non-loopback HTTP and unexpected viewer redirects. It tests readiness, allowed CORS, rejection of an untrusted origin, anonymous job denial, invalid geometry, masked points, the Delhi reference polygon, Ask Dhara and JSON exports. At 1440 and 390 px it compares the PH-08 reference points with the API, report and exported measurements. The invalid responses and outage are browser fault injections. [The ARM rehearsal](../ops/drill.sh) also stops the disposable database, checks 503 responses and measures time until readiness returns. Run [the public probe](../ops/probe.sh) only on a public viewer without SSO.

## Processing Centre

Use a separate worker. A bearer token allows processing. Use short-lived dedicated credentials supplied through the worker's private environment. The client sends the token to the configured API and refuses HTTP redirects on the receipt requests. Never change the public profile to run these probes.

For an authorized dry-run server, set `ORIGIN` and `DHARA_RUNNER_TOKEN` in a private shell. Use a new path on the client. Verify again after the operator restarts the same isolated API with its original job volume.

```bash
umask 077
mkdir -p tmp
receipt="tmp/acceptance-$(date -u +%Y%m%dT%H%M%SZ).json"
python scripts/check_job_receipt.py dry-run "$receipt"
# After restarting the isolated service
python scripts/check_job_receipt.py verify "$receipt"
```

A completed dry run records validation results even when live execution is disabled. It cannot establish execution readiness. For a fully local synthetic lifecycle run, use the two commands below. Rebuild without the loopback setting before any standalone release.

```bash
(cd frontend && NEXT_PUBLIC_DHARA_API_URL=http://127.0.0.1:8181 npm run build)
python scripts/check_processing.py
```

For a trusted remote synthetic test workspace, run `python scripts/check_processing.py --fixtures-only` on the isolated worker. This creates two new 32 × 32 fixtures. Use its first printed relative path for the successful case and the second for the deliberately flat failure case. The test viewer must point only at this worker. Use the same private credential in the worker and test shell, with a separate job volume and live execution enabled only on that dedicated worker.

```bash
read -rp "Synthetic viewer origin: " VIEWER
read -rp "Synthetic worker API origin: " ORIGIN
read -rp "Bowl manifest: " DHARA_TEST_MANIFEST
read -rp "Flat manifest: " DHARA_TEST_FAILURE
export VIEWER ORIGIN DHARA_TEST_MANIFEST DHARA_TEST_FAILURE
(cd frontend && DHARA_ISOLATED_WORKER=1 node scripts/check-processing.mjs)
```

The desktop and touch flows perform preflight, dry run, cancellation, resume, failure, reload, authentication and array digest checks. The local harness also compares all eight job receipts across process restart. A separate [worker suite](../tests/test_processing_jobs.py) checks eight contending calls across four managers, forced limits, failed atomic registry publication, damaged checkpoints, termination and reattachment. Limit tests lower the thresholds for a real synthetic worker to avoid exhausting the machine.

## Kolkata worker

**Blocked until WS-B supplies the approved inputs.** Follow the [file and geometry contract](PROCESSING_ACCEPTANCE.md#kolkata-crop-handoff). Require trusted local GDAL sidecars, source window provenance and usable reference coverage. Verify the approved reference against the actual radar geolocation before running. If the crop does not contain the reference, stop and consult WS-B. Do not change the baseline. The worker accepts at most 256 files and 16 MiB of inventoried inputs. Keep 2 GiB of RAM and 2.25 GiB of disk free. The existing worker caps are one CPU thread, 1 GiB worker RSS, 256 MiB workspace and 180 seconds.

From an isolated POSIX checkout with ISCE2, GDAL, Rasterio, MintPy, SNAPHU and the API dependencies installed, place the chips under `tmp/processing-inputs/kolkata/chips` and the corresponding complete stack under `tmp/processing-inputs/kolkata/tops_stack`. The following checks chip digests and the worker's actual complex samples, performs preflight, dry run and one warm three-epoch submission, then validates the LOS artifact digest before and after restart. It uses a private loopback port and a new registry. Never run this sequence on an existing worker.

```bash
set -euo pipefail
umask 077
base=tmp/processing-inputs/kolkata
df -h "$base"
free -h
command -v snaphu
command -v smallbaselineApp.py
python -c 'import isce, rasterio, mintpy, osgeo.gdal'
python scripts/check_prod06_crop.py "$base/chips"
test ! -e "$base/staged.json"
python scripts/register_staged_coreg.py configs/cities/kolkata.yaml "$base/tops_stack" "$base/staged.json" \
  --coreg-manifest docs/evidence/ph08/kolkata/kolkata_prod06_slc_crop_manifest.json
work=$(mktemp -d "$PWD/tmp/kolkata-acceptance.XXXXXXXX")
echo "Keep this private receipt directory $work"
export DHARA_JOBS_ROOT="$work/jobs" ORIGIN=http://127.0.0.1:8174
DHARA_RUNNER_TOKEN=$(python -c 'import secrets; print(secrets.token_hex())')
export DHARA_RUNNER_TOKEN
unset DHARA_DATABASE_URL DHARA_REDIS_URL DHARA_DRY_RUN_ONLY
start_worker() {
  python scripts/run_api_server.py --host 127.0.0.1 --port 8174 >>"$work/server.log" 2>&1 &
  worker=$!
  for attempt in {1..60}; do
    kill -0 "$worker" || return 1
    if curl -fsS --max-time 2 "$ORIGIN/api/v1/health" >/dev/null 2>&1 && test -d "$DHARA_JOBS_ROOT"; then return 0; fi
    sleep 1
  done
  return 1
}
stop_worker() {
  if [[ -n "${worker:-}" ]]; then
    kill -TERM "$worker" 2>/dev/null || true
    wait "$worker" || true
    worker=
  fi
}
trap 'stop_worker; unset DHARA_RUNNER_TOKEN' EXIT
start_worker
python scripts/check_job_receipt.py kolkata "$work/receipt.json"
stop_worker
start_worker
python scripts/check_job_receipt.py verify "$work/receipt.json"
stop_worker
unset DHARA_RUNNER_TOKEN
trap - EXIT
```

If polling is interrupted, use `verify` with the saved receipt and original registry. A first successful poll captures the fingerprint. Only a second matching read after restart establishes persistence. Preserve the original files and inspect failures before resubmitting. Synthetic unwrap checkpoints do not apply to this stack. A successful crop run would establish execution only.

## Evidence archive

Use the PR head commit with all checks green and GitHub CLI access to Actions logs. Generate the package before log expiry. The script refuses mismatched revisions, missing jobs, unsuccessful runs and pre-existing output files. Preserve the archive outside Git. It contains the [19 digest entries](evidence/production/published-sha256.json) verified against the cached processed releases on 23 December, the three-city registry, architecture, deployment and recovery procedures, [demonstration](RELEASE_ACCEPTANCE.md#demonstration), handoff, CI metrics and internal SHA-256 inventory. It excludes credentials, raw logs and raster binaries.

```bash
read -rp "Candidate PR number: " pr
gh pr checks "$pr" --watch
mkdir -p tmp
bundle="tmp/release-$(git rev-parse --short HEAD).zip"
python scripts/package_release_evidence.py "$pr" "$bundle"
python -m zipfile -t "$bundle"
```

## Isolated evidence and limits

- [PR #66 ARM64 run](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51388090108) used an API container capped at 1.5 CPUs and 2 GiB. Four clients made 336 HTTPS point and polygon requests in seven waves spaced by 32-second pauses. Active throughput was 123.74 requests/s and elapsed throughput was 1.71 requests/s over 197.03 s. p50/p95/p99 were 31.64/41.13/146.87 ms. The API used 2.52 CPU seconds. RSS rose from 126,910,464 to 175,763,456 bytes and the highest sampled RSS was 175,771,648 bytes. The new sampler includes all samples in the peak. Database restart to readiness took 1,223 ms.
- PostGIS registered 288 unique misses. All 48 repeated responses matched with no new inserts. A separate cache test verified FIFO eviction at 256 entries. The capped ARM runner measures a bounded scenario, not long-term production capacity or total host consumption. No sustained bottleneck justified a performance change.
- [Recovery](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51388082076) exercised previous-image rollback. Stale backups and interrupted dumps were also tested in the ARM drill. [Regression](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51388082391) includes the existing report, comparison, bilingual Ask Dhara and mask tests. The [three-city evidence](PROD05_MULTICITY.md#published-product-acceptance) distinguishes reference-relative LOS from vertical displacement and native pixels from historical blocks.
- Delhi remains Grade B. Ahmedabad and Kolkata retain Grade C, B1 peak failures and no independent WS-C review. Hosted acceptance needs an authorized host, DNS, protected Preview access, off-host backup and alert verification. The production owner must approve cutover separately.
