# DOC02 — System Architecture

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.1 | **Status:** `PROPOSED` (Candidate Architecture — Not Yet Implemented) | **Last Updated:** 2026-12-06

---

## 1. Architecture Overview

Dhara-Drishti is designed around **one shared, configuration-driven geospatial processing architecture** supporting two execution modes without code duplication:

1. **Conventional Baseline Mode (`B0`):** Executes a standard full-stack multi-temporal InSAR workflow on a target Indian city and instruments every stage for CPU, memory, and storage cost.
2. **Budgeted Experiment Mode (`D3`):** Executes controlled parameter variations ("cost levers") through the **same** pipeline components to measure cost reductions alongside output-quality deltas against `B0`.

All architecture components (`ARC-01` through `ARC-10`) and processing stages documented below are **`PROPOSED`** and **`UNDER EVALUATION`**. No specific InSAR software engine (`ISCE2`, `ISCE3`/`Dolphin`, `MintPy`, `SNAPHU`/`tophu`, `GMTSAR`, `SNAP`) is locked until verified in `PH-02`.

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

Each component identifier below is globally unique and traces directly to software modules in [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md).

### `ARC-01` — Study-Area and Budget Configuration Control Plane (`PROPOSED`)
- **Purpose:** Single source of truth for city definitions, experiment presets (`B0` vs. budgeted sweeps), and pre-registered quality gates.
- **Responsibilities:** Parse and validate city geometries (AOI polygons/bounding boxes, target CRS, orbit track/direction, date range), lever configurations (network strategy, multilooking factors, coherence threshold, burst subset, scatterer mode), and gate tolerance schemas before compute begins.
- **Inputs:** Versioned YAML/JSON city profiles, experiment manifest templates, gate definitions.
- **Outputs:** Validated immutable run configuration object and deterministic config hash.
- **Dependencies:** None (root configuration layer).
- **Failure Modes & Recovery:** Invalid AOI geometry, missing orbit track, contradictory lever combination (e.g., requesting multi-geometry vertical mode with single track) -> fail fast prior to data download or compute.

### `ARC-02` — Satellite and Auxiliary Data Acquisition Gateway (`PROPOSED`)
- **Purpose:** Discover, filter, verify, and stage satellite imagery, DEMs, orbit ephemerides, and auxiliary validation/context datasets.
- **Responsibilities:** Query external archives (e.g., ASF DAAC, Copernicus CDSE, optional Bhoonidhi/India-WRIS), check acquisition completeness/gaps, enforce AOI/burst-level download filtering where supported, verify file checksums, and separate download timing from processing timing.
- **Inputs:** Validated `ARC-01` study-area and temporal manifest.
- **Outputs:** Local raw scene catalog manifest (`JSON`/`CSV`), staged SAR bursts/granules (or optional ready-made products for `B2`/`D1`), DEM tiles, orbit files, auxiliary reference files.
- **Dependencies:** `ARC-01`, `ARC-10` (telemetry), external archive network/credentials.
- **Failure Modes & Recovery:** Archive outage, Earthdata/CDSE token expiry, partial/corrupted zip downloads, missing Indian acquisitions -> retry with exponential backoff, verify SHA/MD5 integrity, log missing dates explicitly without silent interpolation.

### `ARC-03` — Data Preparation and Co-registration Subsystem (`PROPOSED`)
- **Purpose:** Convert raw satellite granules into geometrically aligned, radiometrically consistent stack inputs cropped to the study AOI.
- **Responsibilities:** Extract target swaths/bursts, apply precise orbit vectors, intersect DEM onto radar geometry (or project geometry lookup tables), perform geometric and enhanced spectral diversity (ESD) / DEM-assisted co-registration of secondary SLCs to a single reference epoch.
- **Inputs:** Raw SLC scenes, orbit ephemerides, DEM, `ARC-01` AOI/burst bounds.
- **Outputs:** Co-registered SLC stack (or burst-cropped co-registered stack), radar-geometry lookup tables (lat/lon/height/incidence angle), co-registration quality diagnostics.
- **Dependencies:** `ARC-01`, `ARC-02`, `ARC-10`.
- **Failure Modes & Recovery:** Co-registration divergence on long temporal baselines, DEM void errors, disk exhaustion from uncropped SLCs -> validate co-registration residuals, fail loudly on corrupted SLC bursts, enforce AOI/burst subsetting early.

