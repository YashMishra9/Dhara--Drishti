# DOC03 — Module Breakdown

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.4 | **Status:** `IMPLEMENTED` (`MOD-01`–`MOD-09` Core & `INT-1`–`INT-4` Verified Through `PH-06`; `PH-07`/`PH-08` Active) | **Last Updated:** 2026-12-12

---

## 1. Purpose and Candidate Module Evaluation

This document breaks down architecture components `ARC-01`–`ARC-10` from [DOC02_SYSTEM_ARCHITECTURE.md](DOC02_SYSTEM_ARCHITECTURE.md) into nine practical Python modules (`MOD-01`–`MOD-09`).

### Practical Consolidation & Minimum Abstraction Principles
- **Consolidate Baseline + Optimisation (`MOD-07`):** Baseline `B0` and budgeted lever sweeps run through the *exact same* `MOD-04`–`MOD-06` pipeline under different validated configs.
- **Isolate Telemetry (`MOD-02`):** Separating structured logging and stage CPU/RSS/disk profiling from `MOD-08` (`evaluation`) prevents circular imports.
- **Thin Wrappers Around Proven Tools:** Because the provisional stack (`asf_search + burst2safe -> ISCE2 topsStack -> MintPy`, `GMTSAR` fallback) already handles heavy radar physics, `MOD-03`–`MOD-06` remain lightweight, readable orchestration/manifest adapters—avoiding speculative plugin frameworks or premature abstraction layers.

**Team Ownership Note:** Primary module ownership follows the team's workstream allocation (`DEC-17`) in [TEAM_AND_TASKS.md](TEAM_AND_TASKS.md), while secondary PR reviewers remain **`TBD`**.

---

## 2. Module Dependency Diagram (`IMPLEMENTED`)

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
    MOD07 -.->|"ExperimentRunResult"| MOD08
    MOD01 --> MOD09["MOD-09: mapping"]
    MOD02 --> MOD09
    MOD08 --> MOD09
