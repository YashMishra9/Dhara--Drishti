# Team and Tasks

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.5 | **Status:** `CONFIRMED` (Primary Workstreams, Modules & Peer-Reviewer Pairings Confirmed; Secondary Support `TBD`) | **Last Updated:** 2026-12-12

---

## 1. Team Overview

Dhara-Drishti is executed by a four-member student team working on a single shared repository and unified evaluation protocol.

| Member | Primary Workstream | Responsibility | Secondary Support | Module Ownership | Status |
|---|---|---|---|---|---|
| **Yash Mishra** | `WS-B` | Interferometry, deformation estimation, optimisation experiments | `TBD` | `MOD-05`, `MOD-06`, `MOD-07` (`sweeps`) | Assigned (`DEC-17`) |
| **Sohan** | `WS-A` | Data acquisition, preprocessing, baseline pipeline | `TBD` | `MOD-01`, `MOD-02`, `MOD-03`, `MOD-04`, `MOD-07` (`B0` core) | Assigned (`DEC-17`) |
| **Saksham** | `WS-C` | Evaluation, reference data, GNSS validation, cross-city analysis | `TBD` | `MOD-08` | Assigned (`DEC-17`) |
| **Shivani** | `WS-D` | Mapping, visualisation, cost accounting, integration | `TBD` | `MOD-09`, Integration (`INT-1`–`INT-4`) | Assigned (`DEC-17`) |

**Governance Note (`DEC-17` / `UNR-06`):** Primary workstreams, module ownership, and cross-workstream peer-reviewer pairings (`WS-A ↔ WS-B`, `WS-C ↔ WS-D`) are confirmed (`Issue #1` comments `#7513281020`, `#7513595685`). DEC-18 authorizes temporary backup coverage as described in Section 9. Other secondary support remains **`TBD`**.

---

## 2. Workstreams (`CONFIRMED` Allocation)

Rather than splitting the four-member team into four incompatible personal prototypes (`D1` vs. `D2` vs. `D3`), work is structured into four interconnected workstreams operating over **one configuration schema, one metrics schema, and one shared pipeline**:

- **`WS-A` — Data, Acquisition, Preprocessing & Baseline Runner (`MOD-01`, `MOD-02`, `MOD-03`, `MOD-04`, `MOD-07` core) — Owner: Sohan**  
  Owns city configuration profiles, ASF/CDSE inventory checks, burst/AOI cropping, co-registration wrapper, stage telemetry timers/RSS profiler, and the reproducible `B0` baseline execution path.
- **`WS-B` — Interferometry, Time-Series Inversion & Budget Experiments (`MOD-05`, `MOD-06`, `MOD-07` sweeps) — Owner: Yash Mishra**  
  Owns pair-network design, coherence masking, unwrapping wrappers, phase-closure screening, time-series inversion, velocity/uncertainty estimation, and controlled parameter-lever sweeps (`D3`, plus `D2` mini-stack switch-over if triggered in `PH-06`).
- **`WS-C` — Evaluation Harness, Reference Data & Cross-City Validation (`MOD-08`) — Owner: Saksham**  
  Owns quality-gate schemas, spatial block-sampling metrics, `B1`/`B2` sanity checks, stable-region noise floor analysis, ascending/descending checks, CGWB/GNSS reference data gathering, and leave-one-city-out transfer verification. *(Can start harness design & reference gathering immediately in parallel with `PH-02`–`PH-04`.)*
- **`WS-D` — Cartography, Cost Accounting, Integration & Optional Differentiators (`MOD-09`, integration) — Owner: Shivani**  
  Owns masked GeoTIFF export, uncertainty overlays, paired cost-vs-quality figures, end-to-end integration testing, documentation sync, and optional bounded differentiators (`X1` NISAR spatial cross-check, `X2` CGWB groundwater overlay) strictly after core multi-city coverage passes.

---

## 3. Responsibility Matrix (Primary Owners Confirmed; Reviewers `TBD`)

