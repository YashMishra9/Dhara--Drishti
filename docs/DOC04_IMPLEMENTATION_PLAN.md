# DOC04 — Implementation Plan

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.5 | **Status:** `COMPLETED (Bounded PH-08)` (`PH-01`–`PH-07`, `PH-09`–`PH-10` Complete [`M1`–`M7`, `M9`–`M10`]; `PH-08` 3-Epoch Screening + `B2` LiCSAR Complete; Full 58/61-Ep ASF Deferred on Throttled Link) | **Last Updated:** 2026-12-15

---

## 1. Planning Principles & Phase Convention (`CONFIRMED`)

- **Consistent Phase Convention:**
  - **Documentation Foundation (`Complete`):** Establishing project definition, architecture, module interfaces, evaluation rules, research comparison, and governance docs (`DEL-01`) **before** writing code. Repository/environment setup (`PH-01`) is **not** marked complete merely because documentation exists.
  - **`PH-01` — Repository & Environment Setup (`Complete`, `M1`):** Initialized `pyproject.toml`, `src/`/`configs/`/`tests/` directories, CPU Python environment (`conda-forge` on Linux/WSL2 & Windows lockfile), and base `MOD-01`/`MOD-02` utilities.
  - **`PH-02` — Dataset Research & Toolchain Verification (`Complete`, `M2`):** Executed live `asf_search`/`DELH`/`CGWB`/`LiCSAR`/`NISAR` queries and local 2-burst `ISCE2`/`burst2safe`/`SNAPHU`/`tophu`/`MintPy` CPU smoke tests.
  - **`PH-03` — Pilot Study-Area Selection (`Complete`, `M3`):** Locked **Delhi NCR** (`DEC-10`) invariants, pre-registered gate schema, and checksummed 61-epoch SAFE/orbit/DEM staging.
  - **`PH-04` — Conventional Baseline (`Complete`, `M4`):** Built and executed the reproducible un-optimised 61-epoch, 230-pair SBAS baseline (`B0`) for Delhi NCR.
  - **`PH-05`–`PH-06` — Baseline Profiling & Bottleneck Gate (`Complete`, `M5`–`M6`):** Quantified 5-stage runtime/CPU/RSS/storage, validated `B1` (`Garg et al., 2022`), diagnosed `filtering_unwrapping` (`SNAPHU`, `47.58%`) as dominant, and locked `DEC-12` gate (`Path A: D3`).
  - **`PH-07` — Optimisation Experiments (`Completed`, `M7`, [PH07_ACCEPTANCE.md](PH07_ACCEPTANCE.md)):** Controlled `D3-001`–`D3-009` sweeps (`0/9` pass locked `DEC-12` gate; `D3-009` `tophu_icu` evaluated, `D3-008` `0.0%` mask collapse verified) and 4-pt `B0` scaling compiled (`docs/evidence/ph07/`).
- **Dependency-driven phases, no arbitrary dates:** Work advances strictly by verified phase exit gates rather than invented calendar deadlines.
- **Workstream & Module Ownership (`DEC-17`):** Primary task and module ownership follows the confirmed workstream allocation in [TEAM_AND_TASKS.md](TEAM_AND_TASKS.md) (`WS-A`: Sohan; `WS-B`: Yash Mishra; `WS-C`: Saksham; `WS-D`: Shivani), while PR reviewers and secondary support remain **`TBD`**.
- **Baseline-First Coding Milestone (`DEC-07`):** No computational optimisation experiment may begin until a reproducible conventional baseline (`B0`) runs end-to-end and is profiled on one evidence-selected city.

---

## 2. Development Workflow (`CONFIRMED`)

