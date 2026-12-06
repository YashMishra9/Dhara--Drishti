# DOC03 — Module Breakdown

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.1 | **Status:** `PROPOSED` (Implementation Not Started) | **Last Updated:** 2026-12-06

---

## 1. Purpose and Candidate Module Evaluation

This document translates the architecture components (`ARC-01`–`ARC-10` in [DOC02_SYSTEM_ARCHITECTURE.md](DOC02_SYSTEM_ARCHITECTURE.md)) into practical, implementable Python software modules (`MOD-01`–`MOD-09`).

### Evaluation of Candidate Modules

Rather than blindly turning every conceptual step into a separate over-engineered abstraction, we evaluated the 10 candidate functional areas as follows:

| Candidate Area | Decision | Resulting Module | Engineering Rationale |
|---|---|---|---|
| 1. Data acquisition | Keep as dedicated module | `MOD-03` (`acquisition`) | Isolates external APIs, Earthdata/CDSE auth, retries, and download timing from compute stages. |
| 2. Data preparation and preprocessing | Keep as dedicated module | `MOD-04` (`preprocessing`) | Encapsulates burst extraction, DEM staging, and co-registration wrappers cleanly. |
| 3. Baseline processing & 6. Computational optimisation | **Consolidate into one orchestrator** | `MOD-07` (`orchestrator`) | **Critical D3 Principle:** `B0` baseline and budgeted optimisation sweeps must run the *exact same* `MOD-04`–`MOD-06` pipeline under different configs. Splitting them creates benchmark drift and code duplication. |
| 4. Interferogram and coherence processing | Keep as dedicated module | `MOD-05` (`interferometry`) | Groups network building, interferogram formation, coherence, filtering, masking, and unwrapping because lever choices couple tightly across these operations. |
| 5. Deformation estimation | Keep as dedicated module | `MOD-06` (`deformation`) | Isolates time-series inversion, closure screening, atmospheric checks, LOS velocity estimation, and uncertainty quantification. |
| 7. Configuration management | Keep as core root module | `MOD-01` (`config`) | Provides typed schemas and validation with zero upstream dependencies. |
| 8. Map generation and visualisation | Keep as dedicated module | `MOD-09` (`mapping`) | Separates GIS cartography, GeoTIFF packaging, and Matplotlib chart rendering from numerical InSAR pipelines. |
| 9. Evaluation and benchmarking | Keep as dedicated module | `MOD-08` (`evaluation`) | Isolates comparison metrics, spatial independence sampling, independent checks, and quality-gate evaluation. |
| 10. Logging and reporting | Keep as lightweight shared telemetry module | `MOD-02` (`telemetry`) | Separating structured logging and per-stage CPU/RSS/disk profiling from `MOD-08` prevents circular dependencies when `MOD-03`–`MOD-07` record timing hooks. |

**Team Ownership Note:** All module owners and reviewers remain **`TBD`** (see [TEAM_AND_TASKS.md](TEAM_AND_TASKS.md)).

---

## 2. Module Dependency Diagram (`PROPOSED`)

```mermaid
flowchart TD
    MOD01["MOD-01: config"] --> MOD02["MOD-02: telemetry"]
    MOD01 --> MOD03["MOD-03: acquisition"]
    MOD02 --> MOD03
    MOD01 --> MOD04["MOD-04: preprocessing"]
    MOD02 --> MOD04
    MOD01 --> MOD05["MOD-05: interferometry"]
    MOD02 --> MOD05
    MOD01 --> MOD06["MOD-06: deformation"]
    MOD02 --> MOD06
    MOD03 --> MOD07["MOD-07: orchestrator"]
    MOD04 --> MOD07
    MOD05 --> MOD07
    MOD06 --> MOD07
    MOD01 --> MOD08["MOD-08: evaluation"]
    MOD02 --> MOD08
    MOD06 --> MOD08
    MOD01 --> MOD09["MOD-09: mapping"]
    MOD02 --> MOD09
    MOD08 --> MOD09
```

*(Strictly acyclic Directed Acyclic Graph: processing modules `MOD-03`–`MOD-06` never depend on `MOD-08` or `MOD-09`.)*

---

## 3. Proposed Package and Directory Structure (`PROPOSED` — Not Yet Created)