### `ARC-04` — Interferogram Generation and Coherence Estimation Subsystem (`PROPOSED`)
- **Purpose:** Construct the interferometric pair graph and compute complex wrapped interferograms and spatial coherence estimates.
- **Responsibilities:** Build temporal/perpendicular baseline network (dense SBAS baseline vs. sparse long-baseline / redundant network levers), compute conjugate complex cross-products with topographic phase removal, apply configurable spatial multilooking/posting, and estimate per-pair coherence (`0` to `1`).
- **Inputs:** Co-registered SLC stack (`ARC-03`), network/multilooking config (`ARC-01`).
- **Outputs:** Pair network graph metadata, wrapped differential interferograms (radians), spatial coherence rasters, spatial geometry metadata.
- **Dependencies:** `ARC-01`, `ARC-03`, `ARC-10`.
- **Failure Modes & Recovery:** Disconnected network components caused by Indian Sentinel-1 acquisition gaps, excessive decorrelation across pairs -> graph connectivity check prior to interferogram computation; emit explicit network-disconnection warning/error.

### `ARC-05` — Phase Filtering, Masking, and Unwrapping Subsystem (`PROPOSED`)
- **Purpose:** Suppress phase noise, mask unreliable pixels, and resolve $2\pi$ phase ambiguities into continuous relative phase surfaces.
- **Responsibilities:** Apply adaptive phase noise filtering (e.g., Goldstein or equivalent, if enabled), enforce coherence-threshold or water/vegetation masking prior to unwrapping (a key `D3` compute lever), and execute 2D/3D spatial-temporal phase unwrapping (e.g., statistical-cost network-flow or multi-scale parallel unwrappers under license review).
- **Inputs:** Wrapped interferograms and coherence rasters (`ARC-04`), masking/unwrapping config (`ARC-01`).
- **Outputs:** Unwrapped interferogram stack, connected-component / validity masks, unwrapping convergence/cost logs.
- **Dependencies:** `ARC-01`, `ARC-04`, `ARC-10`.
- **Failure Modes & Recovery:** Unwrapping timeout or out-of-memory crash on CPU laptop (`RSK-01` hypothesis), spatial unwrapping jump across low-coherence river/vegetated corridors (e.g., Hooghly/Kolkata delta margins) -> enforce valid-pixel coherence masking prior to unwrapping, tile/chunk where supported, log memory peaks.

### `ARC-06` — Time-Series Inversion, Correction, and Deformation Estimator (`PROPOSED`)
- **Purpose:** Convert unwrapped interferograms into calibrated multi-temporal displacement histories, average deformation rates, and uncertainty estimates.
- **Responsibilities:** Perform phase-closure / triplet unwrapping-error detection and mitigation, select/validate stable reference points or region, optionally evaluate/apply topographic-residual DEM error correction and stratified/weather tropospheric screening, invert network pairs into epoch-by-epoch LOS displacements, fit linear/seasonal velocity (`mm/yr` LOS) and per-pixel fit standard error, and (only if dual ascending+descending geometry is available and validated) evaluate vertical/east-west decomposition.
- **Inputs:** Unwrapped phase stack + connected components (`ARC-05`), geometry metadata (`ARC-03`), inversion/correction config (`ARC-01`).
- **Outputs:** Inverted epoch displacement cube, LOS velocity map (`mm/yr`), per-pixel velocity standard error / temporal coherence raster, reference-point metadata, residual diagnostics.
- **Dependencies:** `ARC-01`, `ARC-05`, `ARC-10`.
- **Failure Modes & Recovery:** Rank-deficient network due to disconnected pairs, unstable reference pixel inside subsiding basin, uncorrected $2\pi$ unwrapping bias -> verify network rank before inversion, screen reference pixels against stable geology/residuals, flag closure failures in uncertainty masks.

