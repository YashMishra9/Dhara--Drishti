# DOC02 — System Architecture

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.4 | **Status:** `IMPLEMENTED` (`MVB` Tiers 1–2 Verified on Delhi `B0`; Tier 4 `D3` Sweeps Active in `PH-07`) | **Last Updated:** 2026-12-12

---

## 1. Architecture Overview

Dhara-Drishti is designed around **one shared, configuration-driven geospatial processing architecture** supporting two execution modes without duplicating pipelines:

1. **Conventional Baseline Mode (`B0`):** Executes an un-optimised, community-standard multi-temporal workflow (provisionally `SBAS` via `burst2safe -> ISCE2 topsStack -> MintPy`, pending `PH-01`–`PH-03` verification) and records stage-by-stage CPU, memory, and storage costs.
2. **Budgeted Experiment Mode (`D3`):** Executes controlled parameter variations ("cost levers") through the **same** components (`ARC-01`–`ARC-10`) to measure computational savings paired with output-quality deltas against `B0`.

### 1.1 Architectural Layering & Deferral Classification (`PART 6`)

Not every candidate algorithm or correction is required to launch the initial baseline (`PH-04`). The system explicitly separates components into five tiers:

| Layer | Classification | Components Included | When Activated |
|---|---|---|---|
| **Tier 1: Required Conceptual Stages** | **Minimum Viable Baseline (`MVB`)** | `ARC-01` Config, `ARC-02` Acquisition/Staging, `ARC-03` Prep & Co-registration, `ARC-04` Network & Interferograms/Coherence, `ARC-05` Unwrapping, `ARC-06` Inversion & LOS Velocity/Uncertainty, `ARC-08` GeoTIFF Export, `ARC-09` Evaluation, `ARC-10` Stage Profiler | `PH-01`–`PH-05` (`B0` Milestone) |
| **Tier 2: Candidate Processing Methods** | **Research-Backed Provisional Stack (`PROPOSED`)** | Primary: `asf_search` + `burst2safe`, `ISCE2` (`topsStack`), `SNAPHU` (benchmarking permissive `tophu`), `MintPy`. Fallback: `GMTSAR` + `MintPy` or `HyP3` + `MintPy`. Switch-over: `ISCE3 COMPASS` + `Dolphin` | Provisional lock in `PH-02` after local laptop smoke test |
| **Tier 3: Optional Corrections** | **Deferred Unless Justified** | Cross-burst `ESD` (only if stitching multiple bursts), adaptive Goldstein phase filtering, DEM residual correction, ERA5/`PyAPS` tropospheric correction, `MintPy` phase-closure / MST bridging | Evaluated cleanly in `PH-05`/`PH-07`; never bloats `MVB` unless needed for `B1` plausibility |
| **Tier 4: Experimental `D3` Cost Levers** | **Strictly Post-Baseline** | Sparse long-baseline network pruning, coarse spatial multilooking/posting, aggressive pre-unwrap coherence masking, tighter AOI cropping, `ps_only` vs. `ps_ds`, or `D2` mini-stack size | `PH-07` ONLY (after `PH-06` gate lock) |
| **Tier 5: Toolchain-Dependent & External Integrations** | **Optional / Decoupled** | `burst2safe` SAFE repackaging, `Dolphin2MintPy` bridge, dual-geometry (`asc + desc`) vertical decomposition, `X1` NISAR spatial cross-check, `X2` CGWB groundwater overlay | `B1`/`B2` in `PH-05`; `X1`/`X2` strictly post-core in `PH-09` |

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Control["Control & Provenance Plane"]
        ARC01["ARC-01: Study-Area & Budget Config Plane"]
        ARC10["ARC-10: Telemetry, Profiling & Provenance Store"]
    end

    subgraph Orchestration["Execution Plane"]
        ARC07["ARC-07: Pipeline & Budget Sweep Orchestrator"]
    end

    subgraph DataProcessing["Core Processing Plane (Candidate InSAR Workflow)"]
        ARC02["ARC-02: Data Acquisition & Catalog Gateway"]
        ARC03["ARC-03: Data Prep & Co-registration"]
        ARC04["ARC-04: Interferogram & Coherence Engine"]
        ARC05["ARC-05: Phase Filtering & Unwrapping"]
        ARC06["ARC-06: Time-Series & Deformation Estimator"]
    end

    subgraph OutputsEval["Output & Evaluation Plane"]
        ARC08["ARC-08: Map & Overlay Generator"]
        ARC09["ARC-09: Validation & Quality-Gate Engine"]
    end

    ARC01 --> ARC07
    ARC07 --> ARC02
    ARC02 --> ARC03
    ARC03 --> ARC04
    ARC04 --> ARC05
    ARC05 --> ARC06
    ARC06 --> ARC08
    ARC06 --> ARC09
    ARC09 --> ARC08
    ARC02 -.-> ARC10
    ARC03 -.-> ARC10
    ARC04 -.-> ARC10
    ARC05 -.-> ARC10
    ARC06 -.-> ARC10
    ARC07 -.-> ARC10
    ARC09 -.-> ARC10
