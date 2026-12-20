# Dhara-Drishti API, Security, Deployment & Licence Runbook

**Status:** `IMPLEMENTED` · **Scope:** Optional Python FastAPI Service (`src/dhara_drishti/api/`), Guarded `MOD-07` Processing Centre (`/processing`), Static Frontend, and Release Operations

---

## 1. Deployment Topologies (Static-First vs Live API + CPU Runner)

1. **Public Static + Serverless UI (Vercel / standalone Next.js):**
   - Requires **zero external database** and **zero Python API server**.
   - Reads strictly versioned verified artifacts (`frontend/src/data/verified/`, `frontend/public/data/`, `frontend/public/api/v1/`, `frontend/public/downloads/`), plus SHA-256 verified sparse `EPSG:32643` tiles prepared from GitHub Release `ph04-b0-delhi-v1` via `frontend/scripts/prepare-native.mjs`.
   - Ask Dhara works out-of-the-box with zero LLM keys via `verified-kb`, with optional citation ranking using server-side `GEMINI_API_KEY` / `OPENAI_API_KEY`.
   - `/processing` remains strictly read-only (`NEXT_PUBLIC_DHARA_API_URL` unset).

2. **Optional Full Data & Guarded CPU Runner Stack (Workstation / VM / Docker + Optional PostGIS/Redis):**
   - Runs `scripts/run_api_server.py` (FastAPI + Uvicorn) over HTTP behind a TLS reverse proxy (Nginx/Caddy/Cloudflare) using `--proxy-headers`.
   - Install locally:
     ```sh
     pip install --no-deps -e ".[api]"
     # Optional PostgreSQL/PostGIS audit persistence & Redis response cache:
     pip install --no-deps -e ".[api,db]"
     DHARA_RUNNER_TOKEN="$(openssl rand -hex 32)" python scripts/run_api_server.py --host 127.0.0.1 --port 8000
     ```
   - Or run via container (`Dockerfile.api`, non-root UID `10001`):
     ```sh
     docker build -f Dockerfile.api -t dhara-drishti-api:latest .
     docker run -d --name dhara-api -p 127.0.0.1:8000:8000 -e DHARA_RUNNER_TOKEN="<token>" dhara-drishti-api:latest
     # Or via Docker Compose (adds persistent dhara_jobs volume; pass `--profile db` for PostGIS + Redis):
     DHARA_RUNNER_TOKEN="<token>" docker compose --profile db up -d
     ```

---

## 2. Permission Boundaries & Security Controls

| Role | Access | Enforcement |
|---|---|---|
| **Public Viewer** | Read-only UI routes, static `/api/v1/*.json`, `GET /api/v1/{health,cities,deformation,hotspots,timeseries,experiments}`, `POST /api/v1/{area-analysis,reports}`, `/api/chat` | No write access; unauthenticated `POST /api/v1/jobs*` and `GET /api/v1/jobs*` **fail closed** (`403 Forbidden`). |
| **Authorised Researcher / Admin** | Same as viewer + `POST /api/v1/jobs/preflight`, `POST /api/v1/jobs`, `GET /api/v1/jobs*`, `POST /api/v1/jobs/{id}/cancel`, `POST /api/v1/jobs/{id}/resume` | Constant-time `hmac.compare_digest` check against server env `DHARA_RUNNER_TOKEN`. Never store tokens in git or browser `localStorage`. |