### `ARC-07` — Pipeline Execution and Budgeted Sweep Orchestrator (`PROPOSED`)
- **Purpose:** Coordinate reproducible single runs (`B0`) and controlled multi-configuration parameter sweeps (`D3`) across `ARC-02`–`ARC-06`.
- **Responsibilities:** Resolve parameter grids (one-factor-at-a-time and paired lever sweeps), manage stage reuse vs. cold-cache clearing (ensuring valid timing comparisons), invoke stage checkpoints, and hand final artifacts to `ARC-08` and `ARC-09`. Also supports the switch-over path (`D2` mini-stack phase-linking knob) if `PH-06` bottleneck diagnosis justifies it.
- **Inputs:** Baseline preset or sweep specification (`ARC-01`).
- **Outputs:** Experiment matrix run ledger, pointers to baseline and candidate output artifacts, consolidated stage resource profiles.
- **Dependencies:** `ARC-01`–`ARC-06`, `ARC-10`.
- **Failure Modes & Recovery:** Interrupted multi-hour sweep, stale cache contamination between runs -> isolate scratch directories per run ID/config hash, mark incomplete runs `FAILED` (never partial `PASS`), support explicit resume flags only for deterministic stages.

### `ARC-08` — Map Generation and Cartographic Export Subsystem (`PROPOSED`)
- **Purpose:** Package calibrated deformation arrays and validation flags into standardized, interpretable geospatial deliverables.
- **Responsibilities:** Geocode radar-grid results to target map projection, apply final uncertainty/coherence/closure quality masks, embed explicit metadata (`LOS` vs `Vertical`, orbit track, date span, reference point, config hash), generate standardized GeoTIFF rasters and comparative cost-versus-quality figures, and (after core deliverables succeed) optionally attach `X1` NISAR spatial cross-check or `X2` CGWB groundwater well overlays.
- **Inputs:** Velocity/uncertainty rasters (`ARC-06`), quality-gate/validation summaries (`ARC-09`), optional `X1`/`X2` data (`ARC-02`).
- **Outputs:** Masked GeoTIFF velocity maps (`mm/yr`), uncertainty GeoTIFFs, static PNG/PDF comparison charts, summary report bundles.
- **Dependencies:** `ARC-01`, `ARC-06`, `ARC-09`, `ARC-10`.
- **Failure Modes & Recovery:** CRS/projection mismatch between InSAR rasters and auxiliary CGWB/published overlays -> enforce explicit CRS transformation and metadata checks before rendering or exporting.

### `ARC-09` — Validation, Benchmarking, and Quality-Gate Subsystem (`PROPOSED`)
- **Purpose:** Quantitatively test output fidelity against `B0`, run independent geophysical sanity checks, evaluate cross-city transferability, and enforce the pre-registered quality gate.
- **Responsibilities:** Compute paired quality metrics (spatial correlation, bias, RMSE vs. `B0`, hotspot precision/recall, valid-pixel coverage using spatially de-correlated sampling), compute independent checks (stable-area noise floor, ascending/descending overlap consistency, published hotspot agreement `B1`, optional `B2` HyP3/LiCSAR check, CGWB temporal/spatial correlation), enforce the rule **"never report cost savings without paired accuracy deltas"**, and render binary `PASS`/`FAIL` gate verdicts.
- **Inputs:** Baseline `B0` products + candidate `EXP-*` products (`ARC-06`), profiler metrics (`ARC-10`), auxiliary validation datasets (`ARC-02`), pre-registered gate config (`ARC-01`).
- **Outputs:** Experiment comparison table, quality-gate verdict report, cross-city leave-one-city-out transfer matrix.
- **Dependencies:** `ARC-01`, `ARC-02`, `ARC-06`, `ARC-10`.
- **Failure Modes & Recovery:** Missing independent GNSS/levelling in target city, unmatched spatial grids -> apply fallback multi-proxy evaluation rules from [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md) and resample on a strictly documented common evaluation mask without claiming ground-truth equivalence.

