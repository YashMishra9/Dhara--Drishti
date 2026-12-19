# Dhara-Drishti

> **Project Phase:** `PH-01`–`PH-07`, `PH-09`–`PH-10` Complete · `PH-08` Bounded Cross-City Screening & `B2` Complete (`58/61`-Epoch ASF Deferred on Bandwidth) | **Implementation:** `MOD-01`–`MOD-09`, `INT-1`–`INT-4` & `frontend/` Verified

**Dhara-Drishti** is an open, documentation-first engineering and research project for the **e-Yantra Innovation Challenge (`EYICPS#50`)**. Its goal is an India-specific study of computational cost, deformation-map quality, and cross-city transferability for a **budgeted land subsidence mapping pipeline** targeting Indian cities on standard laptop-class CPU hardware.

---

## 1. Challenge Information

| Field | Value |
|---|---|
| **Project Name** | Dhara-Drishti |
| **Challenge ID** | `EYICPS#50` |
| **Domain** | Sustainability / Urban |
| **Area** | Environment |
| **Problem** | Land Subsidence Mapping |
| **Official Problem Description** | *"Land subsidence is understudied in India and satellite image processing for it is computationally intensive, though potential remains high with new programmes such as NISAR."* |
| **Engineering Opportunity** | *"Create land subsidence maps for Indian cities with a scalable, computationally cheap model."* |

*Note: The official challenge brief does not prescribe a specific satellite, algorithm, programming language, framework, dataset, or judging weights. Technical choices documented below represent proposed engineering directions rather than official mandates.*

---

## 2. Problem Being Addressed

Published satellite interferometric studies have already documented localized urban land subsidence in Indian cities (including Delhi NCR, Kolkata, and Ahmedabad), yet existing studies remain largely one-off, expert-run analyses. The practical engineering gap is a **repeatable, computationally measured, laptop-feasible workflow** that can be configured for a new Indian city without specialized GPUs or ad-hoc engineering.

At the same time, reproducing published Indian studies on commodity laptops carries concrete technical constraints verified in our research:

