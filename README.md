# Dhara-Drishti

> **Project Phase:** Documentation Foundation Complete — Ready for `PH-01` (Repository & Environment Setup) | **Code Implementation:** Not Started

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

At the same time, transferring North American or global workflows directly to India carries specific technical constraints verified in our initial research:

- Sentinel-1 coverage over India follows a single-satellite **12-day nominal cadence with unrecovered gaps**, not a 6-day dual-satellite repeat.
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

1. **Delhi NCR** — `PROPOSED` provisional pilot city (burst-cropped Southwest Delhi / Kapashera–Dwarka–Faridabad corridor, with **Ahmedabad** as backup), pending live Sentinel-1 gap audits, GNSS overlap checks (`DELH`), and team approval in `PH-03`.
2. **Kolkata** — Mandatory cross-city test of `mm/yr` sensitivity and deltaic C-band coherence limits (`PH-08`).
3. **Ahmedabad** — Mandatory semi-arid urban test and designated backup pilot (`PH-08`).

All three cities are configured via YAML profiles rather than hardcoded paths so additional Indian cities can be onboarded later.

---

## 5. Planned Capabilities (`PROPOSED` — Not Yet Implemented)

- Configuration-driven city definitions (AOI geometry, track parameters, study period, processing levers).
- Reproducible conventional baseline runner (`B0`) with recursive CPU, memory, and 3-tier disk telemetry.
- Controlled cost-versus-quality experiment harness enforcing pre-registered quality gates.
- Geocoded line-of-sight (LOS) deformation-rate maps (targeting mm/yr where supported) paired with formal uncertainty and quality/coherence masks.
- Independent validation checks (stable-area residuals, published hotspot cross-checks, ascending/descending consistency where supported, UNR GNSS checks where time-overlapping, and optional CGWB groundwater context).
- Cross-city transferability reporting (leave-one-city-out evaluation).

*(All listed capabilities are `PROPOSED` or `UNDER EVALUATION`; none are implemented yet.)*

---

## 6. High-Level Architecture Overview (`PROPOSED`)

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

## 7. Technology Stack (`PROPOSED` Provisional Recommendation — Pending Local Verification)

