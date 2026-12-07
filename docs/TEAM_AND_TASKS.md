# Team and Tasks

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.2 | **Status:** `CONFIRMED` (Roles and Assignments `TBD`) | **Last Updated:** 2026-12-07

---

## 1. Team Overview

Dhara-Drishti is executed by a four-member student team working on a single shared repository and unified evaluation protocol.

| Member | Primary Workstream | Secondary Support | Module Ownership | Status |
|---|---|---|---|---|
| **Yash Mishra** | `TBD` | `TBD` | `TBD` | Unassigned |
| **Sohan** | `TBD` | `TBD` | `TBD` | Unassigned |
| **Saksham** | `TBD` | `TBD` | `TBD` | Unassigned |
| **Shivani** | `TBD` | `TBD` | `TBD` | Unassigned |

**Important Policy (`DEC-08`):** No individual expertise, preferences, availability, roles, module ownership, or task assignments have been assigned or assumed. All assignments remain `TBD` until the team reviews module dependencies and `PH-02` technical findings together.

---

## 2. Proposed Workstreams (`PROPOSED` — Unassigned)

Rather than splitting the four-member team into four incompatible personal prototypes (`D1` vs. `D2` vs. `D3`), work is structured into four interconnected workstreams operating over **one configuration schema, one metrics schema, and one shared pipeline**:

- **`WS-A` — Data, Acquisition, Preprocessing & Baseline Runner (`MOD-01`, `MOD-02`, `MOD-03`, `MOD-04`, `MOD-07` core)**  
  Owns city configuration profiles, ASF/CDSE inventory checks, burst/AOI cropping, co-registration wrapper, stage telemetry timers/RSS profiler, and the reproducible `B0` baseline execution path.
- **`WS-B` — Interferometry, Time-Series Inversion & Budget Experiments (`MOD-05`, `MOD-06`, `MOD-07` sweeps)**  
  Owns pair-network design, coherence masking, unwrapping wrappers, phase-closure screening, time-series inversion, velocity/uncertainty estimation, and controlled parameter-lever sweeps (`D3`, plus `D2` mini-stack switch-over if triggered in `PH-06`).
- **`WS-C` — Evaluation Harness, Reference Data & Cross-City Validation (`MOD-08`)**  
  Owns quality-gate schemas, spatial block-sampling metrics, `B1`/`B2` sanity checks, stable-region noise floor analysis, ascending/descending checks, CGWB/GNSS reference data gathering, and leave-one-city-out transfer verification. *(Can start harness design & reference gathering immediately in parallel with `PH-02`–`PH-04`.)*
- **`WS-D` — Cartography, Cost Accounting, Integration & Optional Differentiators (`MOD-09`, integration)**  
  Owns masked GeoTIFF export, uncertainty overlays, paired cost-vs-quality figures, end-to-end integration testing, documentation sync, and optional bounded differentiators (`X1` NISAR spatial cross-check, `X2` CGWB groundwater overlay) strictly after core multi-city coverage passes.

---

## 3. Responsibility Matrix (All Owners `TBD`)

| Workstream | Phase Scope | Core Unassigned Tasks | Primary Owner | Peer Reviewer | Dependencies |
|---|---|---|---|---|---|
| `WS-A` | `PH-01`–`PH-04` | CPU `conda-forge` (`Linux`/`WSL2`) env setup, `MOD-01` config schemas, `MOD-02` stage RSS/time profiler | `TBD` | `TBD` | Documentation Foundation (`DEL-01`) |
| `WS-A` | `PH-02`–`PH-04` | `asf_search` gap audit, `MOD-03` (`burst2safe`) acquisition, `MOD-04` (`ISCE2` / `GMTSAR` fallback) co-registration, `B0` single-run runner | `TBD` | `TBD` | `PH-02` stack smoke test (`DEC-09`) |
| `WS-B` | `PH-04`–`PH-07` | `MOD-05` network/IFG/`SNAPHU` (or `tophu`) unwrapping wrappers, `MOD-06` (`MintPy`) inversion/LOS velocity & std error | `TBD` | `TBD` | `MOD-04` `CoregStackManifest` |
| `WS-B` | `PH-06`–`PH-07` | Bottleneck analysis, lever implementations & controlled `MOD-07` sweeps on pilot city | `TBD` | `TBD` | `PH-05` profile & locked `quality_gate.yaml` |
| `WS-C` | `PH-02`–`PH-06` | `B1` published hotspot zones, `DELH` GNSS / `CGWB` survey, `MOD-08` `UTM` alignment, block-averaging & spatial-thinning metrics harness | `TBD` | `TBD` | `MOD-01`/`MOD-02` schemas (no SAR wait needed for harness!) |
| `WS-C` | `PH-05`, `PH-07`–`PH-08` | `B0` sanity checks, `Grade A/B/C` stamps, gate `PASS`/`FAIL` audits, leave-one-city-out transfer across Delhi NCR, Ahmedabad & Kolkata | `TBD` | `TBD` | `B0` & sweep outputs |
| `WS-D` | `PH-08`–`PH-10` | `MOD-09` `UTM` GeoTIFF & cost-quality plots, multi-city bundle assembly, optional `X1`/`X2` overlays, final doc audit & demo | `TBD` | `TBD` | `MOD-06` & `MOD-08` outputs |

