# PROD-06 · Processing Centre acceptance

## Boundary and reproduction

Use the CPU environment with the project installed editable and the API extra. Add the geo extra for optional GeoTIFF sidecars. The app continues to call the single shared MOD-07 runner. Use one trusted workstation and a local jobs volume, not a distributed queue. A submission reserves the sole slot while spawning. A busy worker returns HTTP 409. There is no separate waiting queue to cancel. A completed dry run records the preflight response only. Check `ready` before execution.

1. Run `python scripts/prepare_cpu_fixture.py` from the repository root for the deterministic synthetic example. The script refuses to overwrite a changed cube.
2. Set a high-entropy `DHARA_RUNNER_TOKEN` in the API process environment via your secret manager. Run `python scripts/run_api_server.py` on loopback. Set `DHARA_CORS_ORIGINS` to the exact viewer origin. Keep `DHARA_DRY_RUN_ONLY=1` on a restricted host.
3. Build the viewer with `NEXT_PUBLIC_DHARA_API_URL=http://127.0.0.1:8000` for that local server. On /processing select Synthetic bowl, enter the token, run preflight and submit a dry run. Uncheck dry run for live CPU execution. Refresh history after re-entering the token on reload. A standalone build without the URL retains the CLI planner. The separate CLI can do acquisition for real plans. The job API cannot.
4. For automated verification use `python -m pytest tests/test_processing_jobs.py tests/test_api_service.py`. For the browser drill use an isolated production build in frontend with `NEXT_PUBLIC_DHARA_API_URL=http://127.0.0.1:8181` and installed Playwright Chromium. From the repo root run `python scripts/check_processing.py`. Leave ports 8181 and 3161 free. The drill generates an ephemeral secret and private fixtures, runs both processes locally, then removes only its temporary workspace.

The API accepts server-owned YAML identifiers, supported numeric overrides and a repository-relative manifest under `tmp/processing-inputs/`. Keep this directory administrator-owned and immutable during execution. Each declared artifact must have a matching SHA-256. Use 3–12 epochs, at most 256 files and 16 MiB declared inputs. Synthetic grids are limited to 128 per dimension. Offline staged coregistered inputs additionally need the POSIX scientific stack. Arbitrary acquisition plans are ineligible. Requests may pin `expected_config_hash` and `expected_input_sha256` from preflight. The viewer pins both for live jobs.

Require at least 2 GiB free RAM and 2.25 GiB free workspace disk. Numeric libraries use one thread. The watchdog samples the worker tree roughly every 200 ms and stops it above 1 GiB RSS, 256 MiB workspace, 180 seconds or below the 2 GiB disk reserve. These are sampled safeguards. Use host quotas for hard isolation. Stage wall/CPU sums exclude nested stages and interpreter startup. Worker RSS samples and final workspace bytes have different scopes from stage peaks.

## Recovery

Use the default `tmp/api_jobs` volume or set `DHARA_JOBS_ROOT` to an isolated writable directory. Quiesce submissions and let jobs finish before backing up the complete volume, original offline inputs, config files and code revision. Preserve restricted permissions. Restore into a separate directory, verify backup digests and use the original config and input paths. Point a fresh API at this copy and verify history and authenticated artifact digests before switching. See [deployment procedures](DEPLOYMENT_AND_API.md) for the existing hosted profile. An invalid registry fails closed. Never replace a live registry with an empty file.

The manager rechecks PID, process creation time and job directory before reattaching. Interrupted work without a verified final result fails. A pre-compute cancellation can restart input verification. A saved synthetic MOD-05 stack can resume at MOD-06 after input verification, network reconstruction and checkpoint validation. Each parent has at most one successor. No automatic restart of expensive real processing is permitted. Keep original and successor directories together.

## Measured local evidence

The existing synthetic deformation bowl uses seed 123, ten 32 × 32 complex epochs and a 72-day network limit. This is real CPU work on synthetic data, with no satellite observation or accuracy claim. Completed Delhi products cannot substitute for an input stack.

- Job `job_1011b22b0f6b4670b4529316d2546573` ran from 13:57:10 to 13:57:12 UTC on 2026-12-19 (timestamps rounded to seconds). Run `synthetic_CPU_FIXTURE_813900617641_510bdcb2e50e` produced seven deformation artifacts including four optional GeoTIFFs and 1,024 valid LOS pixels in mm/yr.
- Manifest SHA-256 `f806cf61728f62c1e6f6d1de7329205e7ccc2e4a19880fc1264ca4831bcdfcd7`. Configuration SHA-256 `8139006176419abfac6d8974a2b0027aefd0781881138b61ea2c6e6aed53ce04`. Output NPZ SHA-256 `9e67bb05c312407da976aedbb9836521789956ce5ae952ad934f8e34282865b7`. These identify this particular run.
- Cold stages measured 0.263102 s wall, 0.296875 s CPU and 127,942,656 bytes peak RSS. Final job files occupied 246,936 bytes. The isolated zero-signal negative control `job_cb90912903d945d5a9452d3a0875e16d` failed during interferometry.
- Chromium at 1440 and 390 px verified the downloads for resumed jobs `job_e055fe939eb84078b3fa0f91745f2c75` and `job_241da0255ee9409fabf7d0ab77779e72`. A fresh Uvicorn process returned all eight unchanged browser records. The separate Python checkpoint test enlarges the synthetic grid to 96 × 96 to interrupt inversion and verifies that resumption skips interferometry.

