# Project Status

**Project:** Dhara-Drishti (`EYICPS#50` — Land Subsidence Mapping)  
**Document Version:** 0.1 | **Current Phase:** `PH-00` Complete -> Ready for `PH-01` (Repository & Environment Setup) | **Last Updated:** 2026-12-06

---

## 1. Project Overview

| Field | Current State |
|---|---|
| **Challenge ID** | `EYICPS#50` (Sustainability / Urban — Environment) |
| **Primary Direction** | `D3` — Budgeted Land Subsidence Mapping Pipeline (`CONFIRMED`) |
| **Initial Target Cities** | Delhi NCR, Kolkata, Ahmedabad (`CONFIRMED`; pilot city `TBD`) |
| **Team Members** | Yash Mishra, Sohan, Saksham, Shivani (all roles `TBD`) |
| **Code Implementation** | **Not Started** (`0` code modules implemented) |
| **Experimental Results** | **None** (no baseline runs or benchmarks exist yet) |

---

## 2. Current Development Phase

- **Active Milestone Transition:** Foundation documentation (`DEL-01`) has been established from scratch. The project is now ready to enter **`PH-01` (Repository and Environment Setup)** and **`PH-02` (Dataset Research and Selection)**.
- **Implementation Status:** No source directories (`src/`, `configs/`, `tests/`), processing scripts, or InSAR workflows exist yet.

---

## 3. Confirmed Decisions (`CONFIRMED`)

The following foundational decisions are locked in [DECISION_LOG.md](DECISION_LOG.md):
- `DEC-01`: `D3` Budgeted Pipeline selected as primary engineering direction.
- `DEC-02`: Delhi NCR, Kolkata, and Ahmedabad selected as initial target cities (extensible via config).
- `DEC-03` & `DEC-04`: Laptop-first, CPU-only primary compute target; dedicated GPU not required.
- `DEC-05`: NISAR is optional (not mandatory).
- `DEC-06`: Sentinel-1/InSAR is a candidate direction, not an official challenge mandate.
- `DEC-07`: A reproducible conventional baseline (`B0`) must precede any optimisation experiment.
- `DEC-08`: Team role and module assignments remain `TBD` until module/dependency planning.

---

## 4. Completed Work (`VERIFIED`)