A structured comparison of candidate tools ([Data and Research](docs/DATA_AND_RESEARCH.md#9-technology-stack-evaluation-and-provisional-recommendation-part-3)) establishes the following **research-based provisional stack** (`PROPOSED`, awaiting `PH-01`–`PH-02` laptop installation and 2-burst smoke-test verification):

- **Earth Observation Inputs (`UNDER EVALUATION`):** Copernicus Sentinel-1 IW atomic bursts via `asf_search` (`SLC-BURST`) + `burst2safe` (`BSD-2-Clause`, ~4% full-scene size); optional NISAR L2 `GUNW` cross-check (`X1` post-core).
- **Provisional Local Processing Stack (`PROPOSED`):** `ISCE2` (`topsStack`, `Apache-2.0`, CPU via Linux / Windows WSL2 `conda-forge`) + `SNAPHU` (benchmarking permissive `tophu` `Apache-2.0/BSD-3-Clause` in parallel) -> `MintPy` (`GPL-3.0-or-later`) for SBAS inversion, error screening, and `LOS` velocity + uncertainty estimation.
- **Fallbacks & Switch-Over (`PROPOSED`):**
  - Lightweight CPU fallback: `GMTSAR` (or `PyGMTSAR`) + `MintPy` (`GPL-3.0`).
  - Pre-processed sanity reference / last-resort fallback (`B2`/`D1`): ASF `HyP3` Multi-Burst InSAR (`8,000` free credits/mo) or COMET `LiCSAR` + `LiCSBAS`.
  - Phase-linking switch-over (`D2`, triggered only if `PH-06` profiling warrants): `ISCE3` (`COMPASS` CPU) + `Dolphin` + `Dolphin2MintPy`.
- **Compute Target (`CONFIRMED`):** Laptop-first, CPU-only execution (`conda-forge` on Linux or Windows WSL2). No dedicated GPU is required; cloud VMs remain optional only if profiling demonstrates laptop infeasibility.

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
│   ├── gates/              # Locked quality-gate config (quality_gate.yaml)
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
│   └── evidence/           # Verified PH-02..PH-06 JSON/CSV metrics and manifests
├── scripts/                # Pipeline, sweep, evaluation, map-export, and INT-4 CLIs
├── src/dhara_drishti/      # Implemented MOD-01..MOD-09 & integration packages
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

For this mode, the JSON supplies `mode: asf_tops_stack`, chronological `burst_groups` (one list of exact ASF granule IDs per epoch, same contiguous footprint, one subswath and polarization), `dem`, `dem_sidecars` (ISCE WGS84 DEM XML and VRT), `orbits` (EOF files), `aux` (ISCE calibration files) and a positive `min_free_bytes` capacity floor. Each local file entry supplies `path` relative to the input JSON and `sha256`. Alternatively, supply a public HTTPS `url`, explicit `filename`, and pinned `sha256`. Use an ISCE WGS84 DEM with matching sidecars and relocatable references. Use `python scripts/resolve_asf_orbit.py SLC_SCENE_ID` to resolve a parent scene's precise ASF orbit URL and filename, then provide the digest to stage that file. Run `python scripts/stage_asf_inputs.py CITY.yaml INPUTS.json outputs/pilot-staging` to validate and stage an approved plan without running co-registration. Each attempt writes its summary and telemetry under `attempts/`. Successful SAFE epochs are published as checksummed checkpoints; resuming the same staging workspace reuses its matching epochs and rejects changed inputs. Use explicit `B0` and the dense SBAS network on the approved city configuration. The runner writes the SAFE acquisition manifest and the topsStack radar-coordinate stack manifest. Install burst2safe in the staging Python environment for separate ASF transfer and SAFE assembly telemetry. This path was verified with burst2safe 2.0.3 and aiohttp 3.14.5. The ledger records received encoded response-body bytes for burst payload requests and counts cached auxiliary verification as compute. The standalone CLI fallback reports combined staging time and leaves transfer time and bytes unknown. The reduced real-data unwrap and MintPy handoff are verified. Full-pilot B0 acceptance remains pending. [ASF burst2safe](https://github.com/ASFHyP3/burst2safe/blob/develop/README.md) ? [ISCE2 topsStack](https://github.com/isce-framework/isce2/blob/main/contrib/stack/topsStack/README.md) Each run has a fresh workspace. An explicitly pre-staged coregistered stack is reported as `warm_coreg` after its complete file inventory and checksums are verified. `--force-cold-cache` requires inputs from which processing can start without reusing that stack. Cache labels describe pipeline state; OS caching is outside their scope.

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

### Running Sweeps, Gate Evaluation, Map Exports, and Integration Checks

```sh
# 1. Execute D3 lever sweeps through the shared runner (MOD-07)
python scripts/run_sweep.py configs/cities/delhi_ncr.yaml configs/experiments/baseline_b0.yaml \
  configs/sweeps/delhi_ncr_d3.yaml --input-manifest /path/to/staged_coreg_input_manifest.json \
  --output-dir outputs/sweeps --resume

# 2. Evaluate completed runs against the locked DEC-12 quality gate (MOD-08)
python scripts/run_ph07_sweep_eval.py --city-config configs/cities/delhi_ncr.yaml \
  --gate-config configs/gates/quality_gate.yaml --b1-config configs/evaluation/b1_hotspots.yaml \
  --baseline-dir /path/to/b0_bundle --output-dir outputs/eval --candidate-dirs /path/to/D3-001

# 3. Export geocoded GeoTIFFs (EPSG UTM), figures, Pareto plot, and X2 CGWB overlay (MOD-09)
python scripts/export_map_bundle.py /path/to/deformation_manifest.json outputs/maps \
  --city configs/cities/delhi_ncr.yaml --eval-json outputs/eval/gate_verdict.json \
  --cgwb-wells-json /path/to/cgwb_wells.json --evaluation-grade C

# 4. Run INT-1..INT-4 release & repository hygiene checks
python -m dhara_drishti.integration
python scripts/verify_int4_release.py --city-manifest /path/to/deformation_manifest.json \
  configs/cities/delhi_ncr.yaml C --out-dir outputs/int4_release --eval-json outputs/eval/gate_verdict.json
```

## 11. Team Members

- **Yash Mishra** (`WS-B`) — Interferometry, deformation estimation, optimisation experiments (`MOD-05`, `MOD-06`, `MOD-07` sweeps)
- **Sohan** (`WS-A`) — Data acquisition, preprocessing, baseline pipeline (`MOD-01`–`MOD-04`, `MOD-07` `B0` core)
- **Saksham** (`WS-C`) — Evaluation, reference data, GNSS validation, cross-city analysis (`MOD-08`)
- **Shivani** (`WS-D`) — Mapping, visualisation, cost accounting, integration (`MOD-09`, `INT-1`–`INT-4`)

Primary workstream and module allocations are confirmed (`DEC-17`), with temporary `M1`/backup review delegation in `DEC-18` and `PH-08` execution handover to `WS-B` (`DEC-20`, while `WS-C` retains evaluation). See [Team and Tasks](docs/TEAM_AND_TASKS.md) and [PH-08 Handover](docs/PH08_HANDOVER.md).

---

## 12. Current Project Status

- **Completed (`PH-01`–`PH-06`):** CPU environment (`M1`), live catalog/smoke/CGWB/GNSS audits (`M2`), 61-epoch Delhi NCR pilot staging (`M3`), reproducible 230-pair conventional `B0` baseline (`M4`, `934,462` valid pixels, `-87.26 mm/yr` peak `LOS`), `PH-05` `B1` sanity check (`PASS`, `sigma_stable = 3.824 mm/yr`), and `PH-06` `SNAPHU` bottleneck diagnosis + locked `DEC-12` quality gate (`M6`).
- **In Progress (`PH-07`–`PH-08`):** Delhi NCR `D3` parameter sweeps (`configs/sweeps/delhi_ncr_d3.yaml`), `B0` stack-length scaling curve (`N=15/30/45/61`), and `PH-08` multi-city execution for Ahmedabad and Kolkata (`DEC-20`).
- **Queued (`PH-09`–`PH-10`):** Multi-city `MOD-09` map bundles + optional `X2` CGWB overlays (`DEL-06`/`DEL-07`) and final `PH-10` test/documentation release audit (`DEL-08`).

See [Project Status](docs/PROJECT_STATUS.md) for the complete status summary and unresolved-items register.

---

## 13. Future Development Direction

After `PH-01` setup and `PH-02`–`PH-03` live verification and team sign-offs, Dhara-Drishti will build and profile the pilot `B0` baseline (`PH-04`–`PH-06`), execute controlled cost-lever sweeps (`PH-07`), evaluate cross-city transfer across Delhi NCR, Ahmedabad, and Kolkata (`PH-08`), and—only if core coverage passes—consider up to two optional differentiators: a NISAR L-band spatial cross-check (`X1`) and a CGWB groundwater overlay (`X2`).