- During the **2021–2022 study window** (following Sentinel-1B's end of operations), acquisitions over Delhi NCR followed a single-satellite **12-day nominal cadence**; ESA/Copernicus later restored the nominal **6-day repeat cycle** globally on **24 June 2026** via Sentinel-1C and Sentinel-1D (`VERIFIED` via Copernicus Data Space notice). Historical multi-year runs in 2021–2025 must therefore still handle 12-day intervals and acquisition gaps.
- Continental pre-registered displacement stacks (such as NASA OPERA DISP-S1) cover North America and exclude India.
- Validated NISAR L0–L2 products start on 21 October 2026 (~6 weeks old as of December 2026), precluding multi-year NISAR trends today while keeping NISAR useful as an optional cross-check.
- Continental bottleneck findings (e.g., phase unwrapping runtime dominance in OPERA) remain hypotheses for laptop city-scale runs until profiled locally.

---

## 3. Proposed Solution (`D3 — Budgeted Pipeline`)

Dhara-Drishti adopts **D3 — Budgeted Land Subsidence Mapping Pipeline** as its primary confirmed direction (`CONFIRMED`).

1. **Conventional Baseline First (`B0`):** Build and profile a reproducible, un-optimised baseline workflow (`SBAS` provisionally recommended) for one evidence-selected pilot city, recording stage-by-stage wall-clock time, CPU effort, peak memory, and storage.
2. **Bottleneck Diagnosis:** Identify empirically where compute and memory actually dominate before changing any algorithmic parameters.
3. **Controlled Budget Sweeps:** Evaluate explicit cost levers (temporal network design, spatial multilooking/posting, pre-unwrap coherence masking, burst/AOI cropping, and scatterer mode) inside one shared configurable pipeline against a pre-registered quality gate.
4. **Cross-City Transfer Evaluation:** Apply configurations tuned on the pilot city to additional study cities via configuration changes only, reporting computational cost alongside output-quality deltas separately per city.

Computational savings will **never** be reported without the corresponding change in output quality, and negative results will be reported openly.

---

## 4. Initial Target Cities

1. **Delhi NCR** — `CONFIRMED` primary pilot city (`DEC-10` / `DEC-19`, burst-cropped Southwest Delhi corridor `[77.00, 28.48, 77.13, 28.62]`, ascending relative orbit `27`, `61` epochs, `0` gaps `>12 d`; `B0` baseline completed `PH-04`–`PH-06`).
2. **Kolkata** — Mandatory cross-city test of `mm/yr` sensitivity and deltaic C-band coherence limits (`PH-08` handover confirmed `DEC-20`).
3. **Ahmedabad** — Mandatory semi-arid urban test (`PH-08` handover confirmed `DEC-20`).

All three cities are configured via YAML profiles rather than hardcoded paths so additional Indian cities can be onboarded later.

---

## 5. Implemented & Active Capabilities

- Configuration-driven city definitions (AOI geometry, track parameters, study period, processing levers — `MOD-01` `IMPLEMENTED`).
- Automated SAR catalog gap audits, checksummed SAFE burst staging (`asf_search` + `burst2safe`), orbit retrieval (`sentineleof`), and WGS84 ellipsoidal ISCE DEM preparation (`MOD-03` `IMPLEMENTED`).
- Reproducible conventional baseline runner (`B0`) and budget sweep orchestrator with recursive CPU, memory, and 3-tier disk telemetry (`MOD-02`, `MOD-04`, `MOD-05`, `MOD-06`, `MOD-07` `IMPLEMENTED`).
- Controlled cost-versus-quality evaluation harness enforcing pre-registered `DEC-12` quality gates (`MOD-08` `IMPLEMENTED`).
- Geocoded line-of-sight (`LOS`) deformation-rate GeoTIFF exports (`mm/yr`), uncertainty/quality masks, Pareto plots, multi-city figures, optional `X1`/`X2` overlays, and Next.js web interface in [`frontend/`](frontend/) (`MOD-09`, `INT-1`–`INT-4` `IMPLEMENTED`).

*(Core pilot baseline `PH-04`–`PH-06` is complete; `PH-07` Delhi NCR sweeps/scaling, `PH-08` multi-city transfer, multi-city `PH-09` bundles, and final `PH-10` audit remain active or queued.)*

---

## 6. High-Level Architecture Overview (`IMPLEMENTED`)

```mermaid
flowchart LR
    CFG["ARC-01: Config & Budget Control"] --> ORCH["ARC-07: Pipeline & Sweep Orchestrator"]
    ACQ["ARC-02: Data Acquisition Gateway"] --> PREP["ARC-03: Prep & Co-registration"]
    PREP --> IFG["ARC-04: Network & Coherence"]
    IFG --> UNW["ARC-05: Filtering & Unwrapping"]
    UNW --> INV["ARC-06: Time-Series & Deformation"]
    INV --> MAP["ARC-08: Map & Mask Generator"]
    INV --> EVAL["ARC-09: Validation & Quality Gate"]
    ORCH --> ACQ
    ORCH --> PREP
    ORCH --> IFG
    ORCH --> UNW
    ORCH --> INV
    ORCH --> EVAL
    TEL["ARC-10: Telemetry, Profiling & Provenance"] --- ORCH
    TEL --- EVAL
```

For architectural tiering (minimum viable baseline vs. deferred corrections), candidate InSAR stages, and data flows, see [System Architecture](docs/DOC02_SYSTEM_ARCHITECTURE.md).

---

## 7. Technology Stack (`CONFIRMED` Primary Stack — `DEC-09`)

CPU verification (`PH-01`–`PH-06`) confirmed the following software stack ([Data and Research](docs/DATA_AND_RESEARCH.md#9-technology-stack-evaluation-and-provisional-recommendation-part-3), [PH-02 Acceptance](docs/PH02_ACCEPTANCE.md)):

- **Earth Observation Inputs (`VERIFIED`):** Copernicus Sentinel-1 IW atomic bursts via `asf_search` (`SLC-BURST`) + `burst2safe` (`BSD-2-Clause`); optional NISAR L2 `GUNW` cross-check (`X1` post-core).
- **Primary Local Processing Stack (`CONFIRMED` `DEC-09`):** `ISCE2` (`topsStack`, `Apache-2.0`, CPU via Linux / Windows WSL2 `conda-forge`) + `SNAPHU` (with permissive `tophu` verified as CPU alternative) -> `MintPy` (`GPL-3.0-or-later`) for SBAS inversion, closure checks, and `LOS` velocity + uncertainty estimation.
- **Fallbacks & Switch-Over (`PROPOSED` / Reference):**
  - Lightweight CPU fallback: `GMTSAR` + `MintPy` (`GPL-3.0`).
  - Pre-processed sanity reference / fallback (`B2`/`D1`): ASF `HyP3` Multi-Burst InSAR (`8,000` free credits/mo) or COMET `LiCSAR` + `LiCSBAS`.
  - Phase-linking switch-over (`D2`): `ISCE3` (`COMPASS` CPU) + `Dolphin` (not triggered in `PH-06` because `SNAPHU` unwrapping dominated `47.58%` of `B0` compute, routing to `D3`).
- **Frontend Visualisation Layer (`IMPLEMENTED`):** Next.js (App Router, TypeScript), Tailwind CSS, MapLibre GL JS, and Recharts in [`frontend/`](frontend/) displaying verified telemetry, interferogram previews, deformation maps, and sweep metrics.
- **Compute Target (`CONFIRMED`):** Laptop-first, CPU-only execution (`conda-forge` on Linux or Windows WSL2). No dedicated GPU is required.

---

## 8. Repository Structure

```text
Dhara-Drishti/
├── .gitignore
├── AGENTS.md
├── CONTRIBUTING.md
├── README.md
├── environment.yml
├── pyproject.toml
├── requirements-cpu.lock
├── configs/
│   ├── cities/             # Approved city configurations (e.g., delhi_ncr.yaml)
│   ├── evaluation/         # Published B1 hotspot & reference presets
│   ├── experiments/        # Baseline (baseline_b0.yaml) experiment specs
│   ├── gates/              # Locked quality-gate config (quality_gate.yaml, DEC-12)
│   ├── proposals/          # Candidate PH-02 city audits (ahmedabad, kolkata, delhi_ncr)
│   └── sweeps/             # Budget sweep grids (delhi_ncr_d3.yaml)
├── docs/
│   ├── DOC01_PROJECT_DEFINITION.md
│   ├── DOC02_SYSTEM_ARCHITECTURE.md
│   ├── DOC03_MODULE_BREAKDOWN.md
│   ├── DOC04_IMPLEMENTATION_PLAN.md
│   ├── DATA_AND_RESEARCH.md
│   ├── EVALUATION_PROTOCOL.md
│   ├── TEAM_AND_TASKS.md
│   ├── PROJECT_STATUS.md
│   ├── DECISION_LOG.md
│   ├── PH02_ACCEPTANCE.md .. PH08_HANDOVER.md
│   └── evidence/           # Verified PH-02..PH-08 JSON/CSV metrics and manifests
├── frontend/               # Next.js research UI over verified telemetry & previews
├── scripts/                # Pipeline, sweep, scaling, evaluation, map-export & release CLIs
├── src/dhara_drishti/      # Implemented MOD-01..MOD-09 & INT-1..INT-4 integration package
└── tests/                  # Deterministic unit + WSL2 CPU integration test suite
```

---

## 9. Documentation Index

| Document | Purpose |
|---|---|
| [Project Definition](docs/DOC01_PROJECT_DEFINITION.md) | Official problem boundary, objectives, scope, constraints, and success criteria |
| [System Architecture](docs/DOC02_SYSTEM_ARCHITECTURE.md) | End-to-end proposed architecture (`ARC-01`–`ARC-10`), deferral tiers, data flows, and failure modes |
| [Module Breakdown](docs/DOC03_MODULE_BREAKDOWN.md) | Practical software modules (`MOD-01`–`MOD-09`), MVB vs. deferred scope, and traceability matrices |
| [Implementation Plan](docs/DOC04_IMPLEMENTATION_PLAN.md) | Dependency-based roadmap (`PH-01`–`PH-10`) starting with baseline before optimisation |
| [Data and Research](docs/DATA_AND_RESEARCH.md) | Verified source catalog, 9-criterion stack comparison, pilot city feasibility matrix, and license audit |
| [Evaluation Protocol](docs/EVALUATION_PROTOCOL.md) | Method-agnostic `B0`, grid alignment/resampling rules, spatial independence, and gate design |
| [Team and Tasks](docs/TEAM_AND_TASKS.md) | Workstreams, primary team ownership (`DEC-17`), and unassigned reviewer slots (`TBD`) |
| [Project Status](docs/PROJECT_STATUS.md) | Current phase, completed documentation, blockers, and Central Unresolved-Items Register (`UNR-01`–`UNR-17`) |
| [Decision Log](docs/DECISION_LOG.md) | Ledger of confirmed, superseded, and proposed decisions (`DEC-01`–`DEC-17`) |
| [Agent Instructions](AGENTS.md) | Rules and boundaries for AI coding assistants working in this repository |
| [Contributing Guide](CONTRIBUTING.md) | Branching, commits, testing, PR checks, and large-file rules for the team |

---

## 10. Setup Instructions

Create a Python 3.11 environment and install the locked CPU dependencies from the repository root.

```sh
python -m pip install -r requirements-cpu.lock
python -m pip install --no-deps -e .
python -m pytest
python scripts/hardware_snapshot.py
```

On Linux or WSL2, run these commands from the repository root with a conda-forge-compatible environment manager. Use `conda env create -f environment.yml` or `micromamba create --yes --file environment.yml --override-channels -c conda-forge`. For the conda path, run these M1 checks:

```sh
conda run -n dhara-drishti python -m pip check
conda run -n dhara-drishti python scripts/hardware_snapshot.py
conda run -n dhara-drishti python -m pytest -q
```

With Micromamba, replace `conda run` with `micromamba run`. For the team laptop check, report your OS or WSL version, CPU/core count, RAM, free SSD space, Python version, and the results of `python -m pytest tests/test_config.py tests/test_telemetry.py` in GitHub issue #1. External SAR binaries have a separate verification step.

To run the catalog audit, install `python -m pip install -e ".[catalog]"` and run `python scripts/audit_sar_catalog.py CITY.yaml outputs/catalog.json`. The city profile supplies `city_id`, WGS84 `aoi_bounds` in west/south/east/north order, `utm_epsg`, `relative_orbit`, `direction`, `start_date`, and `end_date`. Gaps are measured between observed dates for each burst and polarization using an explicit nominal cadence. The auditor uses the [ASF Search API](https://docs.asf.alaska.edu/asf_search/searching/).

Run `python scripts/run_pipeline.py CITY.yaml EXPERIMENT.yaml` with the WS-B processing modules present. The experiment YAML supplies `input_manifest`, an optional `output_dir`, and a `pipeline` mapping with `unwrapper`, `max_temporal_days`, and `max_perp_baseline_m`. Explicit paths are relative to the experiment file. Repeat `--set FIELD=VALUE` to override pipeline fields, for example `--set 'multilook_looks=[2, 2]'`. Overrides are validated before execution. `load_sweep_config` accepts a YAML or JSON lever grid with `levers`, optional `mode`, `experiment_prefix`, and `halt_on_error`; grid validation does not execute any runs. The runner records the resolved configuration, verified input metadata, stage metrics and result in an isolated output directory.

The input JSON records `mode`, `product_type`, `city_id`, `relative_orbit`, `direction`, `crs_epsg`, the six affine coefficients in Rasterio order, ordered `epochs` with `epoch_id`, `acquisition_date` and `perp_baseline_m`, and `artifacts` with relative `path` and lowercase `sha256`. For a synthetic smoke test, use `mode: synthetic`, `product_type: SYNTHETIC_SLC`, a declared complex NumPy `slc_cube_path`, a city `reference_rc`, and the `poisson_dct_synthetic` unwrapper. The staged real-input contract uses `mode: staged_coreg`, `product_type: SLC`, and `coreg_dir`. The opt-in `asf_tops_stack` input mode stages real bursts and invokes the candidate ISCE2 co-registration workflow. It requires Linux/WSL2, `.[catalog]`, `burst2safe`, ISCE2 topsStack, Bash, the selected unwrapper and MintPy on PATH. Configure Earthdata credentials through `EARTHDATA_USERNAME` and `EARTHDATA_PASSWORD` or `~/.netrc` for `urs.earthdata.nasa.gov`. Verify ASF authorization with a temporary single-burst smoke test before staging a pilot:

```sh
python scripts/smoke_asf_staging.py S1_279916_IW1_20230418T162849_VV_A7E1-BURST --timeout 300
```

If the smoke test reports HTTP 401 or 403, check the ASF Data Access application under Earthdata Login **Applications ? Authorized Apps**, then sign in to ASF Vertex and accept the ASF terms if prompted. [NASA DAAC authorization instructions](https://docs.maap-project.org/en/stable/technical-tutorials/access/accessing-external-data/)

For this mode, the JSON supplies `mode: asf_tops_stack`, chronological `burst_groups` (one list of exact ASF granule IDs per epoch, same contiguous footprint, one subswath and polarization), `dem`, `dem_sidecars` (ISCE WGS84 DEM XML and VRT), `orbits` (EOF files), `aux` (ISCE calibration files) and a positive `min_free_bytes` capacity floor. Each local file entry supplies `path` relative to the input JSON and `sha256`. Alternatively, supply a public HTTPS `url`, explicit `filename`, and pinned `sha256`. Use an ISCE WGS84 DEM with matching sidecars and relocatable references. Use `python scripts/resolve_asf_orbit.py SLC_SCENE_ID` to resolve a parent scene's precise ASF orbit URL and filename, then provide the digest to stage that file. Run `python scripts/stage_asf_inputs.py CITY.yaml INPUTS.json outputs/pilot-staging` to validate and stage an approved plan without running co-registration. Each attempt writes its summary and telemetry under `attempts/`. Successful SAFE epochs are published as checksummed checkpoints; resuming the same staging workspace reuses its matching epochs and rejects changed inputs. Use explicit `B0` and the dense SBAS network on the approved city configuration. The runner writes the SAFE acquisition manifest and the topsStack radar-coordinate stack manifest. Install `burst2safe` in the staging Python environment for separate ASF transfer and SAFE assembly telemetry; this path was verified with `burst2safe 2.0.3` and `aiohttp 3.14.5`, and live authenticated `split_staging` telemetry is archived in [MOD-02 Ahmedabad sample](docs/evidence/ph08/mod02_split_staging_sample/cost_ledger.csv). The full 61-epoch, 230-pair Delhi NCR `B0` baseline is complete ([PH-04 evidence](docs/evidence/ph04/stage3_summary.json)). [ASF burst2safe](https://github.com/ASFHyP3/burst2safe/blob/develop/README.md) · [ISCE2 topsStack](https://github.com/isce-framework/isce2/blob/main/contrib/stack/topsStack/README.md) Each run has a fresh workspace. An explicitly pre-staged coregistered stack is reported as `warm_coreg` after its complete file inventory and checksums are verified. `--force-cold-cache` requires inputs from which processing can start without reusing that stack. Cache labels describe pipeline state; OS caching is outside their scope.

---

An input plan can provide an ordered `dem_candidates` list in place of top-level `dem` and `dem_sidecars`. Each entry declares a unique `source`, verified coverage in WGS84 `bounds_wsen`, and the same checksum-pinned `dem` and `dem_sidecars` fields as the explicit form. Supply prepared ISCE WGS84 ellipsoid-height products. The planner takes the first source that covers the entire AOI, records its name, and stages only that source. Raw tile discovery and vertical-datum conversion are separate preparation steps.

Discover the raw GLO-30 keys offline with `python scripts/prepare_dem.py CITY.yaml --list-tiles`. Use the same `--bounds WEST SOUTH EAST NORTH` for discovery and preparation when the DEM needs to cover a wider burst footprint. The bounds must include the full city AOI.

```sh
python scripts/prepare_dem.py CITY.yaml --sources SOURCES.json --cache RAW_CACHE --output NEW_DEM_BUNDLE
```

`SOURCES.json` lists the approved GLO-30 TIFFs and `us_nga_egm08_25.tif` under `dem_sources`, with a filename, public HTTPS URL, and SHA-256 for each. Preparation uses the cache by default. Add `--fetch` only when acquisition of missing pinned sources is approved. Use the CPU GDAL and ISCE2 environment. Preparation mosaics to the requested one-arcsecond window, adds EGM2008 geoid undulations to orthometric heights, and rejects missing coverage. The new bundle contains the checksummed DEM, ISCE XML, VRT, and source and processing provenance. When copying the provenance record's `candidate` into an input plan, make its file paths relative to that plan or use absolute paths. Keep the DEM bundle at its prepared location so the ISCE XML resolves the raw raster. [GLO-30 tile layout](https://copernicus-dem-30m.s3.amazonaws.com/readme.html) · [Copernicus height datums](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM.html)

To inspect local B0 staging metadata without downloads or processing, use the approved local plan with its `staged_safe_dir`:

```sh
python scripts/run_pipeline.py configs/cities/delhi_ncr.yaml configs/experiments/baseline_b0.yaml --input-manifest /path/to/local-plan.json --check-staged
```

This checks the plan, checkpoint granule IDs, SAFE manifest presence, and free-space floors. The normal runner verifies file checksums and processing tools. Start it without `--check-staged` after PH-01 through PH-03 are complete, the pilot is staged, and processing scratch capacity is verified.

Ahmedabad and Kolkata have catalog-backed YAML candidates under `configs/proposals/` describing `PH-02` audit areas and windows, with SAR coherence reference screening performed during `PH-08`.

### Running Sweeps, Scaling, Gate Evaluation, Map Exports, and Integration Checks

```sh
# 1. Execute D3 lever sweeps through the shared runner (MOD-07)
python scripts/run_sweep.py configs/cities/delhi_ncr.yaml configs/experiments/baseline_b0.yaml \
  configs/sweeps/delhi_ncr_d3.yaml --input-manifest /path/to/staged_coreg_input_manifest.json \
  --output-dir outputs/sweeps --resume

# 2. Plan and compile PH-07 stack-length scaling curve (N=15/30/45/61)
python scripts/plan_scaling_curve.py configs/cities/delhi_ncr.yaml configs/experiments/baseline_b0.yaml \
  /path/to/staged_coreg_input_manifest.json outputs/scaling_curve
python scripts/compile_ph07_scaling.py outputs/scaling_curve/scaling_plan.json outputs/del05_scaling \
  --baseline-warm-dir /path/to/b0_warm --baseline-cold-dir /path/to/b0_cold

# 3. Evaluate completed runs against the locked DEC-12 quality gate (MOD-08)
python scripts/run_ph07_sweep_eval.py --city-config configs/cities/delhi_ncr.yaml \
  --gate-config configs/gates/quality_gate.yaml --b1-config configs/evaluation/b1_hotspots.yaml \
  --baseline-dir /path/to/b0_bundle --output-dir outputs/eval --candidate-dirs /path/to/D3-001

# 4. Compile PH-08 multi-city leave-one-city-out transfer matrix (DEL-06)
python scripts/compile_ph08_transfer.py outputs/ph08_transfer --city-eval-json /path/to/gate_verdict.json

# 5. Export geocoded GeoTIFFs (EPSG UTM), figures, Pareto plot, and X2 CGWB overlay (MOD-09)
python scripts/export_map_bundle.py /path/to/deformation_manifest.json outputs/maps \
  --city configs/cities/delhi_ncr.yaml --eval-json outputs/eval/gate_verdict.json \
  --cgwb-wells-json /path/to/cgwb_wells.json --evaluation-grade B

# 6. Run INT-1..INT-4 release & repository hygiene checks
python -m dhara_drishti.integration --city-config configs/cities/delhi_ncr.yaml \
  --experiment-config configs/experiments/baseline_b0.yaml --eval-json outputs/eval/gate_verdict.json \
  --out-dir outputs/int3_verify
python scripts/verify_int4_release.py --city-manifest /path/to/deformation_manifest.json \
  configs/cities/delhi_ncr.yaml B --out-dir outputs/int4_release --eval-json outputs/eval/gate_verdict.json
```

### Frontend Dashboard (`frontend/`)

Visit `/deformation` for the [advanced mapping workspace](docs/PROD03_MAPPING.md). The frontend prebuild and predev steps verify four published Delhi B0 GeoTIFFs and generate sparse tiles. The first build needs network access to GitHub Releases. Cached, verified inputs support subsequent offline builds. Generated products stay outside git.

Visit `/` for the public introduction (`Explore map` CTA, locality/coordinate quick search, legend, and study limits), `/dashboard` for the overview, `/deformation` for interactive map & PDF/HTML/CSV selection briefs, `/compare` for strict product-tier multi-city & locality comparisons, `/processing` for guarded `MOD-07` job planning, or `/settings` for preferences and device-local location watch-lists. See the [frontend guide](docs/FRONTEND_REDESIGN.md) for routes, evidence limits, and browser tests.

```sh
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
npm run dev
```

The built-in **Ask Dhara** research assistant (`/api/chat`) works out of the box with zero API keys using a server-side deterministic verified knowledge engine (`verified-kb`). Optional Gemini or OpenAI can rank approved citations. The verified engine still writes the answer. To enable ranking, set a server-side key in `frontend/.env.local` (or Vercel project environment variables; never use `NEXT_PUBLIC_`):

```sh
# Optional external LLM provider (otherwise verified-kb runs automatically)
# GEMINI_API_KEY=your_gemini_api_key_here
# DHARA_GEMINI_MODEL=gemini-2.5-flash
# OPENAI_API_KEY=your_openai_api_key_here
```

### Optional Live Data, PostGIS/Redis & Guarded CPU Runner API (`src/dhara_drishti/api/`)

See the [Processing Centre runbook](docs/PROCESSING_ACCEPTANCE.md) to run the bounded synthetic example, verify LOS output or restore job history.

While the frontend runs standalone on static verified artifacts, you can optionally run the FastAPI service for live spatial queries, bilingual `pdf`/`html`/`markdown`/`csv` selection briefs, optional PostGIS/Redis persistence (`[db]` extra + `docker compose --profile db up`), and Bearer-token-guarded `/processing` CPU execution (`MOD-07`):

```sh
python -m pip install --no-deps -e ".[api]"
DHARA_RUNNER_TOKEN=replace_with_random_secret python scripts/run_api_server.py --host 127.0.0.1 --port 8000
```

Opt-in `REC-3.6` completed scratch cleanup (after `run_summary.json` records `COMPLETED` verified outputs; leaves `B0` config hash invariant):

```sh
python scripts/prune_scratch.py /path/to/completed_run_dir --dry-run
```

See [API, Security & Deployment Runbook](docs/DEPLOYMENT_AND_API.md) and [`Dockerfile.api`](Dockerfile.api) for endpoints, RBAC permissions, recovery drills, and third-party licence notices.

## 11. Team Members

- **Yash Mishra** (`WS-B`) — Interferometry, deformation estimation, optimisation experiments (`MOD-05`, `MOD-06`, `MOD-07` sweeps)
- **Sohan** (`WS-A`) — Data acquisition, preprocessing, baseline pipeline (`MOD-01`–`MOD-04`, `MOD-07` `B0` core)
- **Saksham** (`WS-C`) — Evaluation, reference data, GNSS validation, cross-city analysis (`MOD-08`)
- **Shivani** (`WS-D`) — Mapping, visualisation, cost accounting, integration (`MOD-09`, `INT-1`–`INT-4`)

Primary workstream and module allocations are confirmed (`DEC-17`), with temporary `M1`/backup review delegation in `DEC-18` and `PH-08` execution handover to `WS-B` (`DEC-20`, while `WS-C` retains evaluation). See [Team and Tasks](docs/TEAM_AND_TASKS.md) and [PH-08 Handover](docs/PH08_HANDOVER.md).

---

## 12. Current Project Status

- **Completed (`PH-01`–`PH-07`, `PH-09`–`PH-10`):** CPU environment (`M1`), catalog/CGWB/GNSS audits (`M2`), 61-epoch Delhi NCR pilot staging (`M3`), 230-pair `B0` baseline (`M4`, `934,462` valid pixels, `-87.26 mm/yr` peak `LOS`), `PH-05` `B1` check (`PASS`, `sigma_stable = 3.824 mm/yr`), `PH-06` `SNAPHU` bottleneck diagnosis & locked `DEC-12` gate (`M6`), **`PH-07` full sweep evaluation (`M7`: `0/9` `D3-001`–`D3-009` pass locked gate; `B0` scaling `T ~ N^0.7654`)**, `MOD-09` GeoTIFFs (`ph04-b0-delhi-v1`), `REC-6.1` Delhi `X1` NISAR L-band `GUNW` spatial cross-check ([`x1_nisar_delhi_crosscheck.json`](docs/evidence/ph09/x1_nisar_delhi_crosscheck.json), `100.0%` overlap, `r=-0.0155`), `REC-6.2` OSM rail/metro proximity & Open-Meteo `2021–2022` hydromet screening overlays (`src/dhara_drishti/mapping/proximity.py`), `REC-6.3` [`docs/COMPREHENSION_PROTOCOL.md`](docs/COMPREHENSION_PROTOCOL.md), PDF/CSV/STAC deliverables + `INT-4` hygiene checks (`M9`–`M10`).
- **Bounded `PH-08` Cross-City & Multi-Proxy Results:** Independent `B2` COMET-LiCSAR checks completed for Delhi `027A` (`r=0.9748` across `526` `500 m` blocks -> **Validation Grade B multi-proxy**, still zero 2021–2022 GNSS) and Kolkata `012A` (`94` pairs, `20,039` px), CGWB well-depth audit documented ([`cgwb_well_depth_audit.json`](docs/evidence/ph08/cgwb/cgwb_well_depth_audit.json)), and Ahmedabad (`Descending Track 34`) passed zero-code-change 3-epoch `ISCE2+SNAPHU+MintPy` screening (`AMD-REF-01` `tcoh=0.9941` locked in [`configs/cities/ahmedabad.yaml`](configs/cities/ahmedabad.yaml)). Full 58/61-epoch Ahmedabad/Kolkata ASF SLC downloads remain explicitly deferred due to external Earthdata CDN throttling (`~5–20 KB/s`).

See [Project Status](docs/PROJECT_STATUS.md) for the complete status summary and unresolved-items register.

---

## 13. Future Development Direction

With `PH-01`–`PH-07`, `PH-09`–`PH-10`, Delhi/Kolkata `B2` COMET-LiCSAR checks, CGWB depth audit, and Ahmedabad 3-epoch Track 34 screening verified and archived, future work centers on provisioning higher-bandwidth ASF/CDSE burst access to run full 58/61-epoch `B0` stacks for Ahmedabad and Kolkata, evaluating optional `X1` NISAR `GUNW` overlays, and executing dedicated steep-gradient/landslide protocols for Jharia and Sikkim.