### `ARC-10` — Telemetry, Resource Profiling, and Provenance Store (`PROPOSED`)
- **Purpose:** Capture verifiable computational cost and execution provenance for every pipeline run.
- **Responsibilities:** Measure per-stage wall-clock duration, CPU user/system time, peak resident set size (RSS), raw download GB, peak scratch GB, retained output GB, and external cloud/credit counts; record CPU model, RAM, Python/library versions, OS, and cold/warm cache state; write structured JSON/CSV logs and immutable run manifests.
- **Inputs:** Stage lifecycle hooks (`start`, `end`, `peak_mem`, `disk_bytes`) from `ARC-02`–`ARC-09`.
- **Outputs:** Per-run telemetry logs, hardware profile snapshot, cost accounting ledger.
- **Dependencies:** `ARC-01`.
- **Failure Modes & Recovery:** Child-subprocess memory not captured by parent process RSS tracker -> instrument full process-tree (`psutil` recursive children or OS resource accounting) so subprocess CLI wrappers (e.g., SNAPHU/ISCE) are accurately measured.

---

## 4. Data Flow from Satellite Input to Final Deformation Map

```mermaid
flowchart LR
    RAW["Raw SAR SLC / Orbits / DEM"] -->|ARC-02 Staging| BURST["AOI/Burst Subsets + Staging Manifest"]
    BURST -->|ARC-03 Co-registration| COREG["Co-registered SLC Stack + Geometry LUTs"]
    COREG -->|ARC-04 Network & Interferometry| IFG["Wrapped Interferograms + Coherence Rasters"]
    IFG -->|ARC-05 Filtering & Unwrapping| UNW["Masked Unwrapped Phase + Connected Components"]
    UNW -->|ARC-06 Inversion & Calibration| TS["Epoch Displacements + LOS Velocity (mm/yr) + Fit Uncertainty"]
    TS -->|ARC-08 Cartographic Export| MAP["Geocoded Masked GeoTIFF Maps + Cost-Quality Figures"]
    TS -->|ARC-09 Validation| GATE["Gate Verdict + Paired Cost-Accuracy Table"]
    PROF["ARC-10 Stage Resource Logs"] --> GATE
    GATE --> MAP
```

### Stage-to-Artifact Transformation Summary

| Stage Transition | Input Data State | Output Data State | Units / Representation | Key Quality Risk |
|---|---|---|---|---|
| `ARC-02 -> ARC-03` | Raw archives (`.zip`/`.SAFE`) | AOI-cropped SLC bursts + orbits + DEM | Complex radar backscatter (amplitude + wrapped phase) | Acquisition gaps; corrupt zip; wrong orbit track |
| `ARC-03 -> ARC-04` | Unaligned bursts | Co-registered SLC stack + lat/lon/DEM LUTs | Sub-pixel aligned complex matrices | Mis-registration ramp on long temporal span |
| `ARC-04 -> ARC-05` | Co-registered SLCs | Wrapped differential interferograms & coherence | Phase in $[-\pi, \pi)$ rad; coherence $\gamma \in [0, 1]$ | Temporal decorrelation in vegetation/water; disconnected network |
| `ARC-05 -> ARC-06` | Wrapped noisy interferograms | Masked unwrapped interferograms | Continuous relative phase (rad) + mask IDs | Unwrapping $2\pi$ integer cycle errors; CPU/RAM spike |
| `ARC-06 -> ARC-08/09` | Unwrapped pair phase | Inverted displacement cube & velocity | LOS displacement (`mm`), velocity (`mm/yr`), std error (`mm/yr`) | Reference point bias; unmodeled atmosphere; LOS $\neq$ vertical |
| `ARC-08` Final | Radar-grid velocity + gate flags | Masked GeoTIFFs + charts + JSON ledger | Projected GIS rasters + cost-quality metadata | Mask mismatch; missing metadata caveats |