```text
Dhara-Drishti/
├── pyproject.toml                   # PROPOSED (PH-01)
├── configs/                         # PROPOSED (PH-01 / PH-03)
│   ├── cities/                      # delhi_ncr.yaml, kolkata.yaml, ahmedabad.yaml
│   ├── experiments/                 # baseline_b0.yaml, sweep_levers.yaml
│   └── gates/                       # quality_gate.yaml (thresholds TBD until post-B0 lock)
├── src/
│   └── dhara_drishti/               # PROPOSED Python package
│       ├── __init__.py
│       ├── config/                  # MOD-01
│       ├── telemetry/               # MOD-02
│       ├── acquisition/             # MOD-03
│       ├── preprocessing/           # MOD-04
│       ├── interferometry/          # MOD-05
│       ├── deformation/             # MOD-06
│       ├── orchestrator/            # MOD-07
│       ├── evaluation/              # MOD-08
│       └── mapping/                 # MOD-09
├── scripts/                         # PROPOSED lightweight CLI entrypoints
└── tests/                           # PROPOSED unit & synthetic integration tests
```

---

## 4. Detailed Module Specifications

All Python interfaces below are **`PROPOSED`** and **`TO VERIFY`** once the underlying InSAR processing stack is chosen in `PH-02`.

---

### `MOD-01` — Configuration and Schema Validation (`dhara_drishti.config`)
- **Module ID:** `MOD-01`
- **Module Name:** `config` (Configuration & Schema Validation)
- **Purpose:** Load, validate, and hash city definitions, pipeline lever settings, and pre-registered quality-gate policies.
- **Responsibilities:**
  - Validate AOI bounding boxes/GeoJSON polygons, coordinate reference systems, orbit directions, and study time windows.
  - Validate processing lever configurations (`B0` defaults vs. experimental overrides).
  - Compute deterministic configuration SHA hashes so every run links unambiguously to exact parameters.
- **Expected Inputs:** YAML/JSON configuration files (`city`, `experiment`, `gate`) and optional CLI overrides.
- **Expected Outputs:** Immutable validated configuration dataclasses (`CityConfig`, `PipelineConfig`, `GateConfig`) and config hash string.
- **Dependencies:** Standard library + schema library (`pydantic` or `dataclasses` — `TO VERIFY` in `PH-01`).
- **Internal Operations:** File parsing -> schema validation -> physical plausibility checks (e.g., `coherence_mask_min` in `[0.0, 1.0]`, positive integer multilook factors, valid date ordering) -> canonical hash generation.
- **Error Cases:** Malformed YAML, negative/zero look factors, invalid lat/lon bounds, mismatched track vs. dual-geometry setting -> raise explicit `ConfigValidationError` before execution.
- **Testing Requirements:** Unit tests for valid configs, missing fields, boundary values, contradictory flags, and hash determinism.
- **Integration Points:** Consumed by every module (`MOD-02`–`MOD-09`).
- **Relevant Architecture Components:** `ARC-01`
- **Expected Artifacts:** `src/dhara_drishti/config/{schemas.py, loader.py}`, `configs/cities/*.yaml`, `tests/test_config.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def load_run_config(city_path: Path, experiment_path: Path) -> RunConfig: ...
def compute_config_hash(config: RunConfig) -> str: ...
```

---

### `MOD-02` — Telemetry, Profiling, and Reporting (`dhara_drishti.telemetry`)
- **Module ID:** `MOD-02`
- **Module Name:** `telemetry` (Telemetry, Resource Profiling & Run Reporting)
- **Purpose:** Instrument every stage with verifiable CPU, wall-clock, memory, and disk telemetry and format structured run records.
- **Responsibilities:**
  - Record host hardware/OS/Python/package environment snapshot once per run.
  - Provide context managers/wrappers timing individual stages (separating download time from compute time and cold vs. warm runs).
  - Track parent + child-process tree peak RSS memory and directory byte footprints (raw download, peak scratch, retained output).
  - Serialize run manifests and cost tables to JSON/CSV/Markdown.
