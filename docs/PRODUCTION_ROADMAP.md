# Dhara-Drishti production roadmap

**Proposed · 18 December 2026 · Reviewed against [`116448b`](https://github.com/YashMishra9/Dhara--Drishti/commit/116448b)**

The first public workflow should let a visitor find a monitored location, understand the measured movement and its uncertainty, and share a reproducible result. A researcher should be able to trace the result back to its inputs and run configuration.

This proposal leaves the [research milestones](DOC04_IMPLEMENTATION_PLAN.md), [confirmed decisions](DECISION_LOG.md) and [team assignments](TEAM_AND_TASKS.md) unchanged. Use [Project Status](PROJECT_STATUS.md) for completed work. Check the [implementation tracker](REPORT_IMPLEMENTATION_TRACKER.md) before starting a task to avoid rebuilding existing features.

## Start with the evidence

| Area | Available evidence | What the product should show |
| --- | --- | --- |
| Southwest Delhi NCR | 61 dates and 230 pairs in the 2021–2022 B0 study. Grade B multi-proxy validation with no overlapping GNSS record. | Show the measured footprint, period, reference, uncertainty and mask. Distinguish a pixel, a grid summary and a regional time series. |
| Ahmedabad | Three-epoch processing check. Full 58-epoch B0 deferred. | Describe the screening and its limits. Withhold a long-term velocity layer until verified. |
| Kolkata | Independent 94-pair COMET-LiCSAR check. Full 61-epoch B0 deferred. | Identify the external product and keep it separate from locally processed B0 results. |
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

- Open with verified Delhi coverage, a location search, observation dates and a visible legend. Make **Explore map** the primary action. Show the study limits before a visitor interprets a result.
- Group navigation around Overview, Map, City comparison, Area analysis, Processing, Experiments, Reports, Ask Dhara, Methodology and Settings. Keep radar previews and the data catalogue accessible. Use a collapsible sidebar and a mobile drawer.
- Retain Basic and Advanced views. Keep units, dates, uncertainty and missing-data explanations visible in both. Put processing details, gate diagnostics and provenance in the advanced view.
- Use consistent typography, spacing, icons, logo, favicon and report templates. Reserve graphite, white and amber for interface elements. Use a separate accessible scale for signed movement with a clear zero and distinct NoData styling.
- Test light and dark themes, touch controls, visible keyboard focus, chart text alternatives and reduced motion. Provide loading, empty, error and retry states. If a basemap or lookup file fails, identify exactly which features remain available.

### 3. Connect the existing application to verified data

Implemented the Python backend service (`src/dhara_drishti/api/`: [`service.py`](../src/dhara_drishti/api/service.py), [`geometry.py`](../src/dhara_drishti/api/geometry.py), [`reports.py`](../src/dhara_drishti/api/reports.py), [`app.py`](../src/dhara_drishti/api/app.py), [`scripts/run_api_server.py`](../scripts/run_api_server.py)) behind the extended [Next.js data client](../frontend/src/lib/data/client.ts) (`NEXT_PUBLIC_DHARA_API_URL`), while keeping the [static catalogue](../frontend/public/api/v1/catalog.json) fully usable standalone on Vercel without a database. Optional PostgreSQL/PostGIS & Redis remain future multi-user scaling candidates.

| Implemented routes under `/api/v1` | Verified behaviour |
| --- | --- |
| `GET /cities`, `GET /cities/{city}/summary` | Return actual coverage, observation window, product type, validation grade and availability (`404` on unknown city). |
| `GET /deformation`, `GET /timeseries`, `GET /hotspots` | Return only supported measurements with units, geometry, resolution, reference and source run (`422` on deferred cities). |
| `POST /area-analysis`, `POST /reports` | Validate WGS84 geometry and topology (`422` on invalid/crs rings), compute pixel-is-area UTM 43N / ~700 m fallback stats without zero-filling missing data, and generate matching `json`/`markdown`/`html`/`csv` reports. |
| `GET /experiments` | Return measured cost, quality metrics, scope and gate outcome together (`0/9` D3 pass). |
| `POST /jobs`, `GET /jobs/{id}` | Bearer-gated `MOD-07` preflight/execution/cancel/resume (`403` when unauthenticated/unconfigured), duplicate-submission locks (`409`) and `stage_events.jsonl` telemetry. |
| `GET /health` | Report service availability, tile index readiness and indexed cities without credentials or private host paths. |

See [API, Security & Deployment Runbook](DEPLOYMENT_AND_API.md) for schemas, examples, error codes and operations.

### 4. Extend spatial analysis and city coverage

**PROD-03 · Advanced interactive mapping** is implemented for the released Delhi B0 products in [PR #53](https://github.com/YashMishra9/Dhara--Drishti/pull/53). The [verification record](PROD03_MAPPING.md) covers measured pixel sampling, block histories, regional statistics, hotspot rules, exports and provider limits. Ahmedabad and Kolkata remain context-only. This label refers to the mapping work package, separate from the proposed data service in section 3.

- Extend locality search with coordinates and landmarks. Support point inspection, polygon drawing, distance and area measurement, ward summaries and side-by-side or slider comparisons. Show the valid fraction of every selection.
- Add layer visibility and opacity controls, bookmarks, shareable map links and exports containing the extent, legend, scale, units, attribution and run ID. Preserve city, date, layer, zoom and selection in shared views.
- Build historical charts from measured epochs. Enable time-lapse only where spatial observations exist for the displayed dates. Show gaps explicitly. Label any optional 3D exaggeration and preserve the LOS interpretation.
- Compare cities only where the products, observation periods and reference assumptions support it. Show groundwater and infrastructure overlays as context with source dates and attribution. Avoid causal or building-safety claims.
- In parallel, follow the [PH-08 handover](PH08_HANDOVER.md) and `DEC-22` for deferred Ahmedabad and Kolkata runs. Verify access, storage, inputs, checksums and references before processing. Archive B0 outputs and independent evaluation before enabling full city comparisons. Onboard further cities through validated configuration.

### 5. Give researchers a processing centre

Implemented [`/processing`](../frontend/src/app/processing/page.tsx) and token-guarded [`ProcessingJobManager`](../src/dhara_drishti/api/jobs.py) delegating exclusively through the shared `MOD-01`/`MOD-07` [`run_pipeline.py`](../scripts/run_pipeline.py) contract:

1. Pre-flight validates city, experiment, overrides, `config_hash`, input manifest, CPU/RAM and disk floor without mutating disk (`POST /api/v1/jobs/preflight`).
2. Authorised Bearer callers can run dry-runs or background CPU jobs with `idempotency_key` and active-hash conflict checks (`409`); public viewers stay strictly read-only (`403`).
3. Polls `stage_events.jsonl` and `run_summary.json` for completed stages, elapsed wall time, CPU seconds, peak RSS/disk, cache state (`cold` vs `warm_coreg`) and `transfer_repackaging_separated`.
4. Supports safe subprocess cancellation (`POST /api/v1/jobs/{id}/cancel`) and hash-verified resumption (`POST /api/v1/jobs/{id}/resume`), retaining failures cleanly while keeping credentials and raw satellite files out of Git.

### 6. Connect Ask Dhara and reports to the selected area

Implemented across [`grounded-responder.ts`](../frontend/src/lib/chat/grounded-responder.ts), [`bilingual-citations.ts`](../frontend/src/lib/chat/bilingual-citations.ts), [`ask-dhara-widget.tsx`](../frontend/src/components/chat/ask-dhara-widget.tsx), and [`analysis-report.tsx`](../frontend/src/components/deformation/analysis-report.tsx):

- Added an interactive **EN | हिं** language toggle and key-free Hindi responder (`verified-kb` + optional Gemini/OpenAI prompts), multi-area side-by-side comparison summaries, read-only workflow navigation help, and automatic **Dataset · Dates · Aggregation** citations on numerical answers.
- Extended `/deformation` exports with a self-contained **Selection Brief (`dhara-selection-brief.html`)** matching exact Point/Polygon measurements alongside `/api/v1/reports` (`json`/`markdown`/`html`/`csv`, `en`/`hi`). Saved-location push alerts remain omitted by design (`AVOID-3`).

### 7. Prepare a public release

- [x] Defined public viewer vs authorised researcher/admin permissions (`DHARA_RUNNER_TOKEN`, fails closed `403`, memory-only UI token), input/GeoJSON limits, security headers, CORS allowlist, trusted `--proxy-headers`, and IP rate limiting (`20/min` chat, `120/min` API) in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md).
- [x] Added unit, FastAPI HTTP contract, deliverables integrity and Playwright tests covering search, inspect, share, brief export, `/processing`, Hindi Ask Dhara + citations, provider failure recovery, masked data and job cancel/resume ([test_api_service.py](../tests/test_api_service.py), [test_deliverables_integrity.py](../tests/test_deliverables_integrity.py), `frontend/tests/`).
- [ ] Measure page loading and map interaction on physical mobile and laptop hardware (automated 7-width Chrome/SwiftShader checks pass; physical-device lab trace open).
- [x] Documented service/resource monitoring, container deployment ([Dockerfile.api](../Dockerfile.api)), backup/restore, rollback and native/deliverable cache invalidation procedures in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md); staged live team recovery drill when VM/Postgres is deployed.
- [x] Published setup, API reference, deployment and recovery instructions alongside the third-party attribution & licence audit (including Stanford `SNAPHU` non-commercial restriction) in [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md).

## Suggested coordination

Discuss the following split with the team before assigning new work. Existing ownership under `DEC-17` and `DEC-20` continues. Reviewer and secondary support roles remain TBD.

| Contributor | Proposed focus |
| --- | --- |
| Sohan · WS-A | Data service, database, frontend integration, access controls, CI and deployment |
| Yash Mishra · WS-B | CPU workers, shared processing integration, deferred city runs and optimisation evidence |
| Saksham · WS-C | Independent validation, uncertainty, spatial statistics and comparison checks |
| Shivani · WS-D | Interface design, mapping, responsive layouts and reports |
| Team | Integration testing, documentation, release review and demonstration |