---

## 5. Proposed Processing Pipeline (12 Candidate Stages)

The table below details all **12 candidate InSAR workflow stages** (`PROPOSED` / `UNDER EVALUATION`). None of these algorithms or tool implementations have been finalized or executed yet.

| # | Candidate Stage | Component | Purpose & Why Needed | Inputs / Outputs | Cost & Failure Characteristics | Verification / Testing Hook |
|---|---|---|---|---|---|---|
| **1** | **Satellite data acquisition** | `ARC-02` | Locate and download SAR scenes (`SLC`), precise orbits, DEM, and optional external products covering target AOI and date span. | **In:** AOI, track, dates.<br>**Out:** Local raw files + manifest. | Bandwidth/storage bottleneck; India 12-day gaps. Timed **separately** from compute. | Checksum verify; track/date completeness audit against catalog API. |
| **2** | **Data preparation** | `ARC-03` | Decompress, extract relevant IW swaths/bursts, prepare DEM/orbit metadata to avoid processing irrelevant swath areas. | **In:** Raw scenes, DEM, AOI.<br>**Out:** Cropped SLC bursts, staged DEM. | High disk I/O and scratch footprint; wrong burst selection loses city edges. | Assert burst footprint fully covers AOI + stable reference margin. |
| **3** | **Co-registration** | `ARC-03` | Align every secondary acquisition sub-pixel accurately onto one geometric reference grid so phase differences reflect motion/atmosphere rather than geometry shift. | **In:** Cropped SLCs, orbits, DEM.<br>**Out:** Aligned SLC stack + geometry LUTs. | High CPU & disk scratch; mis-registration produces azimuth phase ramps (`TO VERIFY` toolchain on India stacks). | Measure az/rg offset residuals; inspect co-registration coherence. |
| **4** | **Interferogram generation** | `ARC-04` | Pair selected dates and cross-multiply complex SLCs while removing flat-Earth and DEM topographic phase. | **In:** Co-registered SLCs, pair list.<br>**Out:** Wrapped differential interferograms. | Scales with number of pairs $\times$ pixel count (multilooking lever directly shrinks pixel count). | Check pair graph connectivity; verify no zero-filled/corrupted outputs. |
| **5** | **Coherence estimation** | `ARC-04` | Estimate local phase stability ($\gamma \in [0, 1]$) over spatial windows to quantify signal reliability and detect decorrelated water/vegetation. | **In:** Complex interferograms / SLC pairs.<br>**Out:** Coherence rasters per pair. | Moderate CPU cost; low coherence does **not** prove low deformation, only noisy phase. | Unit-test range $[0,1]$; inspect urban vs vegetated/water distribution. |
| **6** | **Phase filtering** | `ARC-05` | Smooth speckle/thermal phase noise (e.g., adaptive spectral filter) to aid phase unwrapping without blurring steep local subsidence bowls. | **In:** Wrapped interferograms + coherence.<br>**Out:** Filtered wrapped phase. | Moderate CPU; over-filtering smears sharp hotspots (e.g., steep urban cones). | Compare hotspot gradients before/after filtering on test pair. |
| **7** | **Phase unwrapping** | `ARC-05` | Resolve $2\pi$ wrapping ambiguity into continuous phase across coherent connected components. | **In:** Filtered wrapped phase + coherence mask.<br>**Out:** Unwrapped phase + component masks. | **Primary candidate bottleneck (`[I]` from OPERA `arXiv:2511.12051`)**; heavy CPU/RAM scaling with pixel count & pair count; sensitive to noisy islands. | Measure CPU/peak RSS; verify closure loops; test coherence masking impact. |
| **8** | **Time-series processing** | `ARC-06` | Invert pair-wise unwrapped phases into cumulative epoch displacements, screening triplet phase-closure errors and anchoring to stable reference areas. | **In:** Unwrapped stack + component masks.<br>**Out:** Epoch displacement stack + closure diagnostics. | Scales with pixel count $\times$ epochs/pairs; fails if network is rank-deficient or reference region moves. | Synthetic zero-closure test; verify stable-area residuals. |
| **9** | **Atmospheric correction** | `ARC-06` | Optionally mitigate stratified/turbulent tropospheric or ionospheric delays (where justified by error budget and seasonal aliasing). | **In:** Epoch displacements + optional weather/elevation data.<br>**Out:** Corrected epoch displacements. | External literature suggests long Sentinel-1 series reduce tropospheric bias; evaluate empirically rather than assuming necessity. | Compare velocity variance over presumed-stable bedrock/reference zones. |
| **10** | **Deformation estimation** | `ARC-06` | Estimate average LOS deformation velocity (`mm/yr`) and per-pixel fit standard error (plus optional dual-track vertical estimate if feasible). | **In:** Calibrated epoch displacement cube.<br>**Out:** Velocity raster (`mm/yr` LOS) + uncertainty raster. | Linear algebra scales linearly with valid pixels; risk of mistaking seasonal aquifer rebound for secular trend. | Synthetic linear+seasonal signal recovery test; export explicit LOS units. |
| **11** | **Map generation** | `ARC-08` | Geocode outputs, apply quality/coherence/closure masks, export GeoTIFFs and paired cost-accuracy visualizations. | **In:** Velocity/uncertainty rasters, gate verdicts.<br>**Out:** Masked GeoTIFFs, PNG/PDF figures. | Low compute cost; risk of silent CRS shifts or misleading unmasked extrapolation over incoherent pixels. | Verify CRS EPSG match, NoData masking, and required metadata tags. |
| **12** | **Validation and evaluation** | `ARC-09` | Benchmark `B0` vs budgeted runs, verify independent checks (`B1`, stable floor, asc/desc, CGWB), run leave-one-city-out checks, enforce gate. | **In:** Velocity maps, profiler logs, validation data.<br>**Out:** Metrics tables, gate `PASS`/`FAIL`. | Low compute cost; high scientific risk if adjacent pixels are treated as independent observations or `B0` is conflated with truth. | Unit-test metric formulas; enforce paired cost+quality serialization. |