```mermaid
flowchart TD
    PH01["PH-01: Repo & Environment Setup"] --> PH02["PH-02: Dataset & Toolchain Selection"]
    PH02 --> PH03["PH-03: Pilot Study-Area Selection & Gate Lock"]
    PH03 --> PH04["PH-04: Conventional Baseline B0 (FIRST CODING MILESTONE)"]
    PH04 --> PH05["PH-05: Baseline Profiling & Evaluation"]
    PH05 --> PH06["PH-06: Bottleneck Diagnosis & Architecture Gate"]
    PH06 -->|Unwrapping/Pixel/Pair Dominates: D3| PH07["PH-07: Controlled Optimisation Sweeps"]
    PH06 -->|Phase Linking Dominates: D2 Switch| PH07
    PH06 -->|Laptop B0 Infeasible: VM or D1 Fallback| PH07
    PH07 --> PH08["PH-08: Multi-City Transfer Testing"]
    PH08 --> PH09["PH-09: Final Maps & Optional X1/X2"]
    PH09 --> PH10["PH-10: Testing, Docs & Demonstration"]
```

---

## 3. Milestone and Dependency Matrix

| Milestone | Phase | Summary | Hard Prerequisites | Target Modules | Owner | Status |
|---|---|---|---|---|---|---|
| `M1` | `PH-01` | Reproducible Python CPU dev environment, package skeleton, and `MOD-01`/`MOD-02` core utilities | Foundation Docs (`DEL-01`) | `MOD-01`, `MOD-02` | Sohan (`WS-A`) | `COMPLETE` (2026-12-10) |
| `M2` | `PH-02` | Live satellite gap inventories, `DELH`/`CGWB`/`LiCSAR` queries, & local CPU smoke test of provisional stack | `M1` | Research & `MOD-03` checks | Sohan (`WS-A`), Saksham (`WS-C`), Yash Mishra (`WS-B`) | `COMPLETE` (2026-12-10) |
| `M3` | `PH-03` | Approved Southwest Delhi pilot, fixed invariants, preregistered gate schema and verified staged manifest | `M2` | `MOD-01`, `MOD-03` | Sohan (`WS-A`) + Team sign-off | `COMPLETE` (2026-12-10) |
| **`M4` (First Major Coding Milestone)** | **`PH-04`** | **Reproducible conventional baseline (`B0`) running end-to-end on the pilot city** | **`M1`, `M2`, `M3`** | **`MOD-03`–`MOD-07`** | **Sohan (`WS-A`) & Yash Mishra (`WS-B`)** | **`COMPLETE` (2026-12-11)** |
| `M5` | `PH-05` | Stage-by-stage CPU/RAM/storage profile of `B0` + sanity checks (`B1`, optional `B2`, stable-area floor) | `M4` | `MOD-02`, `MOD-08` | Sohan (`WS-A`) & Saksham (`WS-C`) | `COMPLETE` (2026-12-11) |
| `M6` | `PH-06` | Bottleneck diagnosis, numerical quality-gate lock, and formal D3/D2/D1 go/no-go decision | `M5` | `DECISION_LOG.md`, `EVALUATION_PROTOCOL.md` | Yash Mishra (`WS-B`) & Saksham (`WS-C`) | `COMPLETE` (2026-12-11) |
| `M7` | `PH-07` | Controlled lever sweeps (`D3-001`–`009`) on pilot city with paired cost-vs-quality curves & scaling | `M6` | `MOD-05`, `MOD-07`, `MOD-08` | Yash Mishra (`WS-B`) & Saksham (`WS-C`) | `COMPLETED` (`0/9` Pass) |
| `M8` | `PH-08` | Config-only Track 34 Ahmedabad 3-ep screening + `B2` LiCSAR checks (`Delhi`, `Kolkata`) | `M7` | `MOD-01`, `MOD-07`, `MOD-08` | Yash Mishra (`WS-B`) & Saksham (`WS-C`) (`DEC-20`) | `COMPLETED (Bounded: Full 58/61-ep ASF Deferred)` |
| `M9` | `PH-09` | Final masked `mm/yr` maps, uncertainty layers, Pareto charts, CGWB/B2 overlays & PDF/CSV deliverables | `M8` | `MOD-09` | Shivani (`WS-D`) | `COMPLETED` |
| `M10` | `PH-10` | Cross-platform `pytest`, frontend QA/build, `INT-4` hygiene gate, and doc closure audit | `M9` | All (`MOD-01`–`MOD-09`) | Shivani (`WS-D`, Integration) | `COMPLETED` |