```

*(Strictly acyclic: `MOD-03`–`MOD-06` never import `MOD-08` or `MOD-09`.)*

---

## 3. Repository Package and Directory Structure (`IMPLEMENTED`)

```text
Dhara-Drishti/
├── pyproject.toml                   # IMPLEMENTED (PH-01)
├── configs/                         # IMPLEMENTED (PH-01 / PH-03 / PH-06)
│   ├── cities/                      # delhi_ncr.yaml (+ proposals/ for ahmedabad, kolkata)
│   ├── evaluation/                  # b1_hotspots.yaml
│   ├── experiments/                 # baseline_b0.yaml
│   ├── gates/                       # quality_gate.yaml (locked DEC-12)
│   └── sweeps/                      # delhi_ncr_d3.yaml
├── frontend/                        # Next.js research interface over verified outputs
├── src/
│   └── dhara_drishti/               # IMPLEMENTED Python package
│       ├── __init__.py
│       ├── config/                  # MOD-01
│       ├── telemetry/               # MOD-02
│       ├── acquisition/             # MOD-03
│       ├── preprocessing/           # MOD-04
│       ├── interferometry/          # MOD-05
│       ├── deformation/             # MOD-06
│       ├── orchestrator/            # MOD-07
│       ├── evaluation/              # MOD-08
│       ├── mapping/                 # MOD-09
│       ├── api/                     # Optional HTTP/service & guarded MOD-07 jobs ([api] extra)
│       └── integration/             # INT-1..INT-4 checkpoints
├── scripts/                         # IMPLEMENTED pipeline, sweep, scaling, eval, map & release CLIs
└── tests/                           # IMPLEMENTED deterministic unit + integration test suite
```

---

## 4. Detailed Module Specifications

All nine core module packages below (`MOD-01`–`MOD-09`) are **`IMPLEMENTED`** and covered by synthetic unit tests plus real 61-epoch Delhi NCR `B0` verification through `PH-06` (`PH-07`/`PH-08` sweeps and multi-city runs remain in progress). Each module explicitly separates **Minimum Viable Baseline (`PH-04`)** code from **Deferred/Optional (`PH-07`/`PH-09`)** extensions.

---

### `MOD-01` — Configuration and Schema Validation (`dhara_drishti.config`)
- **Implementation status:** City/run validation, YAML/JSON loaders, CLI pipeline overrides, canonical hashing and immutable sweep grids for supported network, multilook and coherence fields are implemented. Backend-specific levers await toolchain and sweep approval. DEC-12 calibration is complete and `configs/gates/quality_gate.yaml` is locked. MOD-08 owns validation of the numerical evaluation gate. [Minimum viable acceptance](WSA_CONFIG_TELEMETRY_ACCEPTANCE.md).
- **Module ID:** `MOD-01` | **Module Name:** `config` | **Architecture:** `ARC-01`
- **Purpose:** Load, validate, and deterministically hash city profiles, pipeline configs, and pre-registered quality gates.
- **Responsibilities:**
  - *Minimum Viable (`PH-01`–`PH-04`):* Parse/validate `CityConfig` (`AOI`, `UTM EPSG`, track/direction, date window, reference bounds), `PipelineConfig` (`B0` defaults), and compute SHA-256 config hash (`RunConfig`).
  - *Deferred (`PH-06`–`PH-07`):* Validate `SweepConfig` lever grids and `GateConfig` numerical tolerances.
- **Expected Inputs:** YAML/JSON config paths + CLI overrides.
- **Expected Outputs:** Immutable `RunConfig` (`CityConfig`, `PipelineConfig`, optional `GateConfig`) + config SHA hash string.
- **Dependencies:** Stdlib + `pyyaml` / `pydantic` (or `dataclasses`).
- **Internal Operations:** YAML load -> schema validation -> physical checks (`coherence_min in [0,1]`, positive integer looks, ordered dates) -> canonical hash.
- **Error Cases:** Malformed YAML, non-positive looks, invalid lat/lon box, mismatched track vs. vertical flag -> raise `ConfigValidationError` pre-flight.
- **Testing Requirements:** Unit tests for valid parsing, boundary violations, contradictory flags, and hash stability.
- **Integration Points:** Root dependency imported by `MOD-02`–`MOD-09`.
- **Expected Artifacts:** `src/dhara_drishti/config/{schemas.py, loader.py}` (defining `RunConfig`, `CityConfig`, `PipelineConfig`, `GateConfig`, `SweepConfig`), `configs/**/*.yaml`, `tests/test_config.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def load_run_config(city_path: Path, experiment_path: Path) -> RunConfig: ...
def load_sweep_config(sweep_path: Path) -> SweepConfig: ...
def compute_config_hash(config: RunConfig) -> str: ...
```

---

### `MOD-02` — Telemetry, Profiling, and Reporting (`dhara_drishti.telemetry`)
- **Implementation status:** Persistent JSONL stage events, host/WSL/conda provenance, sampled child CPU/RSS, independent storage totals, and atomic CSV/JSON telemetry are implemented. The ASF adapter profiles authenticated burst transfer and SAFE assembly separately when the burst2safe Python API and aiohttp raw-body counters are available. Transfer bytes cover encoded TIFF/XML request response bodies received by the client, including bytes received on retries. Catalog, login and redirect bodies and HTTP/TLS framing are outside this count. The standalone CLI path reports combined staging and unknown transfer totals. Verified pre-staged coregistration is labeled warm. Forced cold requires raw input. Polling can miss short-lived processes or files. The ledger reports sampled compute CPU-hours when every compute/repackaging stage has a CPU sample. [Minimum viable acceptance](WSA_CONFIG_TELEMETRY_ACCEPTANCE.md).
- **Module ID:** `MOD-02` | **Module Name:** `telemetry` | **Architecture:** `ARC-10`
- **Purpose:** Measure stage-by-stage wall-clock time, CPU time, recursive child-process `peak RSS`, and 3-tier storage footprints.
- **Responsibilities:**
  - *Minimum Viable (`PH-01`–`PH-04`):* Capture `hardware_env.json`, wrap stages via `profile_stage()` separating download vs. compute time, track recursive child PIDs (`ISCE2`/`SNAPHU`), measure raw/scratch/retained GB, write `stage_metrics.json` & `cost_ledger.csv`.
  - *Deferred (`PH-07`–`PH-09`):* External HyP3/CDSE credit & cloud VM rate ledger columns.
- **Expected Inputs:** Stage name, run ID, config hash, process PID/work paths, optional credit counts.
- **Expected Outputs:** Structured JSON logs, `stage_metrics.json`, `hardware_env.json`, `cost_ledger.csv`, `run_summary.json`.
- **Dependencies:** `MOD-01`, `psutil`.
- **Internal Operations:** Snapshot host specs -> poll child PID RSS tree during context execution -> sum directory byte footprints -> serialize JSON/CSV.
- **Error Cases:** Unreadable PID stats (warn clearly without writing fake zeros), unwritable log path -> `TelemetryIOError`.
- **Testing Requirements:** Synthetic subprocess sleep/allocation tests verifying wall-clock, child-tree RSS, and JSON schema validity.
- **Integration Points:** Used as context manager across `MOD-03`–`MOD-09`; consumed by `MOD-08`.
- **Expected Artifacts:** `src/dhara_drishti/telemetry/{profiler.py, logger.py, manifest.py}` (defining `CostLedger`, `StageMetrics`), `tests/test_telemetry.py`.

```python
# PROPOSED / TO VERIFY interface sketch
@contextmanager
def profile_stage(stage_name: str, work_dir: Path, ledger: CostLedger) -> Iterator[StageMetrics]: ...
```

---

### `MOD-03` — Data Acquisition and Catalog Staging (`dhara_drishti.acquisition`)
- **Implementation status:** ASF metadata audit, exact window filtering, checksummed SAFE checkpoints and typed handoff are implemented. Local and opt-in checksum-pinned HTTPS DEM, orbit and calibration inputs are supported. Public ASF precise-orbit lookup, orbit retrieval and authenticated one-burst SAFE staging were smoke-tested. The acquisition-only CLI staged and verified all 61 approved Delhi epochs without launching co-registration. [Minimum viable acceptance](PH03_ACCEPTANCE.md). Optional ordered, checksum-pinned ISCE DEM candidates select the first source with full AOI coverage. The separate DEM preparation CLI discovers Copernicus GLO-30 tile keys, resolves checksum-pinned inputs from cache or opt-in HTTPS, and publishes a checked WGS84 ellipsoidal ISCE DEM bundle.
- **Module ID:** `MOD-03` | **Module Name:** `acquisition` | **Architecture:** `ARC-02`
- **Purpose:** Query SAR catalogs, diagnose 12-day acquisition gaps, download burst-level SLCs (`asf_search` + `burst2safe`), stage orbits/DEM, and fetch validation/context datasets.
- **Responsibilities:**
  - *Minimum Viable (`PH-02`–`PH-04`):* Query ASF `SLC-BURST` inventory (`asf_search`), emit acquisition-gap report (`acquisition_manifest.json`), repackage atomic bursts into ESA SAFE via `burst2safe`, download orbits (`sentineleof`) & DEM tiles, verify checksums, produce `InputManifest`.
  - *Deferred (`PH-05`, `PH-09`):* Optional downloaders for `HyP3`/`LiCSAR` (`B2`), UNR `DELH` GNSS `.tenv3`, `CGWB` India-WRIS (`X2`), and optional `NISAR` `GUNW` (`X1`).
- **Expected Inputs:** `CityConfig` (`AOI`, dates, track/direction), local `.netrc`/env auth (never committed).
- **Expected Outputs:** Local staged files in ignored `data/raw/`, tracked `acquisition_manifest.json`, and `InputManifest`.
- **Dependencies:** `MOD-01`, `MOD-02`, `asf_search`, `burst2safe`, `sentineleof` (optional `hyp3_sdk`/`requests`).
- **Internal Operations:** Search catalog -> compute 12-day gap summary -> fetch cached/missing bursts -> repackage SAFE -> verify checksums -> return `InputManifest`.
- **Error Cases:** Expired EDL token, empty query, corrupt archive, checksum failure -> bounded retry on HTTP 5xx, fail loudly on auth/checksum errors.
- **Testing Requirements:** Mocked API tests checking gap calculation, checksum verification, and manifest schema (no live downloads in unit tests).
- **Integration Points:** Invoked by `MOD-07`; hands `InputManifest` to `MOD-04` and cost stats to `MOD-02`.
- **Expected Artifacts:** `src/dhara_drishti/acquisition/{sentinel1.py, aux_data.py, manifest.py}`, `tests/test_acquisition.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def query_sar_inventory(city: CityConfig) -> AcquisitionInventory: ...
def stage_city_inputs(inventory: AcquisitionInventory, dest_dir: Path, ledger: CostLedger) -> InputManifest: ...
```

---

### `MOD-04` — Preprocessing and Co-registration (`dhara_drishti.preprocessing`)
- **Implementation status:** Minimum viable ISCE2 scope verified with a live two-epoch, two-burst CPU stack and the MOD-05 handoff. The manifest records estimated NESD shifts and independently measured post-resampling residuals. [PH-02 evidence](PH02_ACCEPTANCE.md#residual-offset-qc)
- **Module ID:** `MOD-04` | **Module Name:** `preprocessing` | **Architecture:** `ARC-03`
- **Purpose:** Subset study bursts/AOI and execute co-registration to a unified radar stack geometry.
- **Responsibilities:**
  - *Minimum Viable (`PH-04`):* Stage DEM/orbits for selected stack (`ISCE2 topsStack` provisional; `GMTSAR` fallback), execute single-reference geometric co-registration (activating `ESD` automatically only when stitching $\ge 2$ bursts), emit `CoregStackManifest` with azimuth/range offset QC.
  - *Deferred (`PH-06`–`PH-07`):* Tighter AOI crop mode (`crop_mode` lever) and optional `ISCE3 COMPASS` CSLC backend if `D2` switch-over triggers.
- **Expected Inputs:** `InputManifest` (`MOD-03`), `RunConfig` (`MOD-01`).
- **Expected Outputs:** `CoregStackManifest` (co-registered SLC burst paths, geometry LUTs lat/lon/elev/incidence, residual offset metrics).
- **Dependencies:** `MOD-01`, `MOD-02`, provisional backend (`ISCE2` or fallback `GMTSAR`).
- **Internal Operations:** Check free NVMe space -> prepare stack run config -> invoke backend co-registration subprocess under `MOD-02` profiler -> verify geometry LUTs & residuals.
- **Error Cases:** Low disk space, corrupt burst TIFF, co-registration divergence -> fail pre-flight on disk check, bubble backend `stderr` on failure.
- **Testing Requirements:** Unit tests for AOI burst intersection/disk-check logic and mocked backend wrapper invocations.
- **Integration Points:** Invoked by `MOD-07`; passes `CoregStackManifest` to `MOD-05`.
- **Expected Artifacts:** `src/dhara_drishti/preprocessing/{burst_prep.py, coregister.py}`, `tests/test_preprocessing.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def prepare_and_coregister(inputs: InputManifest, config: RunConfig, work_dir: Path, ledger: CostLedger) -> CoregStackManifest: ...
```

---

### `MOD-05` — Interferometry, Coherence, and Unwrapping (`dhara_drishti.interferometry`)
- **Implementation status:** Network builder (`dense_sbas`, `redundant_k`, `sparse_long_baseline`), ISCE2 interferogram/coherence wrappers (`DHARA_IFG_WORKERS`), and `SNAPHU` / `tophu` unwrapping adapters (`DHARA_SNAPHU_WORKERS`) are implemented and verified across the 230-pair Delhi NCR `B0` baseline and real two-epoch `SNAPHU` vs. `tophu` benchmark ([PH02_UNWRAP_BENCHMARK.md](PH02_UNWRAP_BENCHMARK.md)).
- **Module ID:** `MOD-05` | **Module Name:** `interferometry` | **Architecture:** `ARC-04`, `ARC-05`
- **Purpose:** Construct baseline pair graphs, form wrapped interferograms & coherence, apply optional filtering/masking, and run phase unwrapping.
- **Responsibilities:**
  - *Minimum Viable (`PH-04`):* Build connected conventional `SBAS` `PairNetwork` checking graph rank (`N - 1`), generate interferograms & coherence (`ISCE2` provisional), apply stack-default filtering, run `SNAPHU` unwrapping (benchmarking permissive `tophu` in parallel), emit `UnwrappedStackManifest`.
  - *Deferred (`PH-06`–`PH-07`):* Sparse long-baseline/redundant network pruning (`network_strategy`), adjustable `multilook_looks`, pre-unwrap coherence masking (`pre_unwrap_coherence_min`), `ps_only` vs `ps_ds`, or `Dolphin` mini-stack phase-linking (`D2` switch-over).
- **Expected Inputs:** `CoregStackManifest` (`MOD-04`), `RunConfig` (`MOD-01`).
- **Expected Outputs:** `PairNetwork` + `UnwrappedStackManifest` (wrapped/unwrapped IFGs, coherence rasters, connected-component masks, failed-pair log).
- **Dependencies:** `MOD-01`, `MOD-02`, `ISCE2` / `SNAPHU` (or `tophu` / `GMTSAR` / `Dolphin`).
- **Internal Operations:** Compute perp/temp baselines -> verify single connected component -> generate IFGs + coherence -> filter -> apply pre-unwrap mask -> unwrap -> verify non-empty connected components.
- **Error Cases:** Disconnected network from India acquisition gaps, over-strict coherence mask leaving 0 valid pixels, unwrapper OOM/timeout -> fail cleanly with graph/mask diagnostics.
- **Testing Requirements:** Deterministic unit tests for `PairNetwork` connectivity & sparsity algorithms plus synthetic wrapped-phase unwrapping checks.
- **Integration Points:** Invoked by `MOD-07`; passes `UnwrappedStackManifest` to `MOD-06`.
- **Expected Artifacts:** `src/dhara_drishti/interferometry/{network.py, ifg.py, unwrap.py}`, `tests/test_interferometry.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def build_pair_network(epochs: list[EpochMeta], strategy: NetworkConfig) -> PairNetwork: ...
def run_interferometry_and_unwrap(stack: CoregStackManifest, network: PairNetwork, config: RunConfig, work_dir: Path, ledger: CostLedger) -> UnwrappedStackManifest: ...
```

---

### `MOD-06` — Time-Series Inversion and Deformation Estimation (`dhara_drishti.deformation`)
- **Implementation status:** SBAS inversion, MintPy bridge, phase-closure diagnostics, `DEC-19` reference anchoring, and LOS velocity + uncertainty estimation are implemented and verified on the 61-epoch Delhi NCR `B0` stack (`934,462` valid pixels, `-87.26 mm/yr` peak `LOS`, `INT-2 = PASSED`).
- **Module ID:** `MOD-06` | **Module Name:** `deformation` | **Architecture:** `ARC-06`
- **Purpose:** Invert unwrapped interferograms into epoch displacements, `LOS` deformation velocities (`mm/yr`), and formal uncertainty rasters.
- **Responsibilities:**
  - *Minimum Viable (`PH-04`):* Configure & invoke `MintPy` (`smallbaselineApp.py` / Python API) to check network rank, anchor to stable reference region, invert SBAS network to displacement cube, fit linear `LOS` velocity (`mm/yr`) + formal standard error (`mm/yr`), export `DeformationProductManifest` with explicit `LOS` metadata.
  - *Deferred (`PH-05`–`PH-09`):* Phase-closure / `bridging` MST unwrapping correction (if `PH-05` reveals jumps), DEM residual & optional ERA5/`PyAPS` tropospheric check, and dual-geometry vertical decomposition (only if both asc & desc tracks complete `PH-02`).
- **Expected Inputs:** `UnwrappedStackManifest` (`MOD-05`), `CoregStackManifest` LUTs (`MOD-04`), `RunConfig` (`MOD-01`).
- **Expected Outputs:** `DeformationProductManifest` (`LOS` velocity grid, std-error grid, epoch displacement HDF5, temporal coherence/closure mask, reference coordinates).
- **Dependencies:** `MOD-01`, `MOD-02`, `MintPy`, `numpy`, `scipy`.
- **Internal Operations:** Prepare `MintPy` input config -> verify network rank & reference stability -> invert pairs -> estimate velocity & uncertainty -> package `DeformationProductManifest`.
- **Error Cases:** Singular matrix, NaN/unstable reference point, dimension mismatch -> raise `InversionError`.
- **Testing Requirements:** Synthetic displacement cube tests verifying exact recovery of linear velocity (`mm/yr`), seasonal aliasing sensitivity, and formal standard error math.
- **Integration Points:** Invoked by `MOD-07`; passes `DeformationProductManifest` to `MOD-08` and `MOD-09`.
- **Expected Artifacts:** `src/dhara_drishti/deformation/{inversion.py, closure.py, velocity.py}`, `tests/test_deformation.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def estimate_deformation(unwrapped: UnwrappedStackManifest, config: RunConfig, work_dir: Path, ledger: CostLedger) -> DeformationProductManifest: ...
```

---

### `MOD-07` — Pipeline Runner and Budget Experiment Orchestrator (`dhara_drishti.orchestrator`)
- **Implementation status:** `run_single_experiment()` (`runner.py`), `ExperimentRunResult` (`schemas.py`), and `run_budget_sweep()` (`sweep.py`) are implemented and verified across synthetic end-to-end tests (`tests/test_wsa_runner.py`, `tests/test_orchestrator_sweep.py`) plus warm-coreg `PH-07` `D3` sweeps; the 61-epoch `B0` baseline (`M4`) ran stage-wise via shared contracts (`docs/evidence/ph04/stage3_summary.json`).
- **Module ID:** `MOD-07` | **Module Name:** `orchestrator` | **Architecture:** `ARC-07`
- **Purpose:** Execute both baseline (`B0`) and budgeted sweeps (`D3`) through one unified pipeline while enforcing workspace isolation and an explicit boundary between baseline execution and parameter sweeps.
- **Ownership & Sub-Module Division (`DEC-17`):**
  - **Shared Run Contract (`orchestrator/schemas.py` — Owner: Sohan, `WS-A`):** Defines the `ExperimentRunResult` schema shared across `runner.py`, `sweep.py`, and `MOD-08` (`run_id`, `city_id`, `experiment_id`, `config_hash`, `status` [`COMPLETED` | `FAILED`], `cache_state` [`cold` | `warm_coreg`], `work_dir`, `run_summary_path`, `cost_ledger`, optional `deformation_manifest`, `failed_stage`, `error_message`).
  - **Baseline Execution Core (`orchestrator/runner.py` — Owner: Sohan, `WS-A`):** Owns `run_single_experiment()`, which initializes `CostLedger` (`MOD-02`), executes a single validated `RunConfig` end-to-end (`MOD-03` -> `MOD-04` -> `MOD-05` -> `MOD-06`) under `profile_stage()`, and writes `run_summary.json` + `cost_ledger.csv`.
  - **Experimental Sweeps (`orchestrator/sweep.py` — Owner: Yash Mishra, `WS-B`):** Owns `build_sweep_configs()` and `run_budget_sweep()`, which expand parameter-lever matrices (`PH-07`) into validated `RunConfig` instances and delegate **every** run exclusively through Sohan's `run_single_experiment()` contract—never bypassing `runner.py` or duplicating stage logic. Exact `SweepConfig` / backend parameter keys remain `PROPOSED` / `TO VERIFY` pending `PH-01`–`PH-02` stack verification (`DEC-09`).
- **Responsibilities:**
  - *Minimum Viable (`PH-04`, `runner.py` + `schemas.py` — Sohan):* Single-run baseline runner chaining `MOD-03` -> `MOD-04` -> `MOD-05` -> `MOD-06` for `B0`, enforcing isolated workspaces and logging `CostLedger` + `run_summary.json`.
  - *Deferred (`PH-07`–`PH-08`, `sweep.py` — Yash Mishra):* Parameter-matrix expansion, cold vs. warm cache isolation (`warm_coreg`), and cross-city sweep execution through `run_single_experiment()`.
- **Expected Inputs:** `RunConfig` (for `runner.py`) or `(base_config: RunConfig, sweep_spec: SweepConfig)` (for `sweep.py`), plus `force_cold_cache` flag.
- **Expected Outputs:** Isolated `ExperimentRunResult` (or `list[ExperimentRunResult]`) pointing to `DeformationProductManifest` and `CostLedger`.
- **Dependencies:** `MOD-01`–`MOD-06` (`sweep.py` depends strictly on `MOD-01`, `orchestrator/schemas.py`, and `runner.py`; never imports `MOD-08` or `MOD-09`).
- **Internal Operations:** Resolve isolated run dir by `(city_id, exp_id, hash)` -> if `force_cold_cache=False`, permit verified matching `CoregStackManifest` reuse (`warm_coreg`), else run `"cold"` -> invoke stages inside `MOD-02` profiler -> persist `run_summary.json`; `sweep.py` iterates validated `RunConfig`s over `run_single_experiment()`.
- **Error Cases:** Pre-flight config errors, duplicate `run_id`, or invalid sweep parameter combinations fail loudly before stage execution; runtime failures inside `MOD-03`–`MOD-06` persist partial diagnostics (`run_summary.json` with `status="FAILED"`, `failed_stage`, `error_message`) and return `ExperimentRunResult(status="FAILED", ...)`. `run_budget_sweep()` respects `SweepConfig` error policy (continuing independent runs or halting cleanly), while `scripts/run_pipeline.py` exits non-zero on a failed single run.
- **Testing Requirements:** Mocked stage tests proving `B0` (`runner.py`) and `EXP-*` (`sweep.py` -> `runner.py`) traverse identical stage contracts, handle `FAILED` runs cleanly, and isolate run directories/cache states.
- **Integration Points:** Primary CLI entrypoint (`scripts/run_pipeline.py`); outputs fed to `MOD-08` (Saksham) and `MOD-09` (Shivani).
- **Expected Artifacts:** `src/dhara_drishti/orchestrator/{schemas.py, runner.py, sweep.py}`, `scripts/run_pipeline.py`, `tests/test_orchestrator.py`.

```python
# PROPOSED / TO VERIFY explicit core-vs-sweep interface contracts
# Owned by Sohan (WS-A) in orchestrator/runner.py:
def run_single_experiment(config: RunConfig, force_cold_cache: bool = False) -> ExperimentRunResult: ...