| Workstream | Phase Scope | Core Tasks | Primary Owner | Peer Reviewer | Dependencies |
|---|---|---|---|---|---|
| `WS-A` | `PH-01`–`PH-04` | CPU `conda-forge` (`Linux`/`WSL2`) env setup, `MOD-01` config schemas, `MOD-02` stage RSS/time profiler | **Sohan** | **Yash Mishra** (`WS-B`) | Documentation Foundation (`DEL-01`) |
| `WS-A` | `PH-02`–`PH-04` | `asf_search` gap audit, `MOD-03` (`burst2safe`) acquisition, `MOD-04` (`ISCE2` / `GMTSAR` fallback) co-registration, `B0` single-run runner | **Sohan** | **Yash Mishra** (`WS-B`) | `PH-02` stack smoke test (`DEC-09`) |
| `WS-B` | `PH-04`–`PH-07` | `MOD-05` network/IFG/`SNAPHU` (or `tophu`) unwrapping wrappers, `MOD-06` (`MintPy`) inversion/LOS velocity & std error | **Yash Mishra** | **Sohan** (`WS-A`) | `MOD-04` `CoregStackManifest` |
| `WS-B` | `PH-06`–`PH-07` | Bottleneck analysis, lever implementations & controlled `MOD-07` sweeps on pilot city | **Yash Mishra** | **Sohan** (`WS-A`) | `PH-05` profile & locked `quality_gate.yaml` |
| `WS-C` | `PH-02`–`PH-06` | `B1` published hotspot zones, `DELH` GNSS / `CGWB` survey, `MOD-08` `UTM` alignment, block-averaging & spatial-thinning metrics harness | **Saksham** | **Shivani** (`WS-D`) | `MOD-01`/`MOD-02` schemas (no SAR wait needed for harness!) |
| `WS-C` | `PH-05`, `PH-07`–`PH-08` | `B0` sanity checks, `Grade A/B/C` stamps, gate `PASS`/`FAIL` audits, leave-one-city-out transfer across Delhi NCR, Ahmedabad & Kolkata | **Saksham** | **Shivani** (`WS-D`) | `B0` & sweep outputs |
| `WS-D` | `PH-08`–`PH-10` | `MOD-09` `UTM` GeoTIFF & cost-quality plots, multi-city bundle assembly, optional `X1`/`X2` overlays, final doc audit & demo | **Shivani** | **Saksham** (`WS-C`) | `MOD-06` & `MOD-08` outputs |

---

## 4. Module Ownership Matrix

| Module ID | Module Name | Architecture Component(s) | Workstream | Primary Owner | Secondary Reviewer | Current Status |
|---|---|---|---|---|---|---|
| `MOD-01` | `config` | `ARC-01` | `WS-A` | **Sohan** | **Yash Mishra** (`WS-B`) | `IMPLEMENTED` / `VERIFIED` (`DEC-12` gate + `M1`) |
| `MOD-02` | `telemetry` | `ARC-10` | `WS-A` | **Sohan** | **Yash Mishra** (`WS-B`) | `IMPLEMENTED` / `VERIFIED` (`B0` + live ASF trace) |
| `MOD-03` | `acquisition` | `ARC-02` | `WS-A` | **Sohan** | **Yash Mishra** (`WS-B`) | `COMPLETE` (minimum viable; `DEC-20` `PH-08` execution -> `WS-B`) |
| `MOD-04` | `preprocessing` | `ARC-03` | `WS-A` | **Sohan** | **Yash Mishra** (`WS-B`) | `IMPLEMENTED` / `VERIFIED` (`61`-ep Delhi `topsStack` + GLO-30 DEM) |
| `MOD-05` | `interferometry` | `ARC-04`, `ARC-05` | `WS-B` | **Yash Mishra** | **Sohan** (`WS-A`) | `IMPLEMENTED` / `VERIFIED` (`230`-pair `B0`, `SNAPHU` / `tophu`) |
| `MOD-06` | `deformation` | `ARC-06` | `WS-B` | **Yash Mishra** | **Sohan** (`WS-A`) | `IMPLEMENTED` / `VERIFIED` (`MintPy` SBAS `LOS mm/yr` + closure) |
| `MOD-07` | `orchestrator` | `ARC-07` | `WS-A` (`B0` core) / `WS-B` (`sweeps`) | **Sohan** (`runner.py` `B0` core) & **Yash Mishra** (`sweep.py` sweeps) | **Sohan** ↔ **Yash Mishra** | `IMPLEMENTED` / `ACTIVE` (`runner.py` & `sweep.py` active in `PH-07`) |
| `MOD-08` | `evaluation` | `ARC-09` | `WS-C` | **Saksham** | **Shivani** (`WS-D`) | `IMPLEMENTED` / `VERIFIED` (`PH-05`–`PH-07` gate + CGWB/B1 checks) |
| `MOD-09` | `mapping` | `ARC-08` | `WS-D` | **Shivani** | **Saksham** (`WS-C`) | `IMPLEMENTED` / `VERIFIED` (`Delhi B0` GeoTIFFs, Pareto, `X2`, `INT-1`–`INT-4`) |

---

## 5. Collaboration Expectations