---

## 4. Detailed Phase Specifications (`PH-01` – `PH-10`)

### `PH-01` — Repository and Environment Setup
- **Objective:** Create a clean, reproducible CPU-only Python environment, package structure, configuration loader (`MOD-01`), and stage profiler (`MOD-02`).
- **Prerequisites:** Foundation documentation (`DEL-01`) reviewed by all four team members.
- **Tasks (Owner: Sohan [`WS-A`]):**
  1. Verify team laptop OS capabilities (native Linux, macOS, or Windows WSL2 for C/InSAR tools).
  2. Initialize `pyproject.toml`, `src/dhara_drishti/`, `configs/`, `tests/`, and `scripts/` per [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md).
  3. Implement `MOD-01` (`config` schema validation & config hashing) and `MOD-02` (`telemetry` wall-clock, child-tree RSS, disk footprint logger).
  4. Configure formatting/linting (`ruff` candidate) and CI/local `pytest` runner.
- **Dependencies:** None (first operational phase after documentation).
- **Expected Outputs:** Installable local Python package, working `MOD-01` and `MOD-02` modules, hardware environment snapshot script.
- **Deliverables:** `M1` environment lockfile & base telemetry harness.
- **Testing Requirements:** Unit tests in `tests/test_config.py` and `tests/test_telemetry.py` passing on every teammate's laptop CPU.
- **Completion Criteria:** Any teammate can clone the repo, create the CPU environment cleanly without GPU packages, and run `pytest` green.
- **Risks and Blockers:** Cross-OS discrepancies (Windows vs. WSL2/Linux) for geospatial C extensions (`GDAL`, `ISCE`, `SNAPHU`).
- **Exit Conditions:** `M1` verified; `PROJECT_STATUS.md` updated to `PH-01 Complete`.

---

### `PH-02` — Dataset Research and Selection
- **Objective:** Verify satellite archives, acquisition completeness, candidate InSAR processing toolchains, software licenses, and auxiliary validation sources across all three initial target cities.
- **Prerequisites:** `PH-01` complete (or data research subtasks may run in parallel once repo exists).
- **Tasks (Owner: Sohan [`WS-A`] catalog/install; Yash Mishra [`WS-B`] unwrapping check; Saksham [`WS-C`] GNSS/CGWB/reference audit):**
  1. Query ASF DAAC (`asf_search`) and CDSE catalogs for Sentinel-1 IW `SLC-BURST` history, asc/desc tracks, and 2021–2026 missed-acquisition gaps over Delhi NCR, Kolkata, and Ahmedabad.
  2. Query COMET-LiCSAR portal for active frame IDs (`OOOP_AAAAA_BBBBBB`) and confirm HyP3 credit budgets for `B2` checks.
  3. Install and CPU smoke-test the provisional stack (`asf_search` + `burst2safe` + `ISCE2 topsStack` + `MintPy` on Linux/WSL2) using 2 bursts; benchmark `tophu` (`Apache-2.0/BSD-3-Clause`) vs `SNAPHU`, and verify `GMTSAR + MintPy` as local fallback if needed.
  4. Verify `DELH`/`DELI` UNR GNSS active date span, search alternative Kolkata/Ahmedabad CORS/IGS sites, inspect CGWB India-WRIS station density, and check post-21 Oct 2026 NISAR `GUNW` availability.