- **Expected Inputs:** Stage names, run ID, config hash, process PID/work directories, optional external credit counts.
- **Expected Outputs:** Structured log stream, `stage_metrics.json`, `hardware_env.json`, `cost_ledger.csv`.
- **Dependencies:** `MOD-01`, `psutil` (or OS resource profiling library — `TO VERIFY`).
- **Internal Operations:** Capture start timestamp/CPU times -> poll child process tree RSS during stage execution -> measure scratch/output bytes -> emit structured JSON record.
- **Error Cases:** Unreadable `/proc`/process metrics (graceful fallback warning without falsifying zero memory), unwritable log destination -> raise `TelemetryIOError`.
- **Testing Requirements:** Synthetic subprocess sleep/allocation tests verifying timing accuracy, child-process RSS capture, and valid JSON serialization.
- **Integration Points:** Used as context wrapper across `MOD-03`–`MOD-09`; read by `MOD-08`.
- **Relevant Architecture Components:** `ARC-10`
- **Expected Artifacts:** `src/dhara_drishti/telemetry/{profiler.py, logger.py, manifest.py}`, `tests/test_telemetry.py`.

```python
# PROPOSED / TO VERIFY interface sketch
@contextmanager
def profile_stage(stage_name: str, work_dir: Path, ledger: CostLedger) -> Iterator[StageMetrics]: ...
```

---

### `MOD-03` — Data Acquisition and Catalog Staging (`dhara_drishti.acquisition`)
- **Module ID:** `MOD-03`
- **Module Name:** `acquisition` (Data Acquisition & Catalog Staging)
- **Purpose:** Query, verify availability gaps for, download, and catalog raw SAR granules, DEMs, orbits, and validation/context datasets.
- **Responsibilities:**
  - Search Sentinel-1 SLC archives (ASF DAAC / CDSE) for target AOIs, tracks, and time windows; generate acquisition-gap diagnostics.
  - Download scenes/bursts (if burst extraction is supported), precise orbits, and DEM tiles with integrity checksums.
  - Fetch optional auxiliary datasets (CGWB well time series via India-WRIS, optional NISAR GUNW, optional HyP3/LiCSAR sanity products).
- **Expected Inputs:** `CityConfig` (AOI, dates, track/direction), credentials via environment/`.netrc` (never stored in repo).
- **Expected Outputs:** Local staged files in ignored `data/raw/`, plus tracked lightweight `acquisition_manifest.json` (scene IDs, dates, baselines, missing-pass gaps, checksums, download time/bytes).
- **Dependencies:** `MOD-01`, `MOD-02`, external client libraries (`asf_search`, `requests`, etc. — `TO VERIFY`).
- **Internal Operations:** Query metadata -> compute acquisition cadence gap report -> skip verified cached files or download missing items -> verify checksums -> write manifest.
- **Error Cases:** Network timeout, invalid Earthdata/CDSE token, empty search result, checksum mismatch, unexpected duplicate frame -> retry transient HTTP errors, fail loudly on auth/checksum failure.
- **Testing Requirements:** Mocked HTTP/API responses testing gap detection, checksum failure handling, and manifest schema compliance (no live multi-GB downloads in CI/unit tests).
- **Integration Points:** Produces manifests consumed by `MOD-04` and cost logs consumed by `MOD-07`/`MOD-08`.
- **Relevant Architecture Components:** `ARC-02`
- **Expected Artifacts:** `src/dhara_drishti/acquisition/{sentinel1.py, aux_data.py, manifest.py}`, `tests/test_acquisition.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def query_sar_inventory(city: CityConfig) -> AcquisitionInventory: ...
def stage_city_inputs(inventory: AcquisitionInventory, dest_dir: Path, ledger: CostLedger) -> InputManifest: ...
```

---

### `MOD-04` — Preprocessing and Co-registration (`dhara_drishti.preprocessing`)
- **Module ID:** `MOD-04`
- **Module Name:** `preprocessing` (Data Preparation & Co-registration)
- **Purpose:** Crop raw imagery to study bursts/AOI and co-register the SLC stack onto one consistent radar geometry.
- **Responsibilities:**
  - Subset swaths/bursts covering the city AOI + stable reference border.
  - Stage DEM and precise orbits compatible with the selected backend (`TO VERIFY` in `PH-02`).
  - Wrap backend co-registration execution, recording residual azimuth/range alignment diagnostics.