## Acceptance index

| Checks | Evidence and scope |
| --- | --- |
| 1–5 | `test_offline_gate` covers validation, hashes, no acquisition, disk and simulated CPU/RAM shortages. |
| 6–10 | API service tests and `test_real_api_outputs_and_failure` cover authorization, dry run, real CPU computation, digests and ledger fields. |
| 11–16 | Manager duplicate test uses a fake process. Real workers cover concurrent managers, cancellation and controlled failure. A separate child-tree test checks cleanup. A zero-exit negative control proves missing outputs cannot pass. |
| 17–23 | `test_resume_actual_unwrap_and_restore_history`, `test_concurrency_and_interruption`, corruption tests and browser server restart cover changed inputs, tampering, duplicate resume, killed workers and isolated volume restore. |
| 24–26 | Invalid IDs, strict request model, confined paths, fixed argument vector, token-free registry and browser storage checks. |
| 27–33 | `frontend/scripts/check-processing.mjs` exercises authenticated local execution, automatic progress, keyboard preflight, cancellation, resume, failure, reauthentication and download verification on desktop and mobile. |
| 34–38 | Standalone workflows, accessibility and responsive Playwright suites, CPU pytest, Ruff, ESLint, TypeScript, Prettier and both Next build modes. |
| 39–40 | PR checks cover ARM64 dry-only staging, isolated container execution with networking disabled, recovery, rollback and Vercel preview. Check the exact revision's CI status separately. |

Satellite-mode acceptance requires a verified small offline coregistered stack and matching Linux tools from the scientific owner. Permanent hosted execution requires an authorized worker host. Neither is established by this drill.

## Kolkata crop handoff

Use the [offline execution and restart commands](HOSTED_ACCEPTANCE.md#kolkata-worker) after the handoff. The approved TIFFs must match the complex samples the worker reads from the registered stack.

The [receipt](evidence/ph08/kolkata/kolkata_prod06_slc_crop_manifest.json) declares three 128 × 128 chips at source window (100, 100) for 2, 14 and 26 January 2021. The dates match Kolkata's published inventory and the declared sizes total 394,218 bytes. The public release lacks those complex inputs. See the [WS-B request](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7996656016) and [geometry requirements](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7996770270).

1. On an authorized POSIX host check the approved chips. The checker verifies sizes and SHA-256 before reading single-band complex64 TIFFs, matching grids and finite nonzero common support. Retain source run and crop origin evidence from WS-B. Matching grids alone cannot establish radar geolocation.
2. Obtain the small matching topsStack tree from WS-B. Check `merged/SLC/YYYYMMDD/YYYYMMDD.slc.full` and XML, `merged/geom_reference/{lat,lon,hgt,los}.rdr.full` and XML, GDAL sidecars, `reference/IW*.xml` and baseline metadata. Verify usable reference coverage, SNAPHU, ISCE support and MintPy. Never relabel TIFFs as ISCE binaries or infer radar geometry from a B0 output.
3. Register the stack with the existing tool using only the receipt’s epoch metadata. Keep the output manifest outside the stack. Check inventory digests before preflight.

```bash
base=tmp/processing-inputs/kolkata
python scripts/check_prod06_crop.py "$base/chips"
python scripts/register_staged_coreg.py configs/cities/kolkata.yaml "$base/tops_stack" "$base/staged.json" --coreg-manifest docs/evidence/ph08/kolkata/kolkata_prod06_slc_crop_manifest.json
```

4. In the authenticated Processing Centre choose Kolkata, baseline_b0, warm cache and `tmp/processing-inputs/kolkata/staged.json`. Run preflight and dry run before bounded execution. Preserve the receipt, telemetry, output digests and restart evidence. Never use a synthetic checkpoint for satellite inputs.

The 2026-12-23 loopback drill rejected missing Kolkata inputs on desktop and mobile. The real MOD-07 CPU execution, cancellation, resume, failure and artifact downloads used the synthetic bowl only. Resumed jobs `job_9e80858f440340528294d68c88527fb9` and `job_466a5eb8186d47458465099a2559e842` each produced 1,024 valid synthetic pixels. Both array downloads passed SHA-256 checks. All eight receipts survived API restart. Satellite-mode execution remains unverified.