---

## 6. Baseline Processing Workflow (`B0`, `B1`, `B2`)

Before any optimisation is attempted, `ARC-07` executes the **Conventional Baseline (`B0`)** on the single evidence-selected pilot city:

- **`B0` (Primary Internal Reference):** Conventional full-stack Sentinel-1 SBAS (or equivalent standard time-series) pipeline on one verified orbit track over a fixed multi-year window using standard spatial posting and dense/nearest-neighbor pair topology, timed across every stage (`ARC-02`–`ARC-08`) with `ARC-10`.
- **`B1` (Published Sanity Reference):** Published literature maps for the pilot city (e.g., Delhi NCR, Kolkata, Ahmedabad studies cataloged in [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md)) checked qualitatively and quantitatively (hotspot location, sign, order of magnitude) to confirm `B0` is geophysically plausible.
- **`B2` (Optional Independent Processor Check):** Comparison on overlapping pairs/window against an external processor such as ASF HyP3 or COMET LiCSAR (`UNDER EVALUATION`) to verify `B0` has no systematic toolchain bug.

**Critical Limitation:** `B0` is a calibrated conventional estimate, **not ground truth**. High agreement between an experimental run and `B0` establishes approximation fidelity relative to `B0`, not absolute geophysical accuracy.

---

## 7. Optimisation and Configuration Workflow (`D3` Levers & Switch-Over)