---

## 4. Module Ownership Matrix

| Module ID | Module Name | Architecture Component(s) | Primary Owner | Secondary Reviewer | Current Status |
|---|---|---|---|---|---|
| `MOD-01` | `config` | `ARC-01` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-02` | `telemetry` | `ARC-10` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-03` | `acquisition` | `ARC-02` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-04` | `preprocessing` | `ARC-03` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-05` | `interferometry` | `ARC-04`, `ARC-05` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-06` | `deformation` | `ARC-06` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-07` | `orchestrator` | `ARC-07` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-08` | `evaluation` | `ARC-09` | `TBD` | `TBD` | `PROPOSED` |
| `MOD-09` | `mapping` | `ARC-08` | `TBD` | `TBD` | `PROPOSED` |

---

## 5. Collaboration Expectations

1. **Shared Single Codebase:** All four members build inside one shared `dhara_drishti` package and adhere strictly to the interfaces in [DOC03_MODULE_BREAKDOWN.md](DOC03_MODULE_BREAKDOWN.md).
2. **Schema-First Handoffs:** Upstream modules (`MOD-03` -> `MOD-04` -> `MOD-05` -> `MOD-06`) exchange typed manifests (`JSON` + explicit CRS/units) agreed before implementation so parallel workstreams (`WS-A`, `WS-B`, `WS-C`) never stall waiting on ad-hoc scripts.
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

Integration occurs explicitly at four dependency checkpoints (all Integration Leads `TBD`):

| Checkpoint | Phase | What Integrates | Integration Lead | Verification Check |
|---|---|---|---|---|
| `INT-1` | `PH-01`–`PH-03` | `MOD-01` + `MOD-02` + `MOD-03` staged pilot manifest | `TBD` | Config validation + gap audit + hardware snapshot pass |
| `INT-2` | `PH-04` | `MOD-04` -> `MOD-05` -> `MOD-06` inside `MOD-07` (`B0` baseline) | `TBD` | Reproducible end-to-end pilot `B0` run completes on CPU |
| `INT-3` | `PH-06`–`PH-07` | `MOD-07` sweeps + `MOD-08` gate evaluator | `TBD` | Paired cost-quality comparison table & gate verdicts verified |
| `INT-4` | `PH-08`–`PH-10` | Multi-city configs + `MOD-09` maps + optional `X1`/`X2` + final docs | `TBD` | Config-only city runs + clean-clone full `pytest` pass |

---

## 8. Progress Tracking Method

- **Phase & Blocker Ledger:** [PROJECT_STATUS.md](PROJECT_STATUS.md) serves as the authoritative summary of completed tasks, active work, blockers, and next immediate actions.
- **Work-Item Mapping:** Track issues/PRs tagged by Phase (`PH-01`–`PH-10`), Module (`MOD-01`–`MOD-09`), and Workstream (`WS-A`–`WS-D`).
- **Decision Tracking:** Any resolved open decision (`DEC-09`–`DEC-14` or new choices) is logged immediately in [DECISION_LOG.md](DECISION_LOG.md).

---

## 9. Process for Assigning Responsibilities Later

Role allocation will be finalized through a structured team alignment step after initial setup and data discovery:

1. **Trigger Timing:** After `PH-01` environment verification and during/immediately after `PH-02` dataset/toolchain investigation—once the actual complexity of co-registration, unwrapping, validation data access, and laptop runtimes is observed firsthand.
2. **Joint Review:** All four team members (`Yash Mishra`, `Sohan`, `Saksham`, `Shivani`) review `WS-A`–`WS-D` workload balance, cross-module dependencies (`MOD-01`–`MOD-09`), and each other's bandwidth.
3. **Formal Recording:** Update the `TBD` tables in this document (`TEAM_AND_TASKS.md`), update `DEC-08` status in [DECISION_LOG.md](DECISION_LOG.md), and commit the approved ownership matrix via a peer-reviewed PR.