1. **Shared Single Codebase:** All four members build inside one shared `dhara_drishti` package and adhere strictly to the interfaces in [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md).
2. **Schema-First Handoffs & Explicit `MOD-07` Boundary:** Upstream modules (`MOD-03` -> `MOD-04` -> `MOD-05` -> `MOD-06`) exchange typed manifests (`JSON` + explicit CRS/units) agreed before implementation so parallel workstreams (`WS-A`, `WS-B`, `WS-C`, `WS-D`) never stall waiting on ad-hoc scripts. Within `MOD-07`, Sohan (`WS-A`, `orchestrator/runner.py`) owns `run_single_experiment(config, force_cold_cache)` and Yash Mishra (`WS-B`, `orchestrator/sweep.py`) owns `build_sweep_configs(base_config, sweep_spec)` and `run_budget_sweep(base_config, sweep_spec, force_cold_cache)` calling exclusively through Sohan's `runner.py` contract (see [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md#mod-07--pipeline-runner-and-budget-experiment-orchestrator-dhara_drishtiorchestrator)).
3. **No Silent Scope Drift:** New ideas, lever changes, or fallback switches require an entry in [DECISION_LOG.md](DECISION_LOG.md) before modifying main pipeline behavior.
4. **Honest Benchmark Hygiene:** Every teammate reports cold vs. warm run conditions, exact hardware specs, and negative findings accurately.

---

## 6. Code Review Expectations

- Every change to `src/`, `configs/`, `tests/`, or `docs/` goes through a Pull Request following [CONTRIBUTING.md](../CONTRIBUTING.md).
- At least one teammate (`Reviewer: TBD`) reviews each PR for:
  - Adherence to module boundaries (`DOC03`) and CPU-only laptop compatibility (`AGENTS.md`).
  - Unit tests passing cleanly on synthetic fixtures.
  - Absence of committed raw SAR data, large GeoTIFFs, or credentials.
  - Proper technical labeling (`LOS` vs. vertical, `Delta_B0` vs. ground truth) and paired cost-quality metrics where applicable.

---

## 7. Integration Responsibilities

Integration occurs explicitly at four dependency checkpoints coordinated under **`WS-D` (`Integration Lead: Shivani`)**:

| Checkpoint | Phase | What Integrates | Integration Lead | Verification Check |
|---|---|---|---|---|
| `INT-1` | `PH-01`–`PH-03` | `MOD-01` + `MOD-02` + `MOD-03` staged pilot manifest | **Shivani** (`WS-D`) | Config validation + gap audit + hardware snapshot pass |
| `INT-2` | `PH-04` | `MOD-04` -> `MOD-05` -> `MOD-06` inside `MOD-07` (`B0` baseline) | **Shivani** (`WS-D`) | Reproducible end-to-end pilot `B0` run completes on CPU |
| `INT-3` | `PH-06`–`PH-07` | `MOD-07` sweeps + `MOD-08` gate evaluator | **Shivani** (`WS-D`) | Paired cost-quality comparison table & gate verdicts verified |
| `INT-4` | `PH-08`–`PH-10` | Multi-city configs + `MOD-09` maps + optional `X1`/`X2` + final docs | **Shivani** (`WS-D`) | Config-only city runs + clean-clone full `pytest` pass |

---

## 8. Progress Tracking Method

- **Phase & Blocker Ledger:** [PROJECT_STATUS.md](PROJECT_STATUS.md) serves as the authoritative summary of completed tasks, active work, blockers, and next immediate actions.
- **Work-Item Mapping:** Track issues/PRs tagged by Phase (`PH-01`–`PH-10`), Module (`MOD-01`–`MOD-09`), and Workstream (`WS-A`–`WS-D`).
- **Decision Tracking:** Any resolved open decision (`DEC-09`–`DEC-16` or new choices) is logged immediately in [DECISION_LOG.md](DECISION_LOG.md).

---

## 9. Remaining Role Governance (`TBD`)

While primary workstream ownership (`WS-A`–`WS-D`), module ownership (`MOD-01`–`MOD-09`), integration coordination (`INT-1`–`INT-4`), and cross-workstream peer-reviewer pairings (`UNR-06`) are confirmed:
1. **Peer Reviewer Pairings (`UNR-06`):** `WS-A ↔ WS-B` and `WS-C ↔ WS-D` confirmed in `Issue #1`. While `WS-D` (Shivani) is inactive, `DEC-18` authorizes temporary backup peer review by `WS-A` (`Sohan`) or `WS-B` (`Yash Mishra`) on `WS-C` PRs and narrow `PH-01`/`M1` loopback verification reassignment to `WS-C` (`Saksham`), leaving `DEC-17` `MOD-09`/`INT-1..4` module ownership unchanged.
2. **Secondary Support:** Backup/cross-training pairings in Section 1 remain `TBD` (apart from the narrow `DEC-18` `PH-01`/`M1` & `UNR-06` delegation).
3. **Modification Rule:** Any future transfer of workstream or module ownership requires updating this file and appending a superseding entry in [DECISION_LOG.md](DECISION_LOG.md).
4. **Confirmed PH-08 execution transfer (`DEC-20`, 2026-12-11):** [PH-08 execution handover](PH08_HANDOVER.md) explicitly accepted by Yash (`WS-B`); Saksham (`WS-C`) retains scientific evaluation.