- **Rate limiting:** `/api/chat` limits `20 req/min` per IP (`429 Too Many Requests` + `Retry-After`); FastAPI middleware enforces `120 req/min` per client IP (`429`), strict `CORS` allowlist (`DHARA_CORS_ORIGINS`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and path-traversal confinement inside `configs/` and workspace boundaries.
- **No synthetic fallback / no zero-fill:** Deferred cities (`ahmedabad`, `kolkata`) return `422 VALIDATION_ERROR` on full velocity/area-analysis queries rather than returning zeros. Invalid/self-intersecting/non-WGS84 GeoJSON returns `422`.

---

## 3. HTTP API Reference (`/api/v1`)

| Method & Route | Purpose & Contract | Error Codes |
|---|---|---|
| `GET /api/v1/health` | Service status, dataset & tile readiness; leaks zero credentials/paths | `200`, `429` |
| `GET /api/v1/ready` | Uncached native readiness and configured audit role, writer and spatial index checks | `200`, `503` |
| `GET /api/v1/cities` | Monitored city catalog (`delhi_ncr`, `kolkata`, `ahmedabad`) & evidence tiers | `200` |
| `GET /api/v1/cities/{city_id}/summary` | Coverage, observation window, validation grade, availability | `200`, `404` |
| `GET /api/v1/deformation?city_id=delhi_ncr` | Release asset hashes, `EPSG:32643` specs, noise floor `±3.824 mm/yr`, LOS caveats | `200`, `404`, `422` |
| `GET /api/v1/hotspots?city_id=delhi_ncr&sign=` | Derived 8-connected clusters (`\|v\| > 11.4707 mm/yr`, `>= 25 px`, 24 neg + 25 pos) | `200`, `422` |
| `GET /api/v1/timeseries?city_id=delhi_ncr&area_id=` | Measured 61-epoch cumulative LOS curves (`mm`) + `bperp_m` + trend class | `200`, `404`, `422` |
| `POST /api/v1/area-analysis` | Pixel-is-area UTM 43N Point/Polygon sampling (or explicit ~700 m fallback disclosure) | `200`, `422` |
| `POST /api/v1/reports` | Area brief from `geometry` or `area_id` in `json`, `markdown`, `html`, `csv`, or `pdf` (`en`/`hi`) | `200`, `404`, `422` |
| `GET /api/v1/experiments?scope=&verdict=` | Baseline `B0`, `B0-N15/30/45`, and `D3-001..009` (`0/9 pass`) cost + quality table | `200` |
| `POST /api/v1/jobs/preflight` | Bearer-gated `MOD-01` config validation, `config_hash`, RAM/disk check (read-only) | `200`, `403`, `422` |
| `POST /api/v1/jobs` | Bearer-gated `MOD-07` CPU job launch with `idempotency_key` and one active worker per jobs root | `201`, `403`, `409`, `422` |
| `GET /api/v1/jobs/{job_id}` | Poll live `stage_events.jsonl` progress, elapsed wall/CPU, peak RSS/disk | `200`, `403`, `404` |
| `GET /api/v1/jobs/{job_id}/artifacts/arrays_npz` | Authenticated, digest-checked LOS arrays from a completed run | `200`, `403`, `404`, `409` |
| `POST /api/v1/jobs/{job_id}/cancel` | Terminate subprocess safely while preserving telemetry & failure context | `200`, `403`, `404` |
| `POST /api/v1/jobs/{job_id}/resume` | Resume an eligible offline job once after checking configuration, input inventory and checkpoint integrity | `201`, `403`, `409` |

---

## 4. Recovery, Rollback, Cache Invalidation & Backup Restore Drill

1. **Native Tile Cache Invalidation:** Run `node scripts/prepare-native.mjs` inside `frontend/`. The script deletes stale `public/native-b0/index.json` first and re-verifies all four GeoTIFFs from GitHub Release `ph04-b0-delhi-v1` against `src/data/verified/delhi_b0_raster_meta.json` SHA-256 checksums before emitting content-addressed `.bin` tiles.
2. **Deliverables Parity Check:** Run `(cd frontend/public/downloads && sha256sum -c SHA256SUMS_deliverables.txt)` (or `pytest tests/test_deliverables_integrity.py`) after any release edit; reject mismatches immediately.
3. **Deployment Rollback:** Redeploy the previous tagged Git revision (`git checkout <tag>`) on Vercel or re-tag the immutable Docker digest (`docker run ... dhara-drishti-api:<prev_sha>`). Static frontend artifacts and JSON API payloads carry explicit `run_id` and SHA-256 digests so client caches self-separate across builds.
4. **Processing Job Recovery / Restore:** Jobs isolate telemetry under `<jobs_root>/<job_id>/` (`run_config.json`, `input_manifest.json`, `stage_events.jsonl`, `hardware_env.json`, `run_summary.json`). Preserve `<jobs_root>` on periodic snapshots; `POST /api/v1/jobs/{id}/resume` requires verified local inputs and a compatible saved state. See the [worker runbook and test records](PROCESSING_ACCEPTANCE.md).

---

## 5. Third-Party Licence & Redistribution Audit

| Asset / Tool | Licence / Terms | Distribution Constraint |
|---|---|---|
| **Dhara-Drishti Code & Derived Exports** | MIT License | Freely redistributable with notice. |
| **Copernicus Sentinel-1 IW SLC & DEM** | Copernicus Sentinel Data Terms (Open & Free, attribution required) | Attribution mandatory; never bundle raw `.SAFE` archives in web/Git repos. |
| **Stanford `SNAPHU` C Unwrapper** | Non-commercial research terms (`DATA_AND_RESEARCH.md`) | **Must NOT** be bundled inside commercial distributions without obtaining a commercial licence; evaluate Apache-2.0 `tophu` (`D3-009` documented current quality trade-offs). |
| **ISCE2 / ASF burst2safe / tophu** | Apache-2.0 / BSD-2-Clause / BSD-3-Clause | Permissive; keep attribution notices intact. |
| **MintPy** | GPL-3.0-or-later | Copyleft if modified & redistributed; kept decoupled in CPU processing layer. |
| **geoBoundaries IND ADM2 (2021)** | ODbL-1.0 | Share-alike & attribution preserved in UI, `/data`, and exports. |
| **DataMeet Delhi Municipal Wards** | CC BY-SA 2.5 IN | Share-alike & attribution preserved across maps & reports. |
| **Basemaps (OpenFreeMap / EOX / AWS Terrain)** | ODbL (OSM) / CC BY 4.0 (EOX) / Joerd Attribution | Remote context tiles only; attribute properly; disable third-party tiles cleanly during static PNG grid export if offline. |

---

## 6. Measured Page & Map Performance Baseline (`frontend/scripts/benchmark_perf.mjs`)

Measured against local production `next start` (`chromium_swiftshader_win32`, `2026-12-18T14:36:37Z`; `/` includes static hero, `/dashboard` & `/deformation` include full MapLibre `.lab-tools` initialization):

| Route | Desktop `1440×900` (`1×` CPU) Wall / DCL | Mobile `390×844` (`4×` CPU throttle) Wall / DCL |
|---|---|---|
| `/` | `735 ms` / `34 ms` | `1,359 ms` / `402 ms` |
| `/dashboard` | `2,765 ms` / `59 ms` | `3,592 ms` / `311 ms` |
| `/deformation` | `2,462 ms` / `54 ms` | `2,187 ms` / `113 ms` |
| `/compare` | `692 ms` / `51 ms` | `862 ms` / `100 ms` |
| `/interferometry` | `821 ms` / `52 ms` | `1,301 ms` / `207 ms` |
| `/experiments` | `885 ms` / `54 ms` | `1,304 ms` / `127 ms` |
| `/processing` | `655 ms` / `41 ms` | `734 ms` / `145 ms` |
| `/data` | `714 ms` / `41 ms` | `890 ms` / `103 ms` |
| `/settings` | `731 ms` / `56 ms` | `778 ms` / `108 ms` |
| `/about` | `655 ms` / `28 ms` | `716 ms` / `138 ms` |

## PROD-04 verification boundary

The Docker build needs npm and GitHub Releases access to prepare the same native index as the frontend. The API verifies its pinned digest and checks individual tile hashes on first read. A configured remote native query fails visibly if the API returns only block aggregates or a listed tile is unavailable. The standalone viewer still uses the verified browser worker.

PostGIS stores spatial audit records on cache misses. It does not replace the file-backed scientific catalogue or the jobs registry. A local PostgreSQL 16 / PostGIS 3.7 restart retained both test records (EPSG:4326). The deployed Vercel frontend alone does not expose the FastAPI service. Configure NEXT_PUBLIC_DHARA_API_URL at frontend build time only after verifying a separate API origin and allowing the viewer origin in DHARA_CORS_ORIGINS.

### Release recovery check

The [Linux recovery drill](../.github/workflows/api-recovery.yml) builds the PR and base API images in isolation, writes a real audit record, restarts PostGIS, restores a custom-format pg_dump into a separate database and runs the previous API image against that restore. Only the disposable CI project is torn down. For an operator restore, pause writes, take a jobs volume snapshot alongside the database dump, restrict access to both and compare the restored rows before changing any connection string. Verify the previous image with its matching viewer bundle and cache namespace. Keep the original database for rollback.

Native map and API region summaries use Turf's 6,371,008.8 m mean radius for spherical area and distance and ten equal-width histogram bins (one for a constant field). The native UTM projection and scientific outputs are unchanged.


## Persistent viewer deployment

Follow the [staging, security and recovery runbook](../ops/README.md) and [environment template](../ops/.env.example). The existing optional full workstation topology remains separate. In the VM profile the root-only environment file supplies one viewer origin and two distinct secrets. The app verifies native SHA-256 digests before serving and uses the restricted audit login. The public service keeps processing locked. The disposable acceptance profile uses an ephemeral token exclusively for dry runs.

Cache keys separate run, city, native/grid support, geometry and algorithm revision. The single-worker 256-entry cache expires results after one hour and clears on restart. Failed audit writes return a sanitized 503 before cache insertion. Cached results avoid repeat writes. Changes to a published run require a new run ID or cache namespace. Job registry corruption fails startup and preserves the file for recovery.

On 2026-12-19 the local Windows Uvicorn test with PostgreSQL 16.16/PostGIS 3.7 recorded 34 audit rows for the first polygon, a point and 32 distinct point requests. The repeated polygon hit the cache in 2.72 ms. Four concurrent clients completed the 32 points in 1.059 s, p50 127.20 ms, p95 160.66 ms, with 0.50 CPU seconds and peak working set 97,021,952 bytes. Database size was 16,555,031 bytes and audit relation size 114,688 bytes. These are local samples. See [ARM64 acceptance](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129464) for isolated TLS, restore, resource sampling, outage detection, desktop and mobile verification. External uptime and production capacity still need measurements on the authorized host.

## Assistance and export boundaries

The [report verification notes](ASSISTANCE_AND_REPORTS.md) describe native versus block statistics and downloadable formats. The chat route can use a six-second optional provider call to order citations. Only approved citation IDs can influence the result. Set keys only on the server. Leaving both unset keeps retrieval local. User questions for optional ranking may be sent to that provider. Selected measurement answers use the map state locally. In standalone self-hosting the chat route uses one shared local limit. Vercel uses forwarded client IPs.

`POST /api/v1/reports` accepts one Delhi geometry or one archived locality ID. Unsupported cities and ambiguous requests return 422. Missing denominators and coverage for aggregates are null. The turf-v3 cache namespace separates the new coverage semantics from older Redis entries. The default memory cache clears on restart.

## Multi-city release deployment

Follow the [verified release procedure](PROD05_MULTICITY.md). Use the same Git revision for the API image and frontend. The image prepares the registered native indexes and offline tile trees. The original Delhi paths and HTTP defaults remain compatible. Always specify city_id for city-specific clients. A release mismatch or missing index must be investigated before rollout. Revert the release registry and rebuild both services to roll back.