- **Dependencies:** `PH-01`, free Earthdata Login & CDSE credentials.
- **Expected Outputs:** Updated [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md) resolving `TO VERIFY` items, plus candidate toolchain decision record in [DECISION_LOG.md](DECISION_LOG.md).
- **Deliverables:** Part of `DEL-02` (Dataset & Toolchain Verification Report).
- **Testing Requirements:** Minimal 2-scene synthetic or tiny burst smoke test proving chosen co-registration/unwrapping toolchain executes on CPU laptop without CUDA.
- **Completion Criteria:** Primary InSAR stack selected (`DEC-09`), license risks resolved, and exact scene inventories documented for all three cities.
- **Risks and Blockers:** Earthdata/CDSE queue delays; chosen toolchain failing to install on team hardware; severe Sentinel-1 gaps in a target city.
- **Exit Conditions:** Toolchain choice recorded in `DECISION_LOG.md` as `CONFIRMED`; `DATA_AND_RESEARCH.md` feasibility columns populated with verified evidence.

---

### `PH-03` — Initial Study-Area Selection
- **Objective:** Select the first pilot study city, lock its exact AOI polygon, orbit track, fixed multi-year study period, and pre-register the quality-gate schema prior to coding the baseline.
- **Prerequisites:** `PH-02` inventory and toolchain selection complete.
- **Tasks (Owner: Sohan [`WS-A`] staging & config; Team sign-off on `DEC-10`/`DEC-11`):**
  1. Review `PH-02` verification results against the pilot recommendation (**Delhi NCR** burst-cropped SW corridor `PROPOSED`, **Ahmedabad** backup) using objective acquisition completeness, reference availability, and burst-count estimates.
  2. Confirm team approval of pilot city (`DEC-10`), baseline method (`SBAS [PROPOSED]`), and geometry scope (`DEC-11` single-track `LOS` primary vs asc+desc) and define burst-cropped AOI + reference point in `configs/cities/<pilot>.yaml`.
  3. Lock the invariant acquisition date span and track to hold fixed across `B0` and `EXP-*` sweeps (`EVALUATION_PROTOCOL.md` Section 2.5).
  4. Implement `MOD-03` (`acquisition`) using `asf_search` + `burst2safe` to stage bursts/DEM/orbits and log gap manifests (`acquisition_manifest.json`).
  5. Draft the `configs/gates/quality_gate.yaml` structure (keeping numerical bounds `TO BE DEFINED AFTER BASELINE` until `PH-06`).
- **Dependencies:** `PH-02`, `MOD-01`, `MOD-02`.
- **Expected Outputs:** Locked pilot city YAML config, `acquisition_manifest.json`, verified staged SLC/DEM/orbit cache on local disk.
- **Deliverables:** Part of `DEL-02` (Pilot City Selection Matrix & Staged Dataset Manifest).
- **Testing Requirements:** Unit tests for `MOD-03` (`tests/test_acquisition.py`) verifying checksum validation, gap reporting, and retry logic.
- **Completion Criteria:** Pilot city dataset fully staged locally with zero corrupted granules and documented acquisition-gap profile.
- **Risks and Blockers:** Bandwidth limits for multi-year SLC downloads; missing DEM tiles or orbit files.
- **Exit Conditions:** `DEC-10` updated in `DECISION_LOG.md`; pilot `acquisition_manifest.json` committed.

---

### `PH-04` — Conventional Baseline Implementation (**First Major Coding Milestone**)
- **Objective:** **Establish a reproducible conventional baseline (`B0`) for one selected city before attempting any optimisation.**
- **Prerequisites:** `PH-01`, `PH-02`, `PH-03` complete; pilot dataset staged.
- **Tasks (Owners: Sohan [`WS-A`: `MOD-04`, `MOD-07` `B0` core] & Yash Mishra [`WS-B`: `MOD-05`, `MOD-06`]; Integration: Shivani [`WS-D`]):**
  1. Implement `MOD-04` (`preprocessing`: AOI/burst subsetting, DEM/orbit staging, co-registration wrapper).
  2. Implement `MOD-05` (`interferometry`: standard dense/SBAS pair network builder, interferogram generation, coherence estimation, filtering, standard unwrapping).
  3. Implement `MOD-06` (`deformation`: phase-closure diagnostics, stable reference anchoring, time-series inversion, LOS velocity `mm/yr` & standard error estimation).
  4. Implement `MOD-07` (`orchestrator/schemas.py` and `orchestrator/runner.py`) single-run runner executing `B0` end-to-end from `configs/experiments/baseline_b0.yaml`.
  5. Run `B0` on the pilot city from scratch on laptop CPU (or document cleanly if laptop fails and triggers VM fallback evaluation).