- **Expected Inputs:** `InputManifest` (`MOD-03`), `CityConfig` & `PipelineConfig` (`MOD-01`).
- **Outputs:** `CoregStackManifest` pointing to aligned SLC bursts, geometry lookup tables (lat/lon/elevation/incidence), and co-registration quality metrics.
- **Dependencies:** `MOD-01`, `MOD-02`, selected SAR backend (`TO VERIFY`).
- **Internal Operations:** Validate inputs -> extract AOI bursts -> pick/verify reference epoch -> execute backend co-registration -> verify output integrity and disk footprint.
- **Error Cases:** Corrupt SLC burst, missing DEM tile overlap, excessive co-registration offset failure, insufficient disk space -> fail early on disk check, log backend `stderr` on co-registration divergence.
- **Testing Requirements:** Unit tests for burst intersection / AOI margin validation and mocked backend wrapper invocation; small real-data smoke test separately tagged for manual/local execution.
- **Integration Points:** Invoked by `MOD-07`; outputs consumed by `MOD-05`.
- **Relevant Architecture Components:** `ARC-03`
- **Expected Artifacts:** `src/dhara_drishti/preprocessing/{burst_crop.py, coregister.py}`, `tests/test_preprocessing.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def prepare_and_coregister(inputs: InputManifest, config: RunConfig, work_dir: Path, ledger: CostLedger) -> CoregStackManifest: ...
```

---

### `MOD-05` — Interferometry, Coherence, and Unwrapping (`dhara_drishti.interferometry`)
- **Module ID:** `MOD-05`
- **Module Name:** `interferometry` (Interferogram Formation, Filtering, Masking & Unwrapping)
- **Purpose:** Build pair networks, generate wrapped interferograms and coherence maps, apply spatial filtering/masking, and run phase unwrapping.
- **Responsibilities:**
  - Construct baseline pair networks according to `PipelineConfig` (full SBAS baseline vs. sparse redundant/long-baseline levers; or optional compressed-SLC mini-stack mode if `D2` triggers).
  - Form wrapped interferograms with configurable spatial multilooking/posting and compute spatial coherence.
  - Apply optional phase noise filtering and pre-unwrap coherence masking.
  - Execute phase unwrapping backend (subject to `PH-02` license & CPU profiling audit) and export connected-component masks.
- **Expected Inputs:** `CoregStackManifest` (`MOD-04`), `PipelineConfig` (`MOD-01`).
- **Outputs:** `UnwrappedStackManifest` (pair graph metadata, wrapped/unwrapped interferogram paths, coherence rasters, connected-component masks, pair-level failure stats).
- **Dependencies:** `MOD-01`, `MOD-02`, InSAR/unwrapping backends (`TO VERIFY`).
- **Internal Operations:** Compute perpendicular/temporal baselines -> check network connectivity -> generate pairs -> multilook & coherence -> filter -> apply pre-unwrap mask -> unwrap per pair -> verify non-empty connected components.
- **Error Cases:** Disconnected temporal network graph, 100% masked pixels when coherence threshold is set too strictly, unwrapper memory exhaustion/timeout -> fail cleanly with actionable threshold diagnostics.
- **Testing Requirements:** Deterministic unit tests for pair-network connectivity/sparsity logic and synthetic wrapped-phase unwrapping checks.
- **Integration Points:** Invoked by `MOD-07`; outputs consumed by `MOD-06`.
- **Relevant Architecture Components:** `ARC-04`, `ARC-05`
- **Expected Artifacts:** `src/dhara_drishti/interferometry/{network.py, ifg.py, unwrap.py}`, `tests/test_interferometry.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def build_pair_network(epochs: list[EpochMeta], strategy: NetworkConfig) -> PairNetwork: ...
def run_interferometry_and_unwrap(stack: CoregStackManifest, network: PairNetwork, config: RunConfig, work_dir: Path, ledger: CostLedger) -> UnwrappedStackManifest: ...
```

---

### `MOD-06` — Time-Series Inversion and Deformation Estimation (`dhara_drishti.deformation`)
- **Module ID:** `MOD-06`
- **Module Name:** `deformation` (Time-Series Inversion & Deformation Estimation)
- **Purpose:** Invert unwrapped interferograms into displacement histories, screen errors, estimate LOS velocities and uncertainties, and handle geometry metadata.
- **Responsibilities:**
  - Compute phase-closure / triplet consistency checks to detect unwrapping cycle errors.
  - Select/validate stable reference region or point (`CityConfig` + stability screening).
  - Invert pair network to epoch displacement series (e.g., weighted least squares / SBAS inversion or `MintPy` wrapper).
  - Optionally apply DEM error residual removal and evaluate tropospheric delay correction impact.
  - Estimate LOS linear velocity (`mm/yr`) and formal velocity standard error (`mm/yr`), preserving explicit `LOS` metadata (or vertical only when ascending+descending tracks are jointly inverted).