- [x] Established root project governance & guidance files (`README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `.gitignore`).
- [x] Established core architectural, module, and roadmap documents (`DOC01`–`DOC04`).
- [x] Established evidence-tagged initial data registry (`DATA_AND_RESEARCH.md`) with primary-source verification checks for Sentinel-1 India cadence, NISAR availability, OPERA DISP-S1 bounds, ASF HyP3/CDSE openEO quotas, COMET LiCSAR, Dolphin/ISCE2/MintPy/SNAPHU licenses, CGWB/India-WRIS, and published city papers.
- [x] Established quantitative cost-vs-quality evaluation protocol and pre-optimisation gate framework (`EVALUATION_PROTOCOL.md`).
- [x] Established unassigned team collaboration framework (`TEAM_AND_TASKS.md`) and decision ledger (`DECISION_LOG.md`).

---

## 5. Work in Progress

- **None currently active.** Foundation documentation is ready for team review prior to kicking off `PH-01` and `PH-02`.

---

## 6. Pending Tasks (Roadmap Summary)

| Phase | Key Pending Work | Status |
|---|---|---|
| `PH-01` | Initialize Python CPU package skeleton, `MOD-01` config loader, and `MOD-02` telemetry profiler | `PROPOSED` (Next) |
| `PH-02` | Verify Sentinel-1 track/gap inventories for all 3 cities, benchmark/license-audit candidate InSAR tools (`ISCE2`/`Dolphin`/`MintPy`/`SNAPHU`/`tophu`), audit GNSS/CGWB/LiCSAR availability | `PROPOSED` |
| `PH-03` | Select first pilot city (`DEC-10`) using evidence, lock AOI/track/dates (`DEC-11`), stage raw inputs (`MOD-03`), draft gate schema | `PROPOSED` |
| **`PH-04`** | **First Major Coding Milestone (`M4`):** Build and run reproducible conventional baseline (`B0`) on pilot city | `PROPOSED` |
| `PH-05`–`PH-06` | Profile `B0` stage runtime/RAM/disk, run `B1` sanity check, diagnose actual bottlenecks, freeze numerical quality gates (`DEC-12`), confirm D3 vs D2/D1 path | `PROPOSED` |
| `PH-07`–`PH-08` | Execute controlled pilot sweeps (`MOD-07`), evaluate cross-city transfer across Delhi NCR, Kolkata, and Ahmedabad | `PROPOSED` |
| `PH-09`–`PH-10` | Generate final masked `mm/yr` maps (`MOD-09`), optional `X1`/`X2` overlays, complete automated CPU test suite & final submission artifacts | `PROPOSED` |

---

## 7. Current Blockers and Open Gates

| Blocker / Open Item | Affected Phases | Resolution Path |
|---|---|---|
| Processing toolchain not yet selected (`DEC-09`) | `PH-01`, `PH-04` | Installability, CPU benchmark, & SNAPHU license audit in `PH-02` |
| Sentinel-1 12-day gap profile & LiCSAR frame coverage unverified per city | `PH-03`, `PH-04` | `asf_search` and LiCSAR catalog audit in `PH-02` |
| First pilot city not selected (`DEC-10`) | `PH-04` | Evidence-based city feasibility matrix in `PH-03` |
| Independent GNSS/levelling availability over target cities unverified | `PH-05`, `PH-08` | Survey geodetic archives & CGWB station density in `PH-02` |
| Team member role assignments unfinalized (`DEC-08`) | `PH-01`+ | Team review of module dependencies & `PH-02` results |
| Quality-gate numerical thresholds `TBD` | `PH-07` | Locked strictly after `B0` baseline profiling in `PH-06` |

---

## 8. Next Immediate Actions

1. **Team Foundation Review:** All four members review `DOC01`–`DOC04`, `DATA_AND_RESEARCH.md`, `EVALUATION_PROTOCOL.md`, and `TEAM_AND_TASKS.md`.
2. **Environment & Hardware Inventory (`PH-01`):** Document each teammate's laptop CPU, RAM, disk capacity, and OS/WSL2 setup; initialize the Python CPU package skeleton (`MOD-01`, `MOD-02`).
3. **Catalog & Toolchain Verification (`PH-02`):** Execute the structured research checklist in [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md) (`asf_search` gap audits for Delhi NCR, Kolkata, Ahmedabad; Earthdata/CDSE/Bhoonidhi checks; ISCE2/Dolphin/MintPy/SNAPHU/tophu installation & license audit).
4. **Role Alignment (`TEAM_AND_TASKS.md`):** Assign `WS-A`–`WS-D` and `MOD-01`–`MOD-09` owners once `PH-02` tool/data scope is concrete.

---

## 9. Links to All Project Documents

- [Root README](../README.md)
- [Agent Instructions (AGENTS.md)](../AGENTS.md)
- [Contributing Guide](../CONTRIBUTING.md)
- [DOC01 — Project Definition](DOC01_PROJECT_DEFINITION.md)
- [DOC02 — System Architecture](DOC02_SYSTEM_ARCHITECTURE.md)
- [DOC03 — Module Breakdown](DOC03_MODULE_BREAKDOWN.md)
- [DOC04 — Implementation Plan](DOC04_IMPLEMENTATION_PLAN.md)
- [Data and Research Registry](DATA_AND_RESEARCH.md)
- [Evaluation Protocol](EVALUATION_PROTOCOL.md)
- [Team and Tasks](TEAM_AND_TASKS.md)
- [Decision Log](DECISION_LOG.md)