Once `PH-05` profiling identifies actual stage bottlenecks on the pilot city, `ARC-07` executes controlled sweeps by varying explicit parameters in `ARC-01` while holding the satellite input dates, reference point, study bounds, and evaluation harness fixed:

| Candidate Lever | Config Parameter (`PROPOSED`) | Expected Compute Target | Primary Quality Risk |
|---|---|---|---|
| **Temporal network design** | `network_strategy` (e.g., `dense_sbas`, `sparse_long_baseline`, `redundant_k`) | Reduces pair count fed to `ARC-04`/`ARC-05` (interferogram + unwrapping count) | Disconnected network, missed seasonal dynamics, or unwrapping error propagation |
| **Spatial posting / multilooking** | `multilook_looks` (`range x azimuth` or target pixel spacing) | Shrinks pixel count across `ARC-04`–`ARC-06` quadratically | Smoothing/diluting small localized urban subsidence bowls |
| **Pre-unwrap coherence masking** | `pre_unwrap_coherence_min` | Removes noisy vegetated/water pixels before `ARC-05` unwrapping | Isolating coherent urban pockets into disconnected unwrapping islands |
| **AOI / burst cropping** | `crop_mode` (`full_frame`, `urban_burst_aoi`) | Shrinks disk, RAM, and CPU across `ARC-03`–`ARC-06` | Losing stable exterior reference terrain outside the urban subsidence cone |
| **Scatterer / estimator mode** | `scatterer_mode` (`ps_only`, `ps_ds`, or optional `mini_stack_size`) | Cuts unwrapping/covariance work (`D2` switch-over knob if covariance dominates) | `ps_only` becomes sparse in vegetated/deltaic fringes (e.g., Kolkata) |

**Switch-over & Fallback Flow (`PH-06` Gate):**
- If profiling confirms `ARC-05` (unwrapping) or pixel/pair-scaled `ARC-04`–`ARC-05` dominates -> proceed with `D3` levers above.
- If profiling reveals phase-linking/covariance estimation dominates -> activate `D2` compressed-SLC mini-stack phase-linking (`dolphin` candidate) as primary optimisation axis.
- If `B0` fails to complete on laptop CPU -> document failure and evaluate single metered cloud VM fallback or `D1` reuse-and-audit.

---

## 8. Output Generation

`ARC-08` standardizes outputs per `(city_id, experiment_id)` run directory:

- `velocity_los_mmyr.tif` — Geocoded LOS velocity (`mm/yr`, convention explicitly tagged in GeoTIFF metadata: e.g., negative = away from sensor / subsidence proxy).
- `velocity_std_mmyr.tif` — Per-pixel formal velocity uncertainty from time-series inversion.
- `quality_mask.tif` — Combined bitmask/validity mask encoding coherence threshold pass, connected-component coverage, and phase-closure residual status.
- `run_summary.json` — Immutable run manifest, hardware specs, stage cost ledger (`ARC-10`), and quality-gate evaluation metrics (`ARC-09`).
- Optional differentiator layers (strictly gated until multi-city core coverage passes):
  - `X1`: NISAR L-band GUNW spatial-pattern cross-check sidecar (`1` city).
  - `X2`: CGWB groundwater station piezometric overlay aligned to `city_id` bounds.

---

## 9. Evaluation Integration

`ARC-09` consumes outputs directly from `ARC-06` and `ARC-10` without modifying processing internals:

1. Resamples baseline `B0` and experimental `EXP-*` velocity maps onto their strict intersection of valid quality-masked pixels (and logs lost pixel fraction separately as **coverage retention**).
2. Computes paired deltas (`Delta_Cost` vs. `Delta_Quality`) per [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md).
3. Evaluates independent sanity checks (stable-area noise floor, published hotspots, asc/desc if available, CGWB correlation).
4. Checks the pre-registered quality gate (`PASS` / `FAIL`) and enforces that **all** outputs—including failed gates—are archived in the experiment table.

---

## 10. Storage and Data Management Considerations