- **Expected Inputs:** `UnwrappedStackManifest` (`MOD-05`), geometry LUTs (`MOD-04`), `RunConfig` (`MOD-01`).
- **Outputs:** `DeformationProductManifest` (LOS velocity grid, standard-error grid, epoch displacement time series, temporal coherence / closure error mask, reference pixel coordinates).
- **Dependencies:** `MOD-01`, `MOD-02`, numerical/inversion libraries (`numpy`/`scipy`/`MintPy` — `TO VERIFY`).
- **Internal Operations:** Load unwrapped stack & masks -> check rank/connectivity -> detect/flag closure errors -> invert to epochs -> fit velocity & uncertainty -> write calibrated outputs + metadata.
- **Error Cases:** Singular design matrix (disconnected sub-networks), unstable/NaN reference point, mismatched raster dimensions -> raise `InversionError` with rank/reference diagnostics.
- **Testing Requirements:** Synthetic displacement cube tests verifying exact recovery of known linear velocity (`mm/yr`), seasonal cycle handling, and uncertainty calculation under Gaussian/closure noise.
- **Integration Points:** Invoked by `MOD-07`; outputs consumed by `MOD-08` and `MOD-09`.
- **Relevant Architecture Components:** `ARC-06`
- **Expected Artifacts:** `src/dhara_drishti/deformation/{inversion.py, closure.py, velocity.py}`, `tests/test_deformation.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def estimate_deformation(unwrapped: UnwrappedStackManifest, config: RunConfig, work_dir: Path, ledger: CostLedger) -> DeformationProductManifest: ...
```

---

### `MOD-07` — Pipeline Runner and Budget Experiment Orchestrator (`dhara_drishti.orchestrator`)
- **Module ID:** `MOD-07`
- **Module Name:** `orchestrator` (Unified Baseline Runner & Budget Sweep Orchestrator)
- **Purpose:** Execute both conventional baseline (`B0`) and budgeted experimental parameter runs through one shared pipeline and manage experiment matrices.
- **Responsibilities:**
  - Execute single end-to-end runs (`B0` or single `EXP-*`) connecting `MOD-03` -> `MOD-04` -> `MOD-05` -> `MOD-06`.
  - Generate and run controlled parameter sweeps (varying one lever or defined combinations while holding city, date window, and hardware constant).
  - Enforce explicit cold-cache vs. warm-cache run tracking and isolate output/scratch workspaces per run ID.
- **Expected Inputs:** `RunConfig` (baseline or sweep specification), staged input cache flag.
- **Expected Outputs:** Completed run directory containing `DeformationProductManifest` and complete stage-level `CostLedger`.
- **Dependencies:** `MOD-01`, `MOD-02`, `MOD-03`, `MOD-04`, `MOD-05`, `MOD-06`.
- **Internal Operations:** Resolve run matrix -> prepare isolated workdir -> run stages sequentially with `MOD-02` profiling -> persist run summary -> handle cleanup policies if requested.
- **Error Cases:** Sweep configuration collision, stage failure mid-sweep -> mark failed run cleanly in ledger without aborting remaining valid configs unless configured to halt.
- **Testing Requirements:** Mocked stage tests verifying `B0` vs. `EXP-*` both traverse identical stage contracts, run isolation, and cold/warm flag logging.
- **Integration Points:** Primary CLI target; feeds artifacts to `MOD-08` and `MOD-09`.
- **Relevant Architecture Components:** `ARC-07`
- **Expected Artifacts:** `src/dhara_drishti/orchestrator/{runner.py, sweep.py}`, `scripts/run_pipeline.py`, `tests/test_orchestrator.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def run_single_experiment(config: RunConfig, force_cold_cache: bool = False) -> ExperimentRunResult: ...
def run_budget_sweep(sweep_config: SweepConfig) -> list[ExperimentRunResult]: ...
```

---