```

---

## 3. Major System Components (`ARC-01` – `ARC-10`)

Each identifier below is unique across the project and maps directly to software modules in [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md).

### `ARC-01` — Study-Area and Budget Configuration Control Plane (`IMPLEMENTED`)
- **Purpose:** Single source of truth for city geometries, pipeline lever settings, and pre-registered quality gates.
- **Responsibilities:** Parse and validate `CityConfig`, `PipelineConfig`, and `GateConfig`; compute deterministic configuration SHA hashes prior to data staging or compute.
- **Inputs:** Versioned YAML/JSON city profiles, experiment presets, gate specs.
- **Outputs:** Validated `RunConfig` object and immutable config SHA hash.
- **Dependencies:** None.
- **Failure Modes & Recovery:** Invalid AOI bounds, contradictory geometry/track settings, invalid coherence bounds -> fail loudly prior to acquisition or processing.

### `ARC-02` — Satellite and Auxiliary Data Acquisition Gateway (`IMPLEMENTED`)
- **Purpose:** Query, gap-audit, checksum-verify, and stage SAR inputs, orbits, DEMs, and auxiliary validation/context data.
- **Responsibilities:** Query ASF DAAC / CDSE inventories, report 12-day acquisition gaps, stage atomic Sentinel-1 bursts (`asf_search` + `burst2safe` ~4% scene size), fetch precise orbits and DEM, and stage optional external checks (`B1`, `B2`, `DELH` GNSS, `CGWB`, optional `NISAR`). Separate download wall-clock time strictly from local compute time.
- **Inputs:** `RunConfig` (`ARC-01`).
- **Outputs:** `acquisition_manifest.json` + `InputManifest` pointing to staged SAFE bursts/granules, DEM, orbits, and auxiliary datasets.
- **Dependencies:** `ARC-01`, `ARC-10`.
- **Failure Modes & Recovery:** Archive timeouts, expired Earthdata/CDSE credentials, corrupt zip/burst payloads, Indian acquisition gaps -> exponential retry on transient errors, checksum abort on corruption, explicit gap logging without silent interpolation.

### `ARC-03` — Data Preparation and Co-registration Subsystem (`IMPLEMENTED`)
- **Purpose:** Align all secondary SAR epochs sub-pixel onto one geometric reference grid cropped strictly to the city AOI + stable reference border.
- **Responsibilities:** Extract/verify study bursts, apply precise orbits and DEM intersection, execute geometric back-geocoding and (when stitching multiple contiguous bursts) cross-burst `ESD`, and output radar geometry lookup tables.
- **Inputs:** `InputManifest` (`ARC-02`), `RunConfig` (`ARC-01`).
- **Outputs:** `CoregStackManifest` (co-registered SLC stack, lat/lon/elevation/incidence LUTs, co-registration residual QC).
- **Dependencies:** `ARC-01`, `ARC-02`, `ARC-10`.
- **Failure Modes & Recovery:** Co-registration divergence on long baselines, DEM voids, insufficient NVMe scratch space -> pre-flight disk check, inspect offset residuals, fail early with backend `stderr`.

### `ARC-04` — Interferogram Generation and Coherence Estimation Subsystem (`IMPLEMENTED`)
- **Purpose:** Build the interferometric pair graph and compute wrapped differential interferograms and spatial coherence.
- **Responsibilities:** Construct baseline network (`B0` conventional dense/SBAS graph vs. `PH-07` sparse/long-baseline levers), remove flat-Earth and topographic phase, apply configurable spatial multilooking/posting, and compute pair-wise coherence ($\gamma \in [0, 1]$).
- **Inputs:** `CoregStackManifest` (`ARC-03`), `RunConfig` (`ARC-01`).
- **Outputs:** `PairNetwork` edge list + wrapped differential interferograms and spatial coherence rasters.
- **Dependencies:** `ARC-01`, `ARC-03`, `ARC-10`.
- **Failure Modes & Recovery:** Disconnected pair graph from missed Indian 12-day passes, severe monsoon/deltaic decorrelation -> run graph connectivity check (`rank = N - 1` verify) before generating interferograms.

### `ARC-05` — Phase Filtering, Masking, and Unwrapping Subsystem (`IMPLEMENTED`)
- **Purpose:** Optionally suppress phase noise, apply reliability masks, and resolve $2\pi$ phase ambiguities into continuous unwrapped phase.
- **Responsibilities:** Apply optional adaptive filtering (only where beneficial without smearing steep hotspots), apply coherence/water masking prior to unwrapping (`PH-07` compute lever), and execute 2D/3D unwrapping (`SNAPHU` default in `ISCE2`, evaluating permissive `tophu`/`spurt` or fallback `icu`).
- **Inputs:** Wrapped interferograms + coherence (`ARC-04`), `RunConfig` (`ARC-01`).
- **Outputs:** `UnwrappedStackManifest` (unwrapped phase stack, connected-component masks, unwrapping convergence/failure logs).
- **Dependencies:** `ARC-01`, `ARC-04`, `ARC-10`.
- **Failure Modes & Recovery:** CPU/RAM spike or unwrapping timeout on large frames (`RSK-01` hypothesis), spatial $2\pi$ unwrapping jumps across low-coherence river/vegetated corridors -> tile unwrapping (`SNAPHU` tiles / `tophu`), mask zero-coherence water before unwrapping, log child RSS peaks.

### `ARC-06` — Time-Series Inversion, Correction, and Deformation Estimator (`IMPLEMENTED`)
- **Purpose:** Invert unwrapped interferograms into calibrated displacement histories, `LOS` deformation velocities (`mm/yr`), and formal fit uncertainty.
- **Responsibilities:** Verify network connectivity, select/screen stable reference region/point, run SBAS/weighted least-squares inversion (`MintPy`), optionally run phase-closure / MST bridging (`PH-05`/`PH-07`), optionally evaluate DEM-residual and atmospheric correction (`PyAPS`/ERA5), and compute `LOS` velocity (`mm/yr`) + formal standard error (`mm/yr`). Dual-geometry vertical decomposition runs **only** if both ascending and descending tracks pass `PH-02` completeness and overlap rules.
- **Inputs:** `UnwrappedStackManifest` (`ARC-05`), geometry LUTs (`ARC-03`), `RunConfig` (`ARC-01`).
- **Outputs:** `DeformationProductManifest` (epoch displacement cube, `LOS` velocity raster, formal velocity std-error raster, temporal coherence / closure mask, reference metadata).
- **Dependencies:** `ARC-01`, `ARC-05`, `ARC-10`.
- **Failure Modes & Recovery:** Singular design matrix, reference pixel inside active subsidence zone, seasonal groundwater aliasing -> check matrix rank, screen reference stability, retain explicit `LOS` metadata.

### `ARC-07` — Pipeline Execution and Budgeted Sweep Orchestrator (`IMPLEMENTED`)
- **Purpose:** Execute both `B0` baseline and `D3` parameter sweeps through one shared pipeline (`ARC-02`–`ARC-06`) while isolating run workspaces.
- **Responsibilities:** Execute single baseline runs (`PH-04`), orchestrate controlled parameter sweeps (`PH-07`), track cold-cache vs. warm-cache execution explicitly, and support optional `D2` compressed-SLC mini-stack routing only if `PH-06` profiling justifies it.
- **Inputs:** `RunConfig` / `SweepConfig` (`ARC-01`).
- **Outputs:** Isolated `ExperimentRunResult` bundles and consolidated `CostLedger`.
- **Dependencies:** `ARC-01`–`ARC-06`, `ARC-10`.
- **Failure Modes & Recovery:** Mid-sweep failure or stale cache contamination -> isolate scratch directories by `(city_id, experiment_id, config_hash)`, mark failed runs `FAILED` (never `PASS`).

### `ARC-08` — Map Generation and Cartographic Export Subsystem (`IMPLEMENTED`)
- **Purpose:** Geocode velocity and uncertainty rasters into standardized GIS products and paired cost-quality figures.
- **Responsibilities:** Reproject outputs to city `UTM` CRS, enforce `NoData` quality masks, embed `LOS`/Vertical geometry & provenance metadata, render map + uncertainty + cost-accuracy bar/Pareto charts, and optionally render `X1` (NISAR spatial check) and `X2` (CGWB well overlay) strictly post-core (`PH-09`).
- **Inputs:** `DeformationProductManifest` (`ARC-06`), `EvaluationReport` (`ARC-09`), optional `X1`/`X2` data (`ARC-02`).
- **Outputs:** `MapBundlePaths` (`velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`, figures).
- **Dependencies:** `ARC-01`, `ARC-06`, `ARC-09`, `ARC-10`.
- **Failure Modes & Recovery:** CRS mismatch across InSAR and CGWB/NISAR layers -> assert CRS reprojection and exact pixel alignment prior to export.

### `ARC-09` — Validation, Benchmarking, and Quality-Gate Subsystem (`IMPLEMENTED`)
- **Purpose:** Align grids, compare `EXP-*` runs against `B0`, run independent checks, evaluate cross-city transfer, and enforce pre-registered quality gates.
- **Responsibilities:** Project `B0` and candidate maps onto identical `UTM` grids, apply strict `NoData` intersection masks, run block-averaged bulk comparison + un-coarsened hotspot peak checks (`Delta_Hotspot`), perform spatially thinned correlation/error statistics, run independent checks (`B1`, `B2`, stable-area floor, `DELH` GNSS if overlapping, `CGWB`), stamp `Validation Grade (A/B/C)`, enforce paired cost-quality serialization, and issue `PASS`/`FAIL` verdicts.
- **Inputs:** Baseline + candidate `ExperimentRunResult` (`ARC-06`/`ARC-07`), `CostLedger` (`ARC-10`), `GateConfig` (`ARC-01`), auxiliary reference data (`ARC-02`).
- **Outputs:** `EvaluationReport` (`PairedEvaluationResult`, `comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv`).
- **Dependencies:** `ARC-01`, `ARC-02`, `ARC-06`, `ARC-10`.
- **Failure Modes & Recovery:** Missing independent GNSS truth, different resolutions between `B0` and `EXP-*` -> apply locked block-averaging & `Grade A/B/C` disclaimers per [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md).

### `ARC-10` — Telemetry, Resource Profiling, and Provenance Store (`IMPLEMENTED`)
- **Purpose:** Record verifiable per-stage CPU, memory, disk, credit, and hardware provenance for every run.
- **Responsibilities:** Measure stage wall-clock seconds, CPU user+system seconds, recursive parent+child process tree peak `RSS`, three-tier disk footprints (`raw download`, `peak scratch`, `retained output`), and external cloud/credit counts; record hardware/OS/WSL2/conda versions and cold/warm cache flags.
- **Inputs:** Stage lifecycle hooks from `ARC-02`–`ARC-09`.
- **Outputs:** `stage_metrics.json`, `hardware_env.json`, `cost_ledger.csv`, `run_summary.json`.
- **Dependencies:** `ARC-01`.
- **Failure Modes & Recovery:** Subprocess binary memory missed by parent process tracking -> poll recursive child PID tree via `psutil`.

---

## 4. Data Flow from Satellite Input to Final Deformation Map

```mermaid
flowchart LR
    RAW["Raw SAR Bursts / Orbits / DEM"] -->|ARC-02 InputManifest| BURST["Staged SAFE Bursts + Staging Manifest"]
    BURST -->|ARC-03 CoregStackManifest| COREG["Co-registered SLC Stack + Geometry LUTs"]
    COREG -->|ARC-04 Network & Coherence| IFG["Wrapped Interferograms + Coherence Rasters"]
    IFG -->|ARC-05 UnwrappedStackManifest| UNW["Masked Unwrapped Phase + Connected Components"]
    UNW -->|ARC-06 DeformationProductManifest| TS["Epoch Displacements + LOS Velocity (mm/yr) + Fit Std Error"]
    TS -->|ARC-09 EvaluationReport| GATE["Paired Cost-Quality Metrics + Grade + Gate Verdict"]
    TS -->|ARC-08 MapBundlePaths| MAP["Geocoded Masked GeoTIFF Maps + Cost-Quality Figures"]
    GATE --> MAP
    PROF["ARC-10 CostLedger & Provenance"] --> GATE