- **Dependencies:** `PH-03`, selected InSAR backend.
- **Expected Outputs:** Complete `B0` LOS velocity map, standard-error map, coherence/closure masks, and raw stage telemetry logs.
- **Deliverables:** `DEL-03` (Reproducible Conventional Baseline Pipeline & Initial Pilot Map).
- **Testing Requirements:**
  - Unit tests (`test_preprocessing.py`, `test_interferometry.py`, `test_deformation.py`, `test_orchestrator.py`) passing on synthetic/mocked data.
  - End-to-end reproducible `B0` completion check producing non-empty valid masked pixels and zero unhandled exceptions.
- **Completion Criteria:** `B0` runs reproducibly via a single command from `configs/experiments/baseline_b0.yaml` on the selected pilot city.
- **Risks and Blockers:** Laptop out-of-memory or multi-day runtime during `B0` (`RSK-01`); co-registration divergence; disconnected pair network due to Sentinel-1 gaps.
- **Exit Conditions:** `B0` outputs archived locally with immutable run manifest; `M4` milestone reached.

---

### `PH-05` — Baseline Profiling and Evaluation
- **Objective:** Measure exact stage-by-stage computational costs of `B0` and validate geophysical plausibility against independent sanity references.
- **Prerequisites:** `PH-04` (`M4`) complete.
- **Tasks (Owners: Sohan [`WS-A`: `MOD-02` profile] & Saksham [`WS-C`: `MOD-08` sanity checks]):**
  1. Implement core comparison & sanity-check functions in `MOD-08` (`evaluation`: stable-area noise floor, published hotspot comparison `B1`, optional `B2` HyP3/LiCSAR comparison, block-subsampled metrics).
  2. Compile complete `B0` stage cost ledger from `MOD-02` logs (download time kept separate; cold vs. warm cache noted; wall-clock, CPU-hours, peak RSS, raw/scratch/retained GB).
  3. Verify whether `B0` recovers known hotspot locations, deformation signs, and expected velocity scales reported in `B1` literature without implying `B0` is ground truth.
  4. Record baseline stable-area velocity residual floor and per-pixel uncertainty distribution.
- **Dependencies:** `PH-04`, published comparison references (`B1`), optional `B2` pairs.
- **Expected Outputs:** Complete `B0` stage resource profile, `B1` hotspot sanity-check report, baseline residual diagnostics.
- **Deliverables:** First half of `DEL-04` (Baseline Cost Profile & Sanity Evaluation).
- **Testing Requirements:** `tests/test_evaluation.py` validating metric math, spatial block subsampling, and sanity-check formatting.
- **Completion Criteria:** Every `B0` stage has measured runtime, memory, and disk figures, and `B0` passes basic physical plausibility checks against `B1`.
- **Risks and Blockers:** `B0` fails to detect known hotspots due to reference-point error or severe unwrapping jump.
- **Exit Conditions:** Baseline profile and sanity check signed off in `PROJECT_STATUS.md`.

---