### `MOD-08` — Evaluation, Validation, and Quality-Gate Engine (`dhara_drishti.evaluation`)
- **Module ID:** `MOD-08`
- **Module Name:** `evaluation` (Validation, Benchmarking & Quality-Gate Engine)
- **Purpose:** Quantitatively compare budgeted configurations against `B0`, execute independent sanity/validation checks, run leave-one-city-out transfer tests, and enforce the quality gate.
- **Responsibilities:**
  - Align baseline `B0` and candidate maps on common valid masks and track lost-pixel coverage explicitly.
  - Compute spatially aware agreement metrics (bias, RMSE, MAE, spatial correlation, hotspot precision/recall) using block/grid-subsampled evaluation to mitigate spatial autocorrelation.
  - Compute independent checks (stable-area noise floor, ascending/descending overlap consistency, published hotspot comparison `B1`, optional `B2`, CGWB correlation).
  - Pair every computational cost saving (`Delta_Runtime`, `Delta_RAM`, `Delta_Disk`) directly with its quality delta and compute `PASS`/`FAIL` against pre-registered gate thresholds.
- **Expected Inputs:** Baseline `ExperimentRunResult`, candidate `ExperimentRunResult`(s), `GateConfig`, auxiliary reference data (`B1`, `CGWB`, optional `GNSS`/`NISAR`).
- **Outputs:** `EvaluationReport` (`comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv`) strictly pairing cost and quality columns.
- **Dependencies:** `MOD-01`, `MOD-02`, `MOD-06` (output data schemas), geospatial array libs (`rasterio`/`numpy`/`scipy` — `TO VERIFY`).
- **Internal Operations:** Validate common grid/CRS -> build intersection mask + log coverage loss -> run block-sampled agreement metrics -> run independent checks -> evaluate gate rules -> serialize paired report.
- **Error Cases:** Attempting to evaluate without a locked `B0` baseline, mismatched CRS/date span between `B0` and `EXP`, missing gate config, attempting to output cost savings without quality columns -> raise `EvaluationContractError`.
- **Testing Requirements:** Synthetic raster tests checking exact bias/RMSE/hotspot F1 calculations, spatial block subsampling behavior, gate `PASS`/`FAIL` edge cases, and enforcement of the paired cost-quality invariant.
- **Integration Points:** Consumes `MOD-07` results; supplies validated summaries and gate flags to `MOD-09`.
- **Relevant Architecture Components:** `ARC-09`
- **Expected Artifacts:** `src/dhara_drishti/evaluation/{metrics.py, checks.py, gate.py, report.py}`, `tests/test_evaluation.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def evaluate_against_baseline(baseline: ExperimentRunResult, candidate: ExperimentRunResult, gate: GateConfig) -> PairedEvaluationResult: ...
```

---

### `MOD-09` — Map Generation and Visualisation (`dhara_drishti.mapping`)
- **Module ID:** `MOD-09`
- **Module Name:** `mapping` (Geospatial Map Export & Visualisation)
- **Purpose:** Produce final geocoded, masked deformation maps, uncertainty maps, cost-vs-quality trade-off plots, and optional differentiator overlays (`X1`, `X2`).
- **Responsibilities:**
  - Geocode radar-grid velocity and standard-error rasters into CRS-consistent Cloud-Optimized/standard GeoTIFFs with embedded LOS/Vertical and date metadata.
  - Apply quality masks (`quality_mask.tif`) cleanly so unverified/decorrelated pixels remain masked (`NoData`).
  - Render publication-ready city maps alongside stage-by-stage cost bar charts and cost-accuracy Pareto curves.
  - Render optional `X1` (NISAR spatial pattern comparison) and `X2` (CGWB well overlay) figures when enabled post-core.
- **Expected Inputs:** `DeformationProductManifest` (`MOD-06`), `EvaluationReport` (`MOD-08`), `CityConfig` (`MOD-01`), optional `X1`/`X2` datasets.
- **Outputs:** Geocoded GeoTIFFs (`velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`) and static visualization figures (`PNG`/`PDF`).
- **Dependencies:** `MOD-01`, `MOD-02`, `MOD-08`, GIS/plotting libs (`rasterio`/`pyproj`/`matplotlib` — `TO VERIFY`).
- **Internal Operations:** Geocode/reproject -> enforce mask & GeoTIFF tags -> plot map + uncertainty + cost-quality chart -> save outputs and log disk size.
- **Error Cases:** Missing CRS metadata, empty valid pixel array after masking, mismatched raster shapes -> raise `MappingError`.
- **Testing Requirements:** Synthetic array tests verifying GeoTIFF projection tags, `NoData` preservation under masking, and error handling on empty masks.
- **Integration Points:** Terminal presentation layer consuming `MOD-06` and `MOD-08` outputs.
- **Relevant Architecture Components:** `ARC-08`
- **Expected Artifacts:** `src/dhara_drishti/mapping/{geotiff.py, plots.py, overlays.py}`, `tests/test_mapping.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def export_deformation_geotiffs(product: DeformationProductManifest, out_dir: Path, city: CityConfig) -> MapBundlePaths: ...
def render_cost_quality_figure(eval_results: list[PairedEvaluationResult], out_path: Path) -> Path: ...
```