```

### Stage-to-Artifact Transformation Summary

| Stage Transition | Input Data State | Output Data State | Units / Representation | Key Quality Risk |
|---|---|---|---|---|
| `ARC-02 -> ARC-03` | ASF `SLC-BURST` / raw scenes | `InputManifest` (`burst2safe` SAFE + orbits + DEM) | Complex radar backscatter (amplitude + phase) | Indian 12-day gaps; corrupt downloads; wrong orbit track |
| `ARC-03 -> ARC-04` | Unaligned burst SAFEs | `CoregStackManifest` + geometry LUTs | Sub-pixel aligned complex matrices | Azimuth ramps if multi-burst ESD fails; disk exhaustion |
| `ARC-04 -> ARC-05` | Co-registered SLCs | Wrapped differential IFGs + coherence | Phase in $[-\pi, \pi)$ rad; $\gamma \in [0, 1]$ | Temporal decorrelation in vegetation/water; disconnected network |
| `ARC-05 -> ARC-06` | Wrapped IFGs | `UnwrappedStackManifest` + component masks | Continuous relative phase (rad) + integer mask IDs | Unwrapping $2\pi$ cycle jumps; CPU/RAM spike |
| `ARC-06 -> ARC-08/09` | Unwrapped phase stack | `DeformationProductManifest` | `LOS` displacement (`mm`), velocity (`mm/yr`), std error (`mm/yr`) | Reference point bias; LOS $\neq$ vertical; seasonal aliasing |
| `ARC-08` Final | Velocity + uncertainty + gate flags | `MapBundlePaths` + `run_summary.json` | Projected `UTM` GeoTIFFs + paired cost-quality plots | Unmasked extrapolation; missing LOS/grade metadata |

---

## 5. Processing Pipeline: Minimum Viable Baseline vs. Deferred Options (`PART 6`)

| # | Conceptual Stage | Component | `MVB` (Essential for `PH-04`?) | Provisional Method (`PROPOSED`) | Optional / Deferred Aspects (`PH-05` / `PH-07` / `PH-09`) |
|---|---|---|---|---|---|
| **1** | Satellite data acquisition | `ARC-02` | **Required** | `asf_search` (`SLC-BURST`) + `burst2safe` | `HyP3`/`LiCSAR` (`B2`/`D1`); `DELH` GNSS; `CGWB`/`NISAR` (`X1`/`X2`) |
| **2** | Data preparation | `ARC-03` | **Required** | Burst subsetting + DEM + `POEORB` staging | Tighter urban AOI cropping (`crop_mode` lever in `PH-07`) |
| **3** | Co-registration | `ARC-03` | **Required** | `ISCE2` DEM-assisted back-geocoding (`GMTSAR` fallback) | Multi-burst `ESD` only needed if AOI spans $\ge 2$ contiguous bursts (`COMPASS` for `D2`) |
| **4** | Interferogram generation | `ARC-04` | **Required** | Conventional `SBAS` connected pair network | Sparse long-baseline pruning (`PH-07` lever); coarse `multilook_looks` (`PH-07`) |
| **5** | Coherence estimation | `ARC-04` | **Required** | Pair-wise spatial coherence ($\gamma \in [0, 1]$) | Coherence-threshold pre-unwrap masking lever (`PH-07`) |
| **6** | Phase filtering | `ARC-05` | **Optional / Stack Default** | Standard adaptive filter (e.g., Goldstein in `ISCE2`) | Tuning/disabling filter if steep urban gradients smear (`PH-07`) |
| **7** | Phase unwrapping | `ARC-05` | **Required** | `SNAPHU` (benchmarking `tophu` for speed/license) | `spurt` 3D unwrapping (`D2`); aggressive masking prior to unwrapping (`PH-07`) |
| **8** | Time-series processing | `ARC-06` | **Required** | `MintPy` weighted least-squares inversion + stable reference | Phase-closure triplet screening & `bridging` MST (activated if jumps appear in `PH-05`) |
| **9** | Atmospheric correction | `ARC-06` | **Deferred (`Optional`)** | None in strict initial `MVB` until baseline residuals inspected | ERA5/`PyAPS` stratified/weather delay check if `PH-05` shows topography/monsoon correlation |
| **10** | Deformation estimation | `ARC-06` | **Required** | Linear `LOS` velocity (`mm/yr`) + formal fit std error | Seasonal harmonic fit; dual-track (`asc + desc`) vertical decomposition (deferred unless both tracks pass `PH-02`) |
| **11** | Map generation | `ARC-08` | **Required** | Geocoded `UTM` GeoTIFFs + quality masks + cost charts | Optional `X1` NISAR spatial overlay & `X2` CGWB well overlay (`PH-09` post-core) |
| **12** | Validation & evaluation | `ARC-09` | **Required** | `MOD-02` stage costs + `B1` sanity check + stable noise floor | `B2`, `DELH` GNSS comparison, full `PH-07` gate sweep & `PH-08` leave-one-city-out transfer |

### 5.1 Technical Review of Key Processing Assumptions (`PART 6`)

1. **Co-registration & ESD Requirements:** Sentinel-1 IW TOPS scans introduce sharp intra-burst azimuth Doppler ramps. Sub-pixel DEM-assisted geometric co-registration is mandatory (`ISCE2` / `GMTSAR`), whereas **Enhanced Spectral Diversity (`ESD`)** is specifically needed when stitching across burst overlap zones (`>= 2` bursts). If an entire urban corridor fits within a single atomic burst via `burst2safe`, cross-burst ESD overhead disappears—an important laptop-compute detail verified during `PH-02`/`PH-03`.
2. **Phase Filtering & Unwrapping Options:** Adaptive filtering eases unwrapping in noisy margins, but aggressive spectral filtering flattens narrow high-rate subsidence cones (`Kapashera`, `Bopal`). For unwrapping, `SNAPHU` remains the accuracy baseline (subject to its non-commercial Stanford clause, acceptable for e-Yantra student work), while `tophu` (`Apache-2.0/BSD-3-Clause`) offers tiled multi-scale parallel speedups if compatible with `ISCE2`, and `icu` is avoided on vegetated/deltaic terrain (`Kolkata`).
3. **Atmospheric Correction Requirements:** Weather-model tropospheric corrections (`PyAPS`/ERA5) require external reanalysis downloads and add dependencies. Because multi-year Sentinel-1 time series reduce random turbulent delay variance, atmospheric correction is **deferred** from the Minimum Viable Baseline (`MVB`) and evaluated empirically in `PH-05`/`PH-07` only if `B0` residuals over stable topography/monsoon seasons show systematic correlation.
4. **Time-Series Inversion Assumptions:** `SBAS` inversion assumes (i) a fully connected temporal pair graph (verified before `ARC-04` execution given India's 12-day gap risk), (ii) a stable reference region (`v_ref = 0`), and (iii) unwrapped phases consistent across triplets (monitored via `MintPy` phase-closure diagnostics when redundant triangles exist).
5. **Ascending/Descending Decomposition Requirements:** Single-track `LOS` velocity is the baseline deliverable (`DEC-11`). True vertical + east-west decomposition requires dual ascending + descending tracks with overlapping time spans, comparable coherence masks, and common geodetic referencing—deferred until `PH-02` proves dual-track completeness across cities.
6. **External Validation Integrations:** `B1` published studies, `B2` (`HyP3`/`LiCSAR`), `DELH` GNSS, and `X2` (`CGWB`) live exclusively inside `ARC-02`/`ARC-08`/`ARC-09` (`MOD-03`/`MOD-08`/`MOD-09`), never inside core SAR processing (`MOD-04`–`MOD-06`).

---

## 6. Baseline Processing Workflow (`B0`, `B1`, `B2`)

Following the method-agnostic baseline definition in [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md):
- **`B0` (Primary Internal Baseline):** An un-optimised conventional multi-temporal run (`SBAS` provisionally via `burst2safe -> ISCE2 topsStack -> MintPy`) over the fixed study AOI, verified track, and complete valid acquisition catalog for the chosen pilot city (`Delhi NCR [PROPOSED]`), timed end-to-end by `ARC-10`. Specific date bounds, acquisition counts, and postings remain unlocked until `PH-03` inventory checks complete.
- **`B1` (Published Sanity Reference):** Published maps for Delhi NCR (`Garg et al., 2022`), Ahmedabad (`Pandit et al., 2025`), and Kolkata (`Thakur et al., 2026`) verify hotspot location, sign, and velocity scale.
- **`B2` (Optional External Processor Check):** Overlapping `HyP3` Multi-Burst or `LiCSAR` products rule out systematic wrapper bugs.

---

## 7. Optimisation and Configuration Workflow (`D3` Levers & Switch-Over)

Once `PH-06` locks `configs/gates/quality_gate.yaml` and identifies the dominant bottleneck, `ARC-07` executes single-factor and paired sweeps by varying `ARC-01` parameters while keeping all baseline invariants fixed:

| Candidate Lever | Config Parameter (`PROPOSED`) | Compute Stage Targeted | Quality Risk |
|---|---|---|---|
| **Temporal network design** | `network_strategy` (`dense_sbas`, `sparse_long_baseline`, `redundant_k`) | Cuts pair count in `ARC-04`/`ARC-05` | Disconnected network, seasonal aliasing |
| **Spatial posting / multilooking** | `multilook_looks` (`range x azimuth`) | Shrinks pixel count quadratically across `ARC-04`–`ARC-06` | Diluting localized urban subsidence peaks |
| **Pre-unwrap coherence masking** | `pre_unwrap_coherence_min` | Removes noisy pixels before `ARC-05` unwrapping | Fragmented connected components |
| **AOI / burst cropping** | `crop_mode` (`full_frame`, `urban_burst_aoi`) | Shrinks disk, RAM, and CPU across `ARC-03`–`ARC-06` | Losing stable exterior reference area |
| **Scatterer / estimator mode** | `scatterer_mode` (`ps_ds`, `ps_only`, optional `mini_stack_size`) | Targets unwrapping or covariance (`D2` switch-over) | `ps_only` sparsity in deltaic margins |

---

## 8. Output Generation, Evaluation, Storage & Logging

- **Outputs (`ARC-08`):** `MapBundlePaths` exporting `UTM` `velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`, `run_summary.json`, cost-quality figures, and optional post-core `X1`/`X2` overlays.
- **Evaluation (`ARC-09`):** `EvaluationReport` enforcing `UTM` grid alignment, strict `NoData` intersection masks, block-averaged resampling (`EXP` vs coarsened `B0`), fine-grid `Delta_Hotspot` peak checks, spatially thinned statistics, and `Grade A/B/C` validation labeling.
- **Storage & Cache Hygiene (`ARC-02`/`ARC-10`):** Using `asf_search` + `burst2safe` cuts raw downloads by ~95% vs full frames; `ARC-10` still logs raw download GB, peak scratch GB, and retained output GB separately alongside `cold` vs `warm_coreg` run labels.
- **Deployment (`CONFIRMED`):** Linux or Windows **WSL2 (Ubuntu)** CPU execution via `conda-forge`/`mamba` (no mandatory GPU; cloud VM only if `PH-05` proves laptop execution infeasible).

---

## 9. Architecture Questions Status

| ID | Architectural Question | Current Status | Resolution Phase |
|---|---|---|---|
| `ARCH-Q1` | Does `burst2safe -> ISCE2 topsStack -> MintPy` install and run reliably on team laptops (`WSL2`/Linux CPU), or is `GMTSAR + MintPy` fallback needed? | `VERIFIED` (`DEC-09` confirmed; 61-epoch `B0` completed in `4.64 GB` peak RSS) | `PH-01`–`PH-04` (`Complete`) |
| `ARCH-Q2` | Does `tophu` (`Apache-2.0/BSD-3-Clause`) wrap cleanly into `ISCE2`/`MintPy` as a permissive alternative to `SNAPHU`? | `VERIFIED` (`tophu_icu` `r=0.9968`, `tophu_snaphu` `r=0.9999` vs `SNAPHU`, [PH02_UNWRAP_BENCHMARK.md](PH02_UNWRAP_BENCHMARK.md)) | `PH-02` (`Complete`) |
| `ARCH-Q3` | Does phase unwrapping (`ARC-05`) actually dominate laptop CPU time on burst-cropped Indian city stacks? | `VERIFIED` (`filtering_unwrapping` `SNAPHU` = `47.58%` of `27,697.4s` `B0` compute -> `Path A: D3`, [ph06_bottleneck_report.json](evidence/ph06/ph06_bottleneck_report.json)) | `PH-05`–`PH-06` (`Complete`) |
| `ARCH-Q4` | Do ascending + descending Sentinel-1 tracks over Delhi NCR, Kolkata, and Ahmedabad have sufficient gap-free overlap for vertical decomposition? | `VERIFIED` (`DEC-11`: `LOS` single-track primary; Delhi desc track `136` has `108 d` gap & Ahmedabad has no ascending coverage in audit query) | `PH-02`–`PH-03` (`Complete`) |
| `ARCH-Q5` | In Kolkata's vegetated deltaic fringes, how severely does coherence masking or PS-only processing reduce valid-pixel coverage? | `TO VERIFY` (empirical `PH-08` Kolkata execution queued) | `PH-08` |
| `ARCH-Q6` | Do `burst2safe` reconstructed SAFE directories run smoothly through `ISCE2` `stackSentinel.py` for multi-year Indian bursts? | `VERIFIED` (`61`-epoch Delhi NCR `1,046` SAFE files & `3`-epoch Ahmedabad `split_staging` verified) | `PH-02`–`PH-04` (`Complete`) |