- **SLC Volume Reality:** Sentinel-1 IW SLC scenes are multi-gigabyte archives. Downloading full frames when only 1–2 sub-swath bursts cover a city drastically inflates bandwidth and disk cost. Wherever archive APIs support burst extraction (or immediate burst cropping post-download in `ARC-03`), `ARC-02`/`ARC-03` should track **raw download GB** separately from **burst-cropped retained GB** and **peak intermediate scratch GB**.
- **Scratch Hygiene:** Experiments reusing the same co-registered stack (`ARC-03`) must distinguish **warm-cache runs** (reusing co-registered SLCs) from **cold end-to-end runs** so cost savings are never overstated by hidden precomputed caches.
- **Git Separation:** Zero raw or intermediate rasters enter version control; only lightweight text manifests (`scene_ids`, checksums, AOI bounds) are tracked.

---

## 11. Error Handling and Logging Considerations

- **Fail-Fast Validation:** `ARC-01` validates configuration schemas, coordinate ordering, positive look factors, and compatible track/geometry flags before invoking `ARC-02`.
- **Subprocess Wrapping:** Because open-source InSAR chains invoke external binaries (`ISCE`, `SNAPHU`, etc.), wrappers must capture `stdout`, `stderr`, exit codes, and child-process tree peak memory into `ARC-10` structured logs.
- **Partial-Failure Policy:** If a subset of interferograms fails to unwrap or disconnects the pair graph, the pipeline must log the exact failed pairs and either abort cleanly (for `B0`) or document network pruning transparently (never silently dropping failed scenes while claiming identical inputs).

---

## 12. Deployment and Execution Assumptions

- **Primary Runtime Environment (`CONFIRMED`):** Local laptop CPU execution (Linux or WSL2/Windows-compatible Python environment `TO VERIFY` during `PH-01` depending on chosen InSAR package OS support—note many InSAR C/Python stacks like `ISCE2`/`Dolphin`/`SNAPHU` run natively on Linux/macOS/WSL2 rather than native Windows!).
- **CPU-Only Execution:** Multi-threading via standard CPU cores where supported; no CUDA/GPU dependency allowed in core execution paths.
- **Optional Cloud VM:** Only provisioned if `PH-05` proves laptop execution infeasible, using identical reproducible containers/conda specs and full monetary cost tracking.

---

## 13. Architecture Decisions and Unresolved Questions

| ID | Unresolved Architectural Question | Status | Resolution Phase |
|---|---|---|---|
| `ARCH-Q1` | Which open-source InSAR toolchain (`ISCE2+MintPy`, `ISCE3+Dolphin+MintPy`, `GMTSAR`, `SNAP+StaMPS`, `PyRate`) installs cleanly and co-registers Sentinel-1 reliably on team laptops (including WSL2/Linux compatibility)? | `UNDER EVALUATION` | `PH-02` |
| `ARCH-Q2` | Does Stanford SNAPHU's historical non-commercial restriction pose an issue for our distribution goals, and how do permissive alternatives (`tophu`, `spurt`, etc.) compare on CPU? | `TO VERIFY` | `PH-02` |
| `ARCH-Q3` | Does phase unwrapping (`ARC-05`) actually dominate city-scale laptop CPU time as hypothesized from OPERA continental stats? | `TO VERIFY` (empirical) | `PH-05`–`PH-06` |
| `ARCH-Q4` | Is ascending + descending coverage complete enough over all 3 cities for vertical decomposition, or should single-track LOS remain primary across the study? | `TO VERIFY` | `PH-02`–`PH-03` |
| `ARCH-Q5` | In vegetated/deltaic Kolkata margins, does PS-only processing lose critical subsidence coverage compared to PS+DS / SBAS? | `TO VERIFY` | `PH-08` |
| `ARCH-Q6` | Can burst-level Sentinel-1 SLC download (e.g., ASF burst extraction) cut raw storage without losing required co-registration geometry? | `TO VERIFY` | `PH-02` |