### `PH-06` — Identification of Computational Bottlenecks (Architecture Gate)
- **Objective:** Diagnose empirically where CPU/RAM/disk costs concentrate in `B0`, lock numerical quality-gate thresholds, and make an evidence-based architectural routing decision (`D3` vs. `D2` vs. `D1` / VM fallback).
- **Prerequisites:** `PH-05` complete.
- **Tasks (Owners: Yash Mishra [`WS-B`] & Saksham [`WS-C`], with Team gate sign-off):**
  1. Analyze stage percentages (e.g., testing whether phase unwrapping `ARC-05` truly dominates laptop CPU time or whether co-registration/interferometry/IO dominates).
  2. Select and freeze numerical quality-gate tolerances (`configs/gates/quality_gate.yaml`, `DEC-12`) grounded in `B0`'s measured stable-area noise floor and fit uncertainty **before** running any optimisation sweep.
  3. Execute the `PH-06` Go/No-Go Decision Gate:
     - Path A (`D3`): Unwrapping / pixel-pair scaling dominates -> proceed to `PH-07` lever sweeps.
     - Path B (`D2` Switch-over): Covariance / phase-linking dominates -> integrate mini-stack compressed-SLC parameterisation into `MOD-05`/`MOD-07`.
     - Path C (`VM` / `D1` Fallback): `B0` infeasible on laptop -> evaluate single cloud VM (log cost) or pivot to `D1` audit framework.
- **Dependencies:** `PH-05` telemetry.
- **Expected Outputs:** Bottleneck diagnostic report, frozen `quality_gate.yaml`, updated `DECISION_LOG.md` confirming chosen path.
- **Deliverables:** Remainder of `DEL-04` (Bottleneck Diagnosis & Frozen Quality Gate).
- **Testing Requirements:** Unit tests verifying `MOD-08` loads the frozen `quality_gate.yaml` and rejects runs missing paired cost+quality fields.
- **Completion Criteria:** Bottleneck confirmed by numbers; numerical gate locked in git prior to optimisation.
- **Risks and Blockers:** Ambiguous multi-stage bottleneck requiring combined levers; temptation to set overly loose gates.
- **Exit Conditions:** Gate thresholds committed; `M6` signed off.

---

### `PH-07` — Optimisation Experiments
- **Objective:** Systematically test candidate cost levers on the pilot city via `MOD-07` and identify the least expensive configuration(s) satisfying the frozen quality gate.
- **Prerequisites:** `PH-06` gate locked (`quality_gate.yaml`).
- **Tasks (Owners: Yash Mishra [`WS-B`: sweeps] & Saksham [`WS-C`: `MOD-08` gate evaluation]; Integration: Shivani [`WS-D`]):**
  1. Implement parameter-sweep orchestration in `MOD-07` (`orchestrator/sweep.py`, delegating strictly through `runner.py`) and lever hooks in `MOD-04`/`MOD-05` (e.g., sparse long-baseline/redundant networks, multilooking/posting factors, pre-unwrap coherence masking, burst/AOI cropping, PS-only vs. PS+DS).
  2. Execute controlled single-lever sweeps first (varying one parameter while holding dates, tracks, reference area, and hardware constant), followed by targeted multi-lever combinations.
  3. Record cold vs. warm timing, peak RSS, and disk savings alongside paired quality metrics (`Delta_B0`, coverage loss, stable-area residual, hotspot precision/recall).
  4. Apply `MOD-08` gate verdicts (`PASS` / `FAIL`) honestly—documenting negative results whenever levers degrade quality beyond gate tolerances.
  5. Measure scaling curve (cost vs. number of dates / pairs) on the pilot city.
- **Dependencies:** `PH-06`, `MOD-05`, `MOD-07`, `MOD-08`.
- **Expected Outputs:** Completed pilot sweep table, cost-versus-quality Pareto curve, pilot scaling curve, selected candidate configuration(s).
- **Deliverables:** `DEL-05` (Pilot Optimisation Sweep Results & Pareto Curves).
- **Testing Requirements:** Regression tests ensuring `B0` outputs remain untouched and sweep orchestration isolates workdirs cleanly.
- **Completion Criteria:** All planned levers evaluated against `B0`; every reported cost metric paired directly with quality metrics.
- **Risks and Blockers:** Seasonal groundwater aliasing under temporal reduction; unwrapping collapse under aggressive coherence masking; no configuration passing gate (`RSK-03`).
- **Exit Conditions:** Best passing config (or documented negative result + fallback decision) logged in `DECISION_LOG.md`.

