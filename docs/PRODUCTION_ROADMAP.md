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

Extend the [Next.js data client](../frontend/src/lib/data/client.ts) behind its existing interface. Keep the [static catalogue](../frontend/public/api/v1/catalog.json) usable without a server-side database. Generate summaries from versioned evidence so map, dashboard, chat and downloads cannot silently diverge.

Candidate components are FastAPI for Python services, PostgreSQL with PostGIS for persistent spatial queries, Rasterio/GDAL and tiled Cloud Optimized GeoTIFFs for raster reads, and CPU workers for long jobs. Evaluate Redis for shared caching or job coordination and Docker for repeatable deployment. Record adopted architecture changes through the [decision process](DECISION_LOG.md). Keep core processing runnable locally without cloud services or a GPU.

| Proposed routes under `/api/v1` | Behaviour to verify |
| --- | --- |
| `GET /cities`, `GET /cities/{city}/summary` | Return actual coverage, observation window, product type, validation grade and availability. |
| `GET /deformation`, `GET /timeseries`, `GET /hotspots` | Return only supported measurements with units, geometry, resolution, reference and source run. |
| `POST /area-analysis`, `POST /reports` | Validate geometry and coordinate system. Report valid coverage and preserve the selection and source versions in exports. |
| `GET /experiments` | Return measured cost, quality metrics, scope and gate outcome together. |
| `POST /jobs`, `GET /jobs/{id}` | Restrict execution and job details to authorised users. Prevent duplicate submissions and expose stage progress. |
| `GET /health` | Report service availability without credentials or private machine details. |

Document the request schema, response examples, versioning and errors. Distinguish invalid input, outside coverage, masked observations and service failure. Never substitute zero for a missing measurement.

### 4. Extend spatial analysis and city coverage

**PROD-03 · Advanced interactive mapping** is implemented for the released Delhi B0 products in [PR #53](https://github.com/YashMishra9/Dhara--Drishti/pull/53). The [verification record](PROD03_MAPPING.md) covers measured pixel sampling, block histories, regional statistics, hotspot rules, exports and provider limits. Ahmedabad and Kolkata remain context-only. This label refers to the mapping work package, separate from the proposed data service in section 3.

- Extend locality search with coordinates and landmarks. Support point inspection, polygon drawing, distance and area measurement, ward summaries and side-by-side or slider comparisons. Show the valid fraction of every selection.
- Add layer visibility and opacity controls, bookmarks, shareable map links and exports containing the extent, legend, scale, units, attribution and run ID. Preserve city, date, layer, zoom and selection in shared views.
- Build historical charts from measured epochs. Enable time-lapse only where spatial observations exist for the displayed dates. Show gaps explicitly. Label any optional 3D exaggeration and preserve the LOS interpretation.
- Compare cities only where the products, observation periods and reference assumptions support it. Show groundwater and infrastructure overlays as context with source dates and attribution. Avoid causal or building-safety claims.
- In parallel, follow the [PH-08 handover](PH08_HANDOVER.md) and `DEC-22` for deferred Ahmedabad and Kolkata runs. Verify access, storage, inputs, checksums and references before processing. Archive B0 outputs and independent evaluation before enabling full city comparisons. Onboard further cities through validated configuration.

### 5. Give researchers a processing centre

1. Select a city, study area, dates and approved configuration. Check coverage, input manifests, tools, physical disk, scratch space, CPU and memory before starting.
2. Submit through the shared MOD-07 runner. Keep baseline and sweep paths consistent with the [module contracts](DOC03_MODULE_BREAKDOWN.md). Separate the public viewer from authorised processing.
3. Display stage progress, logs, elapsed time, CPU time, peak RSS and disk usage. Separate transfer, SAFE assembly and local compute. Record warm or cold cache state.
4. Support cancellation and safe checkpoint reuse where available. Validate inputs and configuration hashes before resuming. Retain failures and explain recovery steps.
5. Publish validated results with run ID, configuration hash, software versions, hardware, input checksums, applicable seeds and output manifest. Keep credentials and raw satellite files out of Git.

### 6. Connect Ask Dhara and reports to the selected area

Keep the existing key-free responder available. Let visitors ask about a selected area, compare supported locations, plot an available time series, open a layer or request a report. Offer English and Hindi explanations. Keep the assistant read-only with respect to processing jobs. Cite the dataset, dates and aggregation level for every numerical answer.

Extend the existing PDF, CSV and GeoTIFF offerings with selection-specific briefs. Include the map, time series where available, coverage, uncertainty, limitations, licences and reproducibility links. Test that a selected-area report agrees with the map and that an unsupported area yields no invented measurements. Saved locations may show newly published datasets without issuing hazard alerts.

### 7. Prepare a public release

- [ ] Define public viewer, researcher and administrator permissions. Test unauthorised requests, input limits, HTTPS, server-side secrets, trusted proxies and rate limiting across deployed instances.
- [ ] Add unit, API contract, component and Playwright tests. Cover search → inspect → share → export, provider failure, missing data and interrupted jobs. Keep heavy scientific runs separate from routine CI.
- [ ] Measure page loading and map interaction on mobile and laptop hardware. Use lazy loading, compressed responses, raster tiles and version-aware caches where measurements justify them.
- [ ] Monitor service errors, processing failures and resource usage. Practise restoring versioned data, rolling back a deployment and invalidating stale caches.
- [ ] Publish setup, API, deployment and recovery instructions. Review data attribution, redistribution rights and the [tool licence audit](DATA_AND_RESEARCH.md), especially SNAPHU, before bundling dependencies or offering commercial processing.

## Suggested coordination

Discuss the following split with the team before assigning new work. Existing ownership under `DEC-17` and `DEC-20` continues. Reviewer and secondary support roles remain TBD.

| Contributor | Proposed focus |
| --- | --- |
| Sohan · WS-A | Data service, database, frontend integration, access controls, CI and deployment |
| Yash Mishra · WS-B | CPU workers, shared processing integration, deferred city runs and optimisation evidence |
| Saksham · WS-C | Independent validation, uncertainty, spatial statistics and comparison checks |
| Shivani · WS-D | Interface design, mapping, responsive layouts and reports |
| Team | Integration testing, documentation, release review and demonstration |