---

## 5. Traceability Matrices

### 5.1 Architecture-to-Module Traceability Table

| Architecture Component | Candidate Workflow Stages Covered | Implementing Module(s) | Status |
|---|---|---|---|
| `ARC-01` Configuration & Budget Control | Cross-cutting | `MOD-01` (`config`) | `PROPOSED` |
| `ARC-02` Data Acquisition Gateway | Stage 1: Satellite data acquisition | `MOD-03` (`acquisition`) | `PROPOSED` |
| `ARC-03` Data Prep & Co-registration | Stage 2: Data prep; Stage 3: Co-registration | `MOD-04` (`preprocessing`) | `PROPOSED` |
| `ARC-04` Interferogram & Coherence Engine | Stage 4: Interferogram gen; Stage 5: Coherence est. | `MOD-05` (`interferometry`) | `PROPOSED` |
| `ARC-05` Phase Filtering & Unwrapping | Stage 6: Phase filtering; Stage 7: Phase unwrapping | `MOD-05` (`interferometry`) | `PROPOSED` |
| `ARC-06` Time-Series & Deformation Estimator | Stage 8: Time-series; Stage 9: Atmospheric corr.; Stage 10: Deformation est. | `MOD-06` (`deformation`) | `PROPOSED` |
| `ARC-07` Pipeline & Sweep Orchestrator | Executes `B0` + `D3` levers end-to-end | `MOD-07` (`orchestrator`) | `PROPOSED` |
| `ARC-08` Map Generation & Export | Stage 11: Map generation | `MOD-09` (`mapping`) | `PROPOSED` |
| `ARC-09` Validation & Quality-Gate Engine | Stage 12: Validation and evaluation | `MOD-08` (`evaluation`) | `PROPOSED` |
| `ARC-10` Telemetry, Profiling & Provenance | Cross-cutting stage profiling & logging | `MOD-02` (`telemetry`) | `PROPOSED` |

### 5.2 Module-to-Expected-Artifact Traceability Table

| Module ID | Planned Source Code Artifacts | Planned Config / Data Artifacts (Tracked) | Planned Runtime / Output Artifacts (Local / Ignored) | Test Suite |
|---|---|---|---|---|
| `MOD-01` | `dhara_drishti/config/` | `configs/cities/*.yaml`, `configs/experiments/*.yaml`, `configs/gates/*.yaml` | Resolved config snapshot + hash | `tests/test_config.py` |
| `MOD-02` | `dhara_drishti/telemetry/` | Telemetry schema definition | `stage_metrics.json`, `hardware_env.json`, `cost_ledger.csv` | `tests/test_telemetry.py` |
| `MOD-03` | `dhara_drishti/acquisition/` | `acquisition_manifest.json` (scene/gap IDs only) | Raw SLC bursts, orbits, DEM, CGWB CSVs | `tests/test_acquisition.py` |
| `MOD-04` | `dhara_drishti/preprocessing/` | Co-registration QC summary JSON | Co-registered SLC bursts + geometry LUTs | `tests/test_preprocessing.py` |
| `MOD-05` | `dhara_drishti/interferometry/` | Pair network edge list CSV/JSON | Wrapped/unwrapped interferograms, coherence, components | `tests/test_interferometry.py` |
| `MOD-06` | `dhara_drishti/deformation/` | Reference point & closure summary JSON | Displacement cube, LOS velocity & std-error grids | `tests/test_deformation.py` |
| `MOD-07` | `dhara_drishti/orchestrator/`, `scripts/run_pipeline.py` | Experiment sweep matrix manifest | Per-run isolated experiment folders | `tests/test_orchestrator.py` |
| `MOD-08` | `dhara_drishti/evaluation/` | `comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv` | Residual & cross-check diagnostic plots | `tests/test_evaluation.py` |
| `MOD-09` | `dhara_drishti/mapping/` | Styling / colorbar metadata presets | `velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`, summary figures | `tests/test_mapping.py` |