---

### `PH-08` — Multi-City Testing
- **Objective:** Test cross-city transferability across Delhi NCR, Kolkata, and Ahmedabad via configuration-only onboarding and evaluate leave-one-city-out generalisation.
- **Prerequisites:** `PH-07` complete.
- **Tasks (Owners: Yash Mishra [`WS-B`: city staging & execution per `DEC-20`] & Saksham [`WS-C`: evaluation]; prior proposal/metadata context: Sohan [`WS-A`]):**
  1. Stage datasets and create city YAML configs (`configs/cities/<city>.yaml`) for the remaining two target cities without modifying pipeline code.
  2. Run `B0` and the pilot-selected budgeted configuration(s) separately on each new city.
  3. Run independent checks per city (`B1` published maps, stable-area noise floor, asc/desc if available, CGWB correlation).
  4. Compile per-city results separately (never averaging across cities to mask failure in vegetated/deltaic vs. arid/dense settings).
- **Dependencies:** `PH-07`, staged data for remaining cities (`PH-02`).
- **Expected Outputs:** Cross-city transferability matrix, per-city cost-quality tables, per-city recommended configurations (or city-specific failure analysis).
- **Deliverables:** Part of `DEL-06` (Multi-City Benchmark & Transfer Report).
- **Testing Requirements:** Configuration-only onboarding test (verifying adding city #2 and #3 required zero edits under `src/`).
- **Completion Criteria:** At least 2 (target: all 3) initial cities evaluated cleanly with full paired cost and quality records.
- **Risks and Blockers:** C-band decorrelation in Kolkata's deltaic periphery invalidating PS-only or sparse settings; acquisition gaps breaking one city's stack (`RSK-02`, `RSK-04`).
- **Exit Conditions:** Separate per-city reports finalized; `M8` complete.

---

### `PH-09` — Final Map Generation (and Optional Differentiators)
- **Objective:** Generate final publication-quality, masked deformation-rate GeoTIFFs (`mm/yr`), uncertainty maps, comparative figures, and—strictly if core multi-city work succeeded—optional differentiators `X1` and `X2`.
- **Prerequisites:** `PH-08` complete.
- **Tasks (Owner: Shivani [`WS-D`: `MOD-09` mapping & cost accounting]):**
  1. Implement `MOD-09` (`mapping`: geocoded GeoTIFF export, `NoData`/quality masking, metadata embedding, side-by-side map + cost-bar + accuracy-delta figures).
  2. Generate standardized map bundles and visual comparisons for every evaluated city.
  3. *(Optional, capped at 2, strictly after core coverage succeeds)*:
     - `X1`: Compare spatial subsidence pattern on one city against validated post-21 Oct 2026 NISAR L-band `GUNW` (pattern comparison only, not multi-year velocity).
     - `X2`: Overlay CGWB groundwater station trends beside deformation maps for physical attribution context.
- **Dependencies:** `PH-08`, `MOD-09`.
- **Expected Outputs:** Geocoded GeoTIFF bundles, uncertainty rasters, final figures, optional `X1`/`X2` overlays.
- **Deliverables:** Remainder of `DEL-06` and optional `DEL-07`.
- **Testing Requirements:** `tests/test_mapping.py` passing (CRS verification, `NoData` masking verification, metadata completeness).
- **Completion Criteria:** Every mapped city has velocity, uncertainty, quality mask, and paired cost-accuracy figure exported cleanly.
- **Risks and Blockers:** CRS misalignment with CGWB/NISAR overlays; accidental misrepresentation of `LOS` as vertical or pattern check as trend.
- **Exit Conditions:** Map bundles verified visually and programmatically; `M9` complete.

---

### `PH-10` — Testing, Documentation, and Demonstration
- **Objective:** Verify end-to-end automated tests, audit documentation synchronization against actual code/results, and package reproducible artifacts for challenge demonstration.
- **Prerequisites:** `PH-09` complete.
- **Tasks (Owner: Shivani [`WS-D` integration], supported by all workstreams):**
  1. Run full unit and integration test suite cleanly on CPU-only hardware.
  2. Audit `README.md`, `DOC01`–`DOC04`, `DATA_AND_RESEARCH.md`, `EVALUATION_PROTOCOL.md`, `PROJECT_STATUS.md`, and `DECISION_LOG.md` so every status (`IMPLEMENTED`, `VERIFIED`, `FAILED`, etc.) and claim matches observed outputs verbatim.
  3. Assemble final challenge submission summary / 30-second demo visuals (city deformation map paired with baseline-vs-budgeted stage cost bar chart and accuracy delta line).
  4. Verify zero large raw binaries or credentials exist anywhere in git history/working tree.
- **Dependencies:** `PH-09`.
- **Expected Outputs:** Green test suite, synchronized documentation, reproducible config + metrics + demo bundle.
- **Deliverables:** `DEL-08` (Final Tested Release & Reproducibility Package).
- **Testing Requirements:** 100% pass rate on non-skipped CPU test suite; fresh-clone verification of setup instructions in `README.md`.
- **Completion Criteria:** Clean audit pass across code, benchmarks, and docs.
- **Risks and Blockers:** Undocumented manual steps breaking clean-clone reproducibility.
- **Exit Conditions:** All deliverables `DEL-01`–`DEL-08` reconciled; project ready for e-Yantra review.

---

## 5. Deliverable Matrix

| Deliverable ID | Deliverable Description | Produced In | Linked Modules | Verification Method | Current Status |
|---|---|---|---|---|---|
| `DEL-01` | Initial 12-file foundation documentation system | Documentation Foundation | Docs only | Documentation audit checklist | `VERIFIED` |
| `DEL-02` | Dataset audit, license/toolchain review, pilot city selection & manifest | `PH-02`–`PH-03` | `MOD-01`, `MOD-03` | Source citation verification + checksum manifest | `VERIFIED` (`PH02_ACCEPTANCE.md`, `PH03_ACCEPTANCE.md`) |
| `DEL-03` | Reproducible conventional baseline (`B0`) runner & pilot baseline map | `PH-04` | `MOD-03`–`MOD-07` | Single-command CPU run + unit tests | `VERIFIED` (`docs/evidence/ph04/`) |
| `DEL-04` | `B0` stage cost profile, `B1` sanity check, bottleneck diagnosis & frozen gate | `PH-05`–`PH-06` | `MOD-02`, `MOD-08` | Profiler logs + committed gate config | `VERIFIED` (`docs/evidence/ph05/`–`ph06/`, `DEC-12`) |
| `DEL-05` | Controlled pilot sweep dataset (`D3-001`–`009`), Pareto cost-quality curves & scaling curve | `PH-07` | `MOD-05`, `MOD-07`, `MOD-08` | Gate evaluator outputs + paired tables | `COMPLETED` (`docs/evidence/ph07/`) |
| `DEL-06` | `B0` GeoTIFFs, uncertainty masks, Ahmedabad 3-ep config screening & `B2` LiCSAR cross-checks | `PH-08`–`PH-09` | `MOD-07`–`MOD-09` | Config-only run test + GIS tag checks | `COMPLETED (Bounded: full 58/61-ep ASF deferred)` |
| `DEL-07` | Optional `X1` NISAR cross-check & `X2` CGWB/OSM/hydromet overlay + well-depth audit (post-core only) | `PH-09` | `MOD-03`, `MOD-09` | CRS alignment + caveat labeling | `COMPLETED` (`X1` + `X2` + depth audit done) |
| `DEL-08` | Final automated test suite, synced docs, frontend deliverables & `INT-4` package | `PH-10` | All modules | Clean CPU `pytest` + `INT-4` + doc audit | `COMPLETED` |
