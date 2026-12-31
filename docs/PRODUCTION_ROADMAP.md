# Dhara-Drishti production roadmap

**Proposed · 18 December 2026 · Reviewed against [`116448b`](https://github.com/YashMishra9/Dhara--Drishti/commit/116448b)**

The first public workflow should let a visitor find a monitored location, understand the measured movement and its uncertainty, and share a reproducible result. A researcher should be able to trace the result back to its inputs and run configuration.

This proposal leaves the [research milestones](DOC04_IMPLEMENTATION_PLAN.md), [confirmed decisions](DECISION_LOG.md) and [team assignments](TEAM_AND_TASKS.md) unchanged. Use [Project Status](PROJECT_STATUS.md) for completed work. Check the [implementation tracker](REPORT_IMPLEMENTATION_TRACKER.md) before starting a task to avoid rebuilding existing features.

## Start with the evidence

| Area | Available evidence | What the product should show |
| --- | --- | --- |
| Southwest Delhi NCR | 61 dates and 230 pairs in the 2021–2022 B0 study. Grade B multi-proxy validation with no overlapping GNSS record. | Show the measured footprint, period, reference, uncertainty and mask. Distinguish a pixel, a grid summary and a regional time series. |
| Ahmedabad | Released 58-date B0, track 34 descending. | Grade C, failed B1 peak check, no independent WS-C review. |
| Kolkata | Released 61-date B0, track 12 ascending. | Grade C, failed B1 peak check, no independent WS-C review. Keep the external COMET-LiCSAR check separate. |
| Optimisation | [PH-07](PH07_ACCEPTANCE.md) recorded zero passes among nine D3 candidates. B0 remains the accepted configuration. | Pair every cost comparison with coverage, quality metrics and the locked gate verdict. Identify early stops and single-pair benchmarks. |

Use line-of-sight (LOS) velocity in mm/yr and cumulative displacement in mm. Explain the sign convention, reference and observation dates. Preserve NoData. Coherence measures signal consistency. Agreement with B0 measures baseline preservation. Neither establishes ground-truth accuracy. Follow the [evaluation protocol](EVALUATION_PROTOCOL.md) and the exclusions in the implementation tracker, including synthetic public overlays, unsupported risk scores, threshold alerts and real-time claims.

## Delivery order and acceptance checks

The estimates below are rough planning ranges in working days for parallel team development. They exclude external data access and scientific processing. Use the checks to decide when a feature is ready.

| Order | Work | Estimate | Acceptance evidence |
| --- | --- | --- | --- |
| 1 | Repair release checks | 1–2 days | Windows and Linux CI succeed. Every published download matches its manifest. |
| 2 | Improve navigation and the dashboard | 3–5 days | A visitor reaches a verified result from the home screen on desktop, mobile and keyboard alone. |
| 3 | Connect the data service | 5–7 days | The same archived run produces consistent values through the API, map and exports. The static demo still works independently. |
| 4 | Extend spatial analysis | 4–6 days | Point, polygon, partial coverage and empty selections agree with known fixture results. Shared views reopen correctly. |
| 5 | Add a processing centre | 4–6 days | An authorised user can validate, run and inspect a small CPU job. Failed, cancelled and resumed jobs preserve provenance. |
| 6 | Extend Ask Dhara and reports | 3–5 days | Answers and exports cite the same underlying data. Missing observations produce a clear explanation. |
| 7 | Prepare deployment | 4–7 days | A clean installation passes browser and API checks. The team demonstrates recovery, rollback and a backup restore. |

### 1. Repair release checks first

- [x] Resolve the Ruff formatting failure in [tests/test_config.py](../tests/test_config.py#L217) from [CI run 49581449994](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/49581449994). Verified `ruff check` and `ruff format --check` pass (`87a472c`), preserving the locked configuration hash assertion.
- [x] Standardise output line endings in the [export generator](../frontend/scripts/generate_phase3_deliverables.py) and [.gitattributes](../.gitattributes) so CSVs (`lineterminator="\n"`), copied YAML configs, JSON endpoints, and `SHA256SUMS_deliverables.txt` use strict LF bytes on both Windows and Linux.
- [x] Regenerated checksums and byte counts in `deliverables_manifest.json`, `/api/v1/collections/delhi-ncr-b0.json`, and `SHA256SUMS_deliverables.txt`, and added [tests/test_deliverables_integrity.py](../tests/test_deliverables_integrity.py) + Linux `sha256sum -c` CI verification.
- [x] Extended [CI](../.github/workflows/python-tests.yml) with a clean `frontend` job running `npm ci`, `.prod03` release verification, `npm run lint`, `npm run typecheck`, `npm run format:check`, `npm run build`, and all `32` Playwright tests (`accessibility`, `evidence`, `map-lab`, `responsive`, `spatial`, `workflows`).

### 2. Put the map first

- [x] Home `/` (`frontend/src/app/page.tsx`) opens with a Delhi NCR locality/coordinate quick search forwarding to `/deformation?q=...`, makes **Explore map** the primary action beside Dashboard/Methodology, and embeds the verified LOS color scale + study limits upfront before visitors interpret rates.
- [x] Navigation (`topnav.tsx`) exposes Dashboard, Movement map, City comparison (`/compare`), Interferometry, Experiments, Processing (`/processing`), Data catalogue (`/data`), Settings & saved (`/settings`), and Methodology inside a collapsible sidebar & mobile drawer.
- [x] Basic and Advanced views remain synchronized across every route while preserving units, dates, uncertainty, LOS caveats, and `<details>` **chart text alternatives** across `ExperimentCharts`, `AreaInspectorPanel`, and `History`, alongside `@media (prefers-reduced-motion: reduce)`, `:focus-visible` rings, light/dark themes, and 7-width (`360px`–`1920px`) Axe WCAG AA checks (`39` Playwright tests passing).

### 3. Connect the existing application to verified data

Implemented the Python backend service (`src/dhara_drishti/api/`: [`service.py`](../src/dhara_drishti/api/service.py), [`geometry.py`](../src/dhara_drishti/api/geometry.py), [`reports.py`](../src/dhara_drishti/api/reports.py), [`storage.py`](../src/dhara_drishti/api/storage.py), [`app.py`](../src/dhara_drishti/api/app.py), [`scripts/run_api_server.py`](../scripts/run_api_server.py)) behind the extended [Next.js data client](../frontend/src/lib/data/client.ts) (`NEXT_PUBLIC_DHARA_API_URL`, wired into `/deformation`, `/processing`, `/settings`, and PDF/HTML brief export), while keeping the [static catalogue](../frontend/public/api/v1/catalog.json) fully usable standalone on Vercel without a database. Optional PostgreSQL/PostGIS spatial audit persistence (`PostgresSpatialAuditStore`) and Redis area caching (`RedisAreaCache`) are packaged under `[db]` extras and the Docker Compose `db` profile.

| Implemented routes under `/api/v1` | Verified behaviour |
| --- | --- |
| `GET /cities`, `GET /cities/{city}/summary` | Return actual coverage, observation window, product type, validation grade and availability (`404` on unknown city). |
| `GET /deformation`, `GET /timeseries`, `GET /hotspots` | Return only supported measurements with units, geometry, resolution, reference and source run (`422` on deferred cities). |
| `POST /area-analysis`, `POST /reports` | Validate WGS84 geometry and topology (`422` on invalid/crs rings), compute pixel-is-area UTM 43N / ~700 m fallback stats without zero-filling missing data, and generate matching `json`/`markdown`/`html`/`csv` reports. |
| `GET /experiments` | Return measured cost, quality metrics, scope and gate outcome together (`0/9` D3 pass). |
| `POST /jobs`, `GET /jobs/{id}` | Bearer-gated `MOD-07` preflight/execution/cancel/resume (`403` when unauthenticated/unconfigured), duplicate-submission locks (`409`) and `stage_events.jsonl` telemetry. |
| `GET /health` | Report service availability, tile index readiness and indexed cities without credentials or private host paths. |
| `GET /ready` | Return 200 when the native index and configured spatial audit sink are ready, or 503 when unavailable. |

**PROD-04 verification** — [Isolated HTTPS deployment](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129464) passed API, live map and export parity plus persistent audit and job checks. Standalone Chromium tests passed. Public API integration requires host and Preview access.

See [API, Security & Deployment Runbook](DEPLOYMENT_AND_API.md) for schemas, examples, error codes and operations.

### 4. Extend spatial analysis and city coverage

- [x] PROD-05 release registration, isolated measurements, timelines and evidence exports verified with [synthetic city grids](PROD05_MULTICITY.md) and the Delhi pilot.
- [x] Verify [published city products](PROD05_MULTICITY.md#published-product-acceptance) against manifests, native grids, exports and FastAPI. DEC-24 and DEC-25 record maintainer sign-off only.

**PROD-03 · Advanced interactive mapping** is implemented for the released Delhi B0 products in [PR #53](https://github.com/YashMishra9/Dhara--Drishti/pull/53). The [verification record](PROD03_MAPPING.md) covers measured pixel sampling, block histories, regional statistics, hotspot rules, exports and provider limits. PROD-05 extends the native viewer to Ahmedabad and Kolkata. This label refers to the mapping work package, separate from the proposed data service in section 3.

- [x] `PROD-03` + [`/compare`](../frontend/src/app/compare/page.tsx) implement locality/coordinate search (`?q=...`), point/polygon/distance measurement, district & municipal ward selection, CGWB well context popups, `REC-6.2` offline-capable OpenStreetMap rail/metro perimeter screening + `Open-Meteo/ERA5` `2021–2022` rainfall context (`delhi_infra_proximity.geojson`, `delhi_monsoon_hydromet.json`), side-by-side Delhi locality comparison tables (up to 6 areas + CSV download), valid-pixel coverage fractions, opacity sliders, shareable bookmark links, GeoJSON/CSV/HTML/PDF exports, and separate evidence for each released city.
- The [PH-08 handover](PH08_HANDOVER.md) has progressed to publication for Ahmedabad and Kolkata. Any additional cities require separate verified inputs and references.

### 5. Give researchers a processing centre

**PROD-06** · [Bounded synthetic CPU acceptance](PROCESSING_ACCEPTANCE.md) covers local execution and recovery. A real satellite stack and a permanently hosted worker remain unverified. Public deployments retain the dry-only or locked boundary.

Implemented [`/processing`](../frontend/src/app/processing/page.tsx) and token-guarded [`ProcessingJobManager`](../src/dhara_drishti/api/jobs.py) delegating exclusively through the shared `MOD-01`/`MOD-07` [`run_pipeline.py`](../scripts/run_pipeline.py) contract:

1. Pre-flight validates city, experiment, overrides, `config_hash`, input manifest, CPU/RAM and disk floor without mutating disk (`POST /api/v1/jobs/preflight`).
2. Authorised Bearer callers can run dry-runs or background CPU jobs with `idempotency_key` and active-hash conflict checks (`409`); public viewers stay strictly read-only (`403`).
3. Polls `stage_events.jsonl` and `run_summary.json` for completed stages, elapsed wall time, CPU seconds, peak RSS/disk, cache state (`cold` vs `warm_coreg`) and `transfer_repackaging_separated`.
4. Supports safe subprocess cancellation (`POST /api/v1/jobs/{id}/cancel`) and verified synthetic unwrap or pre-compute resumption (`POST /api/v1/jobs/{id}/resume`), retaining failures cleanly while keeping credentials and raw satellite files out of Git.

### 6. Connect Ask Dhara and reports to the selected area

**PROD-07 / PROD-08** — [Verification record](ASSISTANCE_AND_REPORTS.md). Local and standalone checks cover evidence-based English/Hindi assistance, context-only X1/X2 evidence, native versus historical sampling, downloadable selection briefs and missing observations. PROD-07 also supports multi-turn retrieval, local point queries and streamed replies. The 170-case regression set and constrained provider mocks are documented in the verification record. Live provider acceptance remains open. Production API connectivity depends on the separate hosted deployment.


Implemented across [`grounded-responder.ts`](../frontend/src/lib/chat/grounded-responder.ts), [`bilingual-citations.ts`](../frontend/src/lib/chat/bilingual-citations.ts), [`ask-dhara-widget.tsx`](../frontend/src/components/chat/ask-dhara-widget.tsx), and [`analysis-report.tsx`](../frontend/src/components/deformation/analysis-report.tsx):

- [x] Added an interactive **EN | हिं** language toggle and key-free Hindi responder (`verified-kb` + optional Gemini/OpenAI prompts), multi-area side-by-side comparison summaries, read-only workflow navigation help, and automatic **Dataset · Dates · Aggregation** citations on numerical answers.
- [x] Extended `/deformation` exports with deterministic client-side & FastAPI **Selection PDF Briefs (`dhara-selection-brief.pdf` / `POST /api/v1/reports` `format="pdf"`)** alongside **HTML Briefs (`dhara-selection-brief.html`)** and `/settings` device-local **Saved Locations Watch-List** (dataset-version tracking without push alerts, respecting `AVOID-3`).

### 7. Prepare a public release

- [x] Defined public viewer vs authorised researcher/admin permissions (`DHARA_RUNNER_TOKEN`, fails closed `403`, memory-only UI token), input/GeoJSON limits, security headers, CORS allowlist, trusted `--proxy-headers`, and IP rate limiting (`20/min` chat, `120/min` API) in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md).
- [x] Added unit, FastAPI HTTP contract, PostGIS/Redis adapter, `REC-3.6` pruning, deliverables integrity and `39` Playwright tests covering search, inspect, share, HTML/PDF briefs, `/compare`, `/settings`, `/processing`, Hindi Ask Dhara + citations, provider failure recovery, masked data and job cancel/resume ([test_api_service.py](../tests/test_api_service.py), [test_scratch_pruning.py](../tests/test_scratch_pruning.py), [test_deliverables_integrity.py](../tests/test_deliverables_integrity.py), `frontend/tests/`).
- [x] Measured production route load & interactive map initialization timings across all 10 routes under desktop (`1440×900`) and `4×` CPU-throttled mobile (`390×844`) Chromium emulation via [`benchmark_perf.mjs`](../frontend/scripts/benchmark_perf.mjs) (recorded in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md#6-measured-page--map-performance-baseline-frontendscriptsbenchmark_perfmjs); separate physical cellular handset lab trace remains optional post-release).
- [x] Documented service/resource monitoring, container deployment ([Dockerfile.api](../Dockerfile.api)), backup/restore, rollback and native/deliverable cache invalidation procedures in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md); staged live team recovery drill when VM/Postgres is deployed.
- [x] Published setup, API reference, deployment and recovery instructions alongside the third-party attribution & licence audit (including Stanford `SNAPHU` non-commercial restriction) in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md).

**PROD-09 acceptance** — [Operations and hosting requirements](../ops/README.md)

- [x] [Isolated release checks](RELEASE_ACCEPTANCE.md) include repeatable staging configuration, rejection of configuration drift and incomplete archives, native coverage for each release and recovery from a database outage. [ARM64 evidence](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991353).
- [x] Clean ARM64 installation with TLS, locked public processing, limited PostGIS login, desktop/mobile live API checks, dependency checks and a monitored dependency outage.
- [x] Restore the audit and registry snapshots in isolation and [exercise the base API image](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129466) against recovered data.
- [ ] Provision authorized persistent hosting and DNS. Verify Preview, off-host backup access, scheduled alerts and recovery on that host.
- [ ] After owner approval, verify production connectivity and deploy/rollback on the authorized infrastructure.

## Suggested coordination

Discuss the following split with the team before assigning new work. Existing ownership under `DEC-17` and `DEC-20` continues. Reviewer and secondary support roles remain TBD.

| Contributor | Proposed focus |
| --- | --- |
| Sohan · WS-A | Data service, database, frontend integration, access controls, CI and deployment |
| Yash Mishra · WS-B | CPU workers, shared processing integration, city release handoffs and optimisation evidence |
| Saksham · WS-C | Independent validation, uncertainty, spatial statistics and comparison checks |
| Shivani · WS-D | Interface design, mapping, responsive layouts and reports |
| Team | Integration testing, documentation, release review and demonstration |