# Owned by Yash Mishra (WS-B) in orchestrator/sweep.py (delegates to run_single_experiment):
def build_sweep_configs(base_config: RunConfig, sweep_spec: SweepConfig) -> list[RunConfig]: ...
def run_budget_sweep(base_config: RunConfig, sweep_spec: SweepConfig, force_cold_cache: bool = False) -> list[ExperimentRunResult]: ...
```

---

### `MOD-08` — Evaluation, Validation, and Quality-Gate Engine (`dhara_drishti.evaluation`)
- **Implementation status:** UTM grid alignment, spatial block-averaging, `B1`/`CGWB`/`UNR` checks, Grade `A/B/C` classification, `DEC-12` gate verdict engine, Pareto frontier selection, and `PH-08` transfer compiler (`scripts/run_ph07_sweep_eval.py`, `scripts/compile_ph08_transfer.py`) are implemented and verified across `PH-05`–`PH-07` evidence (`ph05_baseline_eval.json`, `ph06_bottleneck_report.json`).
- **Module ID:** `MOD-08` | **Module Name:** `evaluation` | **Architecture:** `ARC-09`
- **Purpose:** Reproject/align maps onto common `UTM` grids, compare `EXP-*` vs `B0`, run independent sanity checks, and enforce paired cost-quality gates.
- **Responsibilities:**
  - *Minimum Viable (`PH-05`–`PH-06`):* Align grids on exact `UTM` CRS, compute stable-area residual floor $\sigma_{\text{stable}}$, compare against `B1` published hotspot zones and optional `B2` / `DELH` GNSS, compute `Grade A/B/C` classification.
  - *Deferred (`PH-07`–`PH-08`):* Run block-averaged bulk comparison + un-coarsened `Delta_Hotspot` peak checks under strict `NoData` intersection masks, spatially thinned block correlations, full pre-registered `GateConfig` `PASS`/`FAIL` evaluator, and leave-one-city-out `transfer_matrix.csv`.
- **Expected Inputs:** Baseline & candidate `ExperimentRunResult`s, `GateConfig`, auxiliary validation references (`B1`, `DELH` GNSS, `CGWB`).
- **Expected Outputs:** `EvaluationReport` (`PairedEvaluationResult`, `comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv`).
- **Dependencies:** `MOD-01`, `MOD-02`, `MOD-06`, `MOD-07` (schemas), `rasterio`, `pyproj`, `numpy`, `scipy`.
- **Internal Operations:** Reproject to common `UTM` grid -> build strict intersection mask & log coverage loss -> block-average coarsening + hotspot peak eval -> block-sample stats -> evaluate 5 gate conditions -> enforce paired cost+quality serialization.
- **Error Cases:** Missing `B0` reference, `ExperimentRunResult.status == "FAILED"` / missing `deformation_manifest`, mismatched dates/AOI, attempting to emit cost savings without paired quality metrics -> raise `EvaluationContractError` or record explicit `FAIL` without zero-filling.
- **Testing Requirements:** Synthetic raster tests checking exact grid alignment, `NoData` non-imputation, block-averaging math, spatial thinning, gate `PASS`/`FAIL`, and paired reporting invariant.
- **Integration Points:** Consumes `MOD-07`; passes `EvaluationReport` to `MOD-09`.
- **Expected Artifacts:** `src/dhara_drishti/evaluation/{align.py, metrics.py, checks.py, gate.py, report.py}`, `tests/test_evaluation.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def evaluate_against_baseline(baseline: ExperimentRunResult, candidate: ExperimentRunResult, gate: GateConfig) -> PairedEvaluationResult: ...
```

---

### `MOD-09` — Map Generation and Visualisation (`dhara_drishti.mapping`)
- **Implementation status:** UTM GeoTIFF exporter, paired city deformation/Pareto/multi-city plots, optional `X1` (`NISAR`) & `X2` (`CGWB`) overlays, `scripts/export_map_bundle.py`, and `INT-1`–`INT-4` release verification (`scripts/verify_int4_release.py`, `python -m dhara_drishti.integration`) are implemented and verified on Delhi NCR `B0` (`EPSG:32643`, `INT-2` & `INT-4` `PASSED`).
- **Module ID:** `MOD-09` | **Module Name:** `mapping` | **Architecture:** `ARC-08`
- **Purpose:** Export geocoded masked GeoTIFFs (`mm/yr` LOS + uncertainty), cost-quality trade-off plots, and optional post-core `X1`/`X2` overlays.
- **Responsibilities:**
  - *Minimum Viable (`PH-04`–`PH-05`):* Export `UTM` GeoTIFFs (`velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`) with embedded `LOS`/date/grade/config metadata and render city deformation + stage-cost bar chart.
  - *Deferred (`PH-07`–`PH-09`):* Pareto cost-vs-quality plots, multi-city comparison grids, and optional `X1` (NISAR spatial check) / `X2` (CGWB well overlay).
- **Expected Inputs:** `DeformationProductManifest` (`MOD-06`), `EvaluationReport` (`MOD-08`), `CityConfig` (`MOD-01`), optional `X1`/`X2`.
- **Expected Outputs:** `MapBundlePaths` (GeoTIFFs + `PNG`/`PDF` figures).
- **Dependencies:** `MOD-01`, `MOD-02`, `MOD-08`, `rasterio`, `pyproj`, `matplotlib`.
- **Internal Operations:** Reproject/mask -> embed GeoTIFF tags -> render city map + uncertainty + cost chart -> save & record retained disk GB.
- **Error Cases:** Missing CRS, empty valid pixel array, shape mismatch -> raise `MappingError`.
- **Testing Requirements:** Synthetic array tests verifying GeoTIFF CRS tags, `NoData` preservation, and empty-mask rejection.
- **Integration Points:** Terminal visualization/export layer.
- **Expected Artifacts:** `src/dhara_drishti/mapping/{geotiff.py, plots.py, overlays.py}`, `tests/test_mapping.py`.

```python
# PROPOSED / TO VERIFY interface sketch
def export_deformation_geotiffs(product: DeformationProductManifest, out_dir: Path, city: CityConfig) -> MapBundlePaths: ...
def render_cost_quality_figure(eval_results: list[PairedEvaluationResult], out_path: Path) -> Path: ...
```

---

## 5. Traceability Matrices

### 5.1 Architecture-to-Module Traceability Table

| Architecture Component | Workflow Coverage | Implementing Module | Status |
|---|---|---|---|
| `ARC-01` Configuration & Budget Control | Cross-cutting schema & hashing | `MOD-01` (`config`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-02` Data Acquisition Gateway | Burst staging, gap audit, aux fetch | `MOD-03` (`acquisition`) | `COMPLETE` (minimum viable) |
| `ARC-03` Data Prep & Co-registration | Burst prep, DEM/orbits, co-registration (`ESD` if multi-burst) | `MOD-04` (`preprocessing`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-04` Interferogram & Coherence Engine | Pair network, IFGs, coherence | `MOD-05` (`interferometry`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-05` Phase Filtering & Unwrapping | Optional filtering, masking, `SNAPHU`/`tophu` unwrapping | `MOD-05` (`interferometry`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-06` Time-Series & Deformation Estimator | `MintPy` inversion, closure/tropo (opt.), LOS velocity + std error | `MOD-06` (`deformation`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-07` Pipeline & Sweep Orchestrator | Shared `B0` runner + `D3` sweep runner | `MOD-07` (`orchestrator`) | `IMPLEMENTED` / `ACTIVE` |
| `ARC-08` Map Generation & Export | `UTM` GeoTIFFs, masks, cost-quality plots, optional `X1`/`X2` | `MOD-09` (`mapping`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-09` Validation & Quality-Gate Engine | Grid alignment, block stats, `Grade A/B/C`, gate verdicts | `MOD-08` (`evaluation`) | `IMPLEMENTED` / `VERIFIED` |
| `ARC-10` Telemetry, Profiling & Provenance | Recursive RSS/CPU/disk timers & `run_summary.json` | `MOD-02` (`telemetry`) | `IMPLEMENTED` / `VERIFIED` |

### 5.2 Module-to-Expected-Artifact Traceability Table

| Module ID | Planned Source Code | Planned Tracked Configs / Manifests | Planned Local Outputs (Ignored) | Test Suite |
|---|---|---|---|---|
| `MOD-01` | `dhara_drishti/config/` | `configs/cities/*.yaml`, `configs/experiments/*.yaml`, `configs/gates/*.yaml` | Resolved config snapshot + hash | `tests/test_config.py` |
| `MOD-02` | `dhara_drishti/telemetry/` | Telemetry schema definition | `stage_metrics.json`, `hardware_env.json`, `cost_ledger.csv`, `run_summary.json` | `tests/test_telemetry.py` |
| `MOD-03` | `dhara_drishti/acquisition/` | `acquisition_manifest.json` (IDs, gaps, checksums) | `InputManifest` + staged SAFE bursts, orbits, DEM, CGWB/GNSS | `tests/test_acquisition.py` |
| `MOD-04` | `dhara_drishti/preprocessing/` | Co-registration QC summary JSON | `CoregStackManifest` + aligned SLC bursts + geometry LUTs | `tests/test_preprocessing.py` |
| `MOD-05` | `dhara_drishti/interferometry/` | `PairNetwork` edge list CSV/JSON | `UnwrappedStackManifest` + IFGs, coherence, components | `tests/test_interferometry.py` |
| `MOD-06` | `dhara_drishti/deformation/` | Reference point & closure summary JSON | `DeformationProductManifest` + displacement HDF5, LOS vel & std error | `tests/test_deformation.py` |
| `MOD-07` | `dhara_drishti/orchestrator/`, `scripts/run_pipeline.py` | Sweep matrix manifest | Isolated `ExperimentRunResult` workspaces | `tests/test_orchestrator.py` |
| `MOD-08` | `dhara_drishti/evaluation/` | `comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv` | `EvaluationReport` + diagnostic residual plots | `tests/test_evaluation.py` |
| `MOD-09` | `dhara_drishti/mapping/` | Colorbar / map style presets | `MapBundlePaths` (`velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`, figures) | `tests/test_mapping.py` |
