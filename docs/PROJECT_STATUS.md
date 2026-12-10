# Project Status

**Project:** Dhara-Drishti (`EYICPS#50` — Land Subsidence Mapping)  
**Document Version:** 0.3 | **Current Phase:** Documentation Foundation Complete -> Ready for `PH-01` (Repository & Environment Setup — Not Started) | **Last Updated:** 2026-12-07

---

## 1. Project Overview

| Field | Current State |
|---|---|
| **Challenge ID** | `EYICPS#50` (Sustainability / Urban — Environment) |
| **Primary Direction** | `D3` — Budgeted Land Subsidence Mapping Pipeline (`CONFIRMED`) |
| **Initial Target Cities** | Delhi NCR (`PROPOSED` Pilot), Kolkata, Ahmedabad (`CONFIRMED` target list) |
| **Provisional Stack** | `asf_search` + `burst2safe` -> `ISCE2 topsStack` + `SNAPHU`/`tophu` -> `MintPy` (`PROPOSED`; `GMTSAR` fallback) |
| **Team Members** | Yash Mishra (`WS-B`), Sohan (`WS-A`), Saksham (`WS-C`), Shivani (`WS-D`); PR reviewers & secondary support `TBD` |
| **Repo & Env Setup (`PH-01`)** | **In Progress** (CPU setup verified on native Windows, local Ubuntu WSL2, and Ubuntu CI; remaining team laptop checks pending) |
| **Experimental Results** | **None** (zero baseline runs or benchmarks exist) |

---

## 2. Current Development Phase

- **Phase Convention (`DOC04` aligned):**
  - **Documentation Foundation (`Complete`):** Core architecture, module contracts, evaluation protocol, research comparison, and unresolved-items audit completed.
  - **`PH-01` ? Repository & Environment Setup (In Progress)** ? CPU Python package, config loader, profiler and hardware snapshot are available.
- **Implementation Status:** WS-A added catalog audit, staged-input validation and a single-run orchestration contract. Candidate authenticated burst2safe staging and ISCE2 topsStack co-registration run through the WS-A entry point in mocked integration tests. The real-input preflight probe exited before acquisition because Earthdata credentials and Linux/WSL2 SAR binaries are unavailable. The approved pilot dataset and WS-B disk-reader/MintPy handoff remain open.

---

## 3. Confirmed Decisions (`CONFIRMED`)

Locked in [DECISION_LOG.md](DECISION_LOG.md):
- `DEC-01`: `D3` Budgeted Pipeline is the primary engineering direction.
- `DEC-02`: Delhi NCR, Kolkata, and Ahmedabad are the initial target cities (extensible via config).
- `DEC-03` & `DEC-04`: Laptop-first, CPU-only primary execution; dedicated GPU not required.
- `DEC-05`: NISAR is optional (not mandatory).
- `DEC-06`: Sentinel-1/InSAR is a candidate direction, not an official challenge mandate.
- `DEC-07`: A reproducible conventional baseline (`B0`) must precede any optimisation experiment.
- `DEC-08` *(Superseded by `DEC-17`)*: Primary workstreams & modules are now allocated across the four-member team (`WS-A`: Sohan, `WS-B`: Yash Mishra, `WS-C`: Saksham, `WS-D`: Shivani); PR reviewers and secondary support remain `TBD`.

---

## 4. Completed Work (`VERIFIED`)

- [x] Established root governance & contributor files (`README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `.gitignore`).
- [x] Established architectural, module, and phase documents (`DOC01`–`DOC04`) separating Minimum Viable Baseline (`MVB`) from deferred corrections/levers.
- [x] Conducted focused primary-source research (`DATA_AND_RESEARCH.md`): 9-criterion stack comparison (`ESA SNAP`, `ISCE2`, `ISCE3/COMPASS`, `Dolphin`, `MintPy`, `SNAPHU`, `tophu`/`spurt`, `GMTSAR`, `HyP3`, `LiCSAR/LiCSBAS`, `PyRate`, `burst2safe`), provisional stack & fallback recommendations (`DEC-09`), and comparative city feasibility matrix (`DEC-10`).
- [x] Revised baseline definition (`B0`) to be method-agnostic with provisional `SBAS` choice and refined `EVALUATION_PROTOCOL.md` (grid alignment, masking, resampling, spatial dependence, missing-truth grading, threshold procedure).
- [x] Established team collaboration framework (`TEAM_AND_TASKS.md`), decision ledger (`DECISION_LOG.md`), and confirmed primary workstream allocation `WS-A`–`WS-D` across Yash Mishra, Sohan, Saksham, and Shivani (`DEC-17`), keeping PR reviewers and secondary support `TBD`.

---

## 5. Work in Progress

- **WS-A:** Verify the real SAR toolchain on Linux/WSL2 and complete the catalog and pilot checks for `PH-02`?`PH-03`. Native Windows on the current host supports the Python test suite.

---

## 6. Pending Tasks (Roadmap Summary)

| Phase | Key Pending Work | Status |
|---|---|---|
| `PH-01` | CPU environment, package layout, configuration, and `PR #23` transport/telemetry profiler are integrated. Sohan (`WS-A`, Windows + WSL2), Yash (`WS-B`, Windows + WSL2), and Saksham (`WS-C`, `89fa479` `30/30` config/telemetry incl. loopback, `pip check`, `hardware_snapshot.py`) passed all `PH-01` checks. Shivani (`WS-D`) passed `DEL-01`, `pip check`, `hardware_snapshot.py`, and 28 CPU checks (`test_loopback_transfer_repackaging_trace` hit sandbox `[WinError 10013]`). Pending active-team approval of `DEC-18 [PROPOSED]` (`M1` loopback verification reassignment to `WS-C` & acceptance exception). [Saksham](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7510024904) · [Shivani](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7490107367) | `PARTIAL` (`M1` ready for `DEC-18` sign-off) |
| `PH-02` | [Evidence](PH02_ACCEPTANCE.md): `WS-A` catalog, real CPU co-registration, `MOD-04` QC (`PR #22`), & `MOD-02` loopback transport split (`PR #23`); `WS-B` real-pair `SNAPHU` vs. `tophu` + `MintPy` `EPSG:32643` handoff (`PR #19`, `PR #20`); `WS-C` `UNR-09`/`UNR-10` (CGWB/NWDP `PR #24`)/`UNR-13` audits are all verified. WS-A and WS-C approved closure. WS-B formal DEC-18, DEC-09 and M1/M2 approval remains pending. [WS-C receipt and approval](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590565941) ? [WS-A approval](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590776731) | `PARTIAL` |
| `PH-03` | Team approval of `PROPOSED` pilot (`Delhi NCR`, `Ahmedabad` backup), baseline method (`SBAS`), geometry scope (`DEC-11`), and stage pilot `InputManifest` | `PROPOSED` |
| **`PH-04`** | **First Major Coding Milestone (`M4`):** Implement `MOD-04`–`MOD-07` minimum viable baseline and run `B0` reproducibly on pilot city | `PROPOSED` |
| `PH-05`–`PH-06` | Profile `B0` stage runtime/RAM/disk, run `B1`/`B2` sanity checks, diagnose actual bottlenecks, freeze numerical quality gates (`DEC-12`), confirm D3 vs D2/D1 path | `PROPOSED` |
| `PH-07`–`PH-08` | Execute controlled pilot sweeps (`MOD-07`), evaluate leave-one-city-out transfer across Delhi NCR, Ahmedabad, and Kolkata | `PROPOSED` |
| `PH-09`–`PH-10` | Export masked `mm/yr` maps (`MOD-09`), optional `X1`/`X2` overlays, full CPU `pytest` pass, doc audit & demonstration artifacts | `PROPOSED` |

---

## 7. Next Immediate Actions

1. **Team Review & Approvals:** All four team members review the `PROPOSED` technology stack (`DEC-09`), provisional pilot city recommendation (`DEC-10`), baseline framing (`DEC-15`), and unified phase convention (`DEC-16`).
2. **Start `PH-01`:** Inventory each teammate's laptop CPU, RAM, NVMe free space, and OS/WSL2 availability; initialize `pyproject.toml`, `MOD-01`, and `MOD-02`.
3. **Execute `PH-02` Live Verification:** Run lightweight metadata scripts (`asf_search`, `DELH.sta`, `indiawris.gov.in`, `COMET-LiCS-portal`) and a 2-burst CPU install/smoke test of `burst2safe + ISCE2 + MintPy`.
4. **Confirm Reviewer Pairings (`UNR-06`):** Agree on cross-workstream PR reviewer pairings in `TEAM_AND_TASKS.md` (primary workstream/module owners are already assigned via `DEC-17`).

---

## 8. Central Unresolved-Items Register (`PART 8`)

Every remaining open item across all 12 repository documents is consolidated below and classified strictly by how it can be resolved:

- **Category A (`Research` — Resolved Now):** Candidate software capabilities/licensing, official ASF/CDSE/Bhoonidhi/India-WRIS access routes, `burst2safe` compatibility, `HyP3` burst pricing, `LiCSAR` default resolution/`LiCSBAS` license, `PyRate` archived status, UNR `DELH` existence, and published city papers (`Garg et al. 2022`, `Pandit et al. 2025`, `Thakur et al. 2026`) have been resolved in [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md).
- **Category B (`Reasoned Recommendation` — `UNR-01`–`UNR-04`):** Provisional stack, pilot city, CPU dev environment, and baseline approach are recommended (`PROPOSED`) pending verification/team approval.
- **Category C (`Team Approval Required` — `UNR-06`–`UNR-07`):** PR reviewer pairings, secondary support, and technical decision confirmations remain strictly `TBD` / `UNDER EVALUATION` (`UNR-05` primary workstream allocation resolved via `DEC-17`).
- **Category D (`Live Queries / Experiments Required` — `UNR-08`–`UNR-17`):** Live data inventories, local CPU installation smoke tests, actual runtimes/memory, bottlenecks, and quality-gate thresholds remain unresolved until executed/measured.

| ID | Item | Category | Why unresolved | Evidence required | Resolution method | Dependency | Status | Target phase |
|---|---|---|---|---|---|---|---|---|
| `UNR-01` | Primary and fallback InSAR stack selection (`DEC-09`) | Technical (Cat. B) | Real CPU co-registration, SNAPHU/tophu comparison and MintPy handoff verified | [PH-02 evidence](PH02_ACCEPTANCE.md) and formal stack approval | Experiment and team decision | PH-04 | Open for formal confirmation | PH-01?PH-02 |
| `UNR-02` | First pilot city selection (`DEC-10`) | Research / Team (`Cat. B`) | `Delhi NCR` (burst-cropped SW corridor) recommended (`PROPOSED`) with `Ahmedabad` backup, pending live gap & `DELH` checks | Live `asf_search` 2021–2026 gap stats + `DELH` date check + burst disk estimate + team vote | Reasoned rec. + Research + Team decision | `PH-03`–`PH-04` | `Open` (`PROPOSED`) | `PH-03` |
| `UNR-03` | Laptop OS/WSL2 CPU dev environment standard | Technical (`Cat. B`) | `ISCE2`/`GMTSAR` require Linux/WSL2 (no native Windows); teammate laptop hardware specs uninventoried | Team hardware survey (`CPU`, `RAM`, `NVMe`, `WSL2`) + green `pytest` env check | Reasoned rec. + Local setup | `PH-01`–`PH-04` | `Open` (`PROPOSED`) | `PH-01` |
| `UNR-04` | Conventional baseline method lock (`B0` / `DEC-15`) | Technical (`Cat. B`) | Conventional `SBAS` is `PROPOSED`, contingent on `PH-02` gap audits not disconnecting pair graphs | Pair-network connectivity test on actual pilot city acquisition dates | Reasoned rec. + Research | `PH-04` | `Open` (`PROPOSED`) | `PH-03` |
| `UNR-05` | Primary team member workstream & module ownership (`DEC-08` -> `DEC-17`) | Team (`Cat. C`) | Previously deferred pending module planning; resolved by team workstream allocation (`WS-B`: Yash Mishra, `WS-A`: Sohan, `WS-C`: Saksham, `WS-D`: Shivani) | Recorded in `TEAM_AND_TASKS.md` & `DEC-17` | Team decision | All phases | `Resolved` (`DEC-17`) | `PH-02` |
| `UNR-06` | Peer PR reviewer pairings & secondary support (`TEAM_AND_TASKS.md`) | Team (`Cat. C`) | Primary owners and `INT-1`–`INT-4` integration lead (`Shivani`, `WS-D`) are assigned, but cross-reviewers & backup support remain unapproved | Agreed reviewer matrix in `TEAM_AND_TASKS.md` | Team decision | PR workflow | `Open` (`TBD`) | `PH-01`–`PH-02` |
| `UNR-07` | Observation geometry scope (`DEC-11`: `LOS` vs `asc+desc`) & formal `DEC-12`/`DEC-13`/`DEC-14`/`DEC-16` confirmation | Team (`Cat. C`) | Requires `PH-02` asc/desc overlap stats + explicit team sign-off | Dual-track gap check + team approval in `DECISION_LOG.md` | Research + Team decision | `PH-03`–`PH-04` | `Open` (`UNDER EVALUATION`) | `PH-03` |
| `UNR-08` | Live Sentinel-1 asc/desc track IDs, burst IDs, & 2021–2026 acquisition gaps per city | Research (`Cat. D`) | [Exact ASF/CDSE records and observed gaps](PH02_ACCEPTANCE.md#catalog-results) verified for all three compact audit boxes | Live ASF/CDSE queries with downloadable inventories | Live API query (`Research`) | `PH-03` (`UNR-02`) | `Resolved` for the audit boxes | `PH-02` |
| `UNR-09` | UNR `DELH`/`DELI` active span overlap & search for alternative Kolkata/Ahmedabad GNSS/CORS | Research (`Cat. D`) | Queried live (`2026-12-08`, [WS-C record](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685)): `DELH` spans `2023-09-10`..`2025-09-13` (`14` rows, `0` in `2021–2022`); `DELI` is in California; `DLHI` has `7` rows (`2021-09`); `LIAA` ends `2021-02`; `KOLK` returns `404`; `GAAR`/`GJRT`/`GUJT` are sparse campaign-only | Live `geodesy.unr.edu` `.tenv3` queries & formal `Grade C` disposition for `2021–2022` `B0` | Live catalog check (`Research`) | `PH-05`, `PH-08` (`Grade A` vs `B/C`) | `Resolved` (`Grade C` accepted for `2021–2022` `B0`) | `PH-02` |
| `UNR-10` | CGWB India-WRIS active well counts inside city AOIs & NWDP/Bhoonidhi API/license terms | Research (`Cat. D`) | [CGWB well audit](PH02_ACCEPTANCE.md#reference-and-cgwb-well-density-audit) verified via canonical NWIC NWDP CKAN API (`https://nwdp.nwic.gov.in`, `Other (Open)`, free reproduction w/ attribution; resolves `indiawris.gov.in` missing intermediate CA under `certifi`): `2021–2022` manual counts `10` (`5.08/100 km^2`) Delhi SW, `17` (`6.23/100 km^2`) Kolkata, `3` (`1.18/100 km^2`) Ahmedabad; `2023–2025` 6-hr telemetry `9`/`2`/`2`. ISRO Bhoonidhi S-band API terms remain deferred to optional `PH-09` (`X1`) | Reproducible NWDP CSV audit ([JSON](evidence/ph02/cgwb_well_audit.json), [CSV](evidence/ph02/cgwb_stations_in_boxes.csv)) & Bhoonidhi deferral note (`DEC-14`) | Live portal query (`Research`) | `PH-05`, `PH-09` (`X2` / optional `X1`) | `Resolved` for CGWB/NWDP (`Bhoonidhi` deferred to `PH-09`) | `PH-02` |
| `UNR-11` | COMET-LiCSAR exact active frame IDs & completeness over Delhi NCR, Kolkata, Ahmedabad | Research (`Cat. D`) | [COMET polygons and public epoch listings](PH02_ACCEPTANCE.md#catalog-results) verified. Delhi and Kolkata have full-box frames. Ahmedabad has no intersecting mapped frame. | COMET portal geometry and public archive listings | Live portal query (`Research`) | `PH-05` (`B2` / `D1` fallback) | `Resolved` for the audit boxes | `PH-02` |
| `UNR-12` | `burst2safe` + `ISCE2 topsStack` + `tophu` vs `SNAPHU` CPU compatibility & `MintPy` license check | Technical (`Cat. D`) | `burst2safe` + `ISCE2` documented by ASF, but `tophu` drop-in use inside `ISCE2` & actual laptop install/RAM need local test | Local 2-burst `ISCE2` + `MintPy` + `tophu`/`SNAPHU` benchmark on team laptop | Local Experiment (`Smoke test`) | `PH-04` (`UNR-01`) | `Open` (`TO VERIFY`) | `PH-01`–`PH-02` |
| `UNR-13` | NISAR L2 `GUNW` (post-21 Oct 2026) frame availability over target cities (`X1`) & CDSE `openEO` InSAR support | Research (`Cat. D`) | Live ASF `GUNW` search (`2026-06-01`..`2026-12-08`, [WS-C record](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685)) returned `45` Delhi SW, `21` Kolkata, and `26` Ahmedabad granules (`2026-10-20`..`2026-12-01`). CDSE `openEO` InSAR operator support remains deferred (`D1` / optional `PH-09`) | Live ASF NISAR `GUNW` query; `X1` stays post-core per `DEC-05`/`DEC-14` | Live catalog check (`Research`) | `PH-09` (`X1` optional) | `Resolved` for ASF `GUNW` (`openEO` deferred) | `PH-02` / `PH-09` |
| `UNR-14` | Measured `B0` runtime, peak RSS, storage (`raw/scratch/retained`), & laptop feasibility | Experimental (`Cat. D`) | Cannot promise or know CPU/RAM cost without running actual pilot stack (`DEC-07`) | Complete stage-profiled `B0` run via `MOD-02` (`PH-04`–`PH-05`) | Experiment (`B0` run) | `PH-06`, Cloud VM decision | `Open` (`TBD`) | `PH-04`–`PH-05` |
| `UNR-15` | Empirical bottleneck diagnosis (`ARCH-Q3`: does unwrapping dominate city laptop runs?) | Experimental (`Cat. D`) | OPERA unwrapping dominance is from North American 30 m continental production, unverified on city laptops | Stage percentage breakdown from `PH-05` telemetry | Experiment (`PH-05` analysis) | `PH-06` (`D3` vs `D2` routing) | `Open` (`TO VERIFY`) | `PH-06` |
| `UNR-16` | Pre-registered numerical quality-gate thresholds (`DEC-12`: `configs/gates/quality_gate.yaml`) | Experimental (`Cat. D`) | Thresholds must anchor to `B0`'s empirical stable-area noise floor $\sigma_{\text{stable}}$ and fit uncertainty (`PART 7`) | Compute $\sigma_{\text{stable}}$, $\sigma_{\text{fit}}$, and signal SNR from `B0` (`EVALUATION_PROTOCOL.md` Sec. 9) | Experiment + Team lock | `PH-07` | `Open` (`TO BE DEFINED AFTER BASELINE`) | `PH-06` |
| `UNR-17` | Optimal `D3` lever configs, measured cost savings + quality deltas, & multi-city transfer (`PH-07`–`PH-08`) | Experimental (`Cat. D`) | Depends on running controlled sweeps on pilot city and leave-one-city-out transfer on Kolkata (C-band deltaic test) & Ahmedabad | Paired `comparison_table.csv` + `transfer_matrix.csv` across all evaluated cities | Experiment (`PH-07`–`PH-08`) | `PH-09`–`PH-10` | `Open` (`TBD`) | `PH-07`–`PH-08` |

---

## WS-A acceptance audit (2026-12-07)

| Scope | Status | Evidence and remaining acceptance criteria |
|---|---|---|
| `PH-01` | `PARTIAL` | Installable package, locked CPU environment, config/telemetry, hardware inventory command, Ruff lint/format checks, and CPU Python CI are present. Clean CI on Ubuntu and Windows verifies package installation and pytest. Native Windows and Ubuntu CI both passed with the conda-forge recipe. Local Ubuntu WSL2 also passed. The other three laptop checks, DEL-01 acknowledgements and M1 sign-off remain open. |
| `MOD-01` | `PARTIAL` | Immutable city/run config, config hashing, YAML/JSON loaders, CLI overrides, and sweep validation for network, multilook and coherence fields were verified. The existing WS-C gate template remains unlocked. Delhi baseline configs are integrated. Duplicate configuration keys are rejected. Backend-specific levers and the shared gate contract and calibration remain open. |
| `PH-01` | `PARTIAL` | Package, CPU lockfile, telemetry, hardware checks and CI verified. Sohan, Yash and Saksham passed their laptop checks. Shivani supplied DEL-01 and hardware evidence, with loopback blocked by the sandbox. The equivalent WS-C receipt is recorded. Formal approval of DEC-18 remains pending. |
| `MOD-01` | `PARTIAL` | Immutable city/run config, config hashing, YAML/JSON loaders, CLI overrides, and sweep validation for network, multilook and coherence fields were verified. The existing WS-C gate template remains unlocked. Approved pilot configs, backend-specific levers and the shared gate contract and calibration remain open. |
| `MOD-02` | `PARTIAL` | Minimum viable instrumentation is implemented, including separated ASF transfer, encoded response-body bytes, SAFE assembly, cached auxiliary checks, JSONL events, CPU/RSS/storage samples, and atomic telemetry. In WSL2 with burst2safe 2.0.3 and aiohttp 3.14.5, a loopback replay of the original PH-02 files for 2021-01-03 measured 312,407,662 bytes in 13.21 s and SAFE assembly in 21.58 s. All 16 SAFE member hashes matched the existing checkpoint. PR #21 records a real three-epoch cold B0 and warm-coreg EXP-001. The full-pilot verification receipt has 61 reused epochs and zero transferred bytes. Its 0.482 s labeled download time was cached auxiliary verification. A fresh authenticated ASF split trace and the full B0 ledger remain to be captured on the next approved acquisition and at PH-05, respectively. Cloud billing is deferred. [Three-epoch run and warm reuse](https://github.com/YashMishra9/Dhara--Drishti/pull/21) · [61-epoch receipt](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7588215751) |
| `MOD-03` | `PARTIAL` | ASF metadata and per-burst gap audit, exact window filtering, authenticated burst adapter, SAFE inventory checkpoints, local and checksum-pinned remote auxiliaries, and resolved handoff are implemented. Retry, corrupt/cache mismatch handling and remote-to-topsStack wiring are tested. Public precise-orbit lookup and retrieval passed. Sohan verified authenticated WSL2 SAFE staging for the ASF documentation burst (128,913,631 SAFE bytes). An acquisition-only CLI can now stage an approved plan and retain attempt telemetry. The approved Delhi inventory and prepared DEM have a verified standalone receipt. The pipeline can select the first checksum-pinned prepared DEM source that covers the AOI. The GLO-30 preparation CLI discovers raw tiles and prepares a WGS84 ellipsoidal ISCE bundle. An offline 8?8 crop crossing the Delhi E076/E077 seam verified both pinned tiles, the EGM2008 grid, and XML/VRT readback with zero download bytes. Prepared products for additional cities require approved extents and source pins. |
| `MOD-04` | `COMPLETE` (minimum viable) | CPU ISCE2 topsStack staged the local DEM/orbits, cropped to intersecting bursts, co-registered two real two-burst epochs with NESD, emitted matched radar SLCs and lat/lon/height/incidence geometry, and handed off to MOD-05 in PR #19. The production validator reproduced [measured post-resampling residuals](evidence/ph02/cpu_smoke.json) from those rasters. Tests cover ISCE discovery, upstream AOI intersection, the disk floor, corrupt SAFE inputs, geometry-only and NESD paths, and backend error reporting. Full 61-epoch processing and the archived B0 remain PH-04/M4 work. Tighter AOI cropping is deferred to PH-06/07. GMTSAR is a fallback if needed and COMPASS is conditional on D2. |
| `MOD-07` (WS-A core) | `PARTIAL` | Shared run schema, isolated B0/EXP execution, run and cost artifacts, failure summaries, and CLI are tested. Real mode reaches the same runner via a mocked external pipeline. The real preflight failed before SAR processing. Reproducible one-command approved B0 with geocoded LOS, uncertainty and quality artifacts, real stage telemetry, archival and M4 sign-off remain open. Verified warm-coreg reuse and real sweeps follow the baseline. |

### PH-01 / M1 verification (2026-12-07)

- WS-A host: Windows 11, Intel Core i5-1135G7 (4 cores / 8 threads), 15.8 GiB RAM and approximately 54 GiB free on the SSD workspace volume. The hardware snapshot was generated locally.
- Clean native Windows conda-forge prefix via Micromamba 2.10.0 and Python 3.11.18. Package integrity check passed, with no CUDA/GPU packages in the environment. Full pytest suite passed (28 tests) and the required configuration/telemetry checks passed (7 tests).
- Sohan's Ubuntu WSL2 verification: Micromamba 2.10.0, Python 3.11.18, 4 physical/8 logical CPU cores, 8,214,188,032 bytes RAM and 58,231,005,184 bytes free disk. Dependency check and hardware snapshot succeeded. All 28 tests passed in 2.14 s.
- The clean Ubuntu conda-forge job passed dependency checks and all 28 tests. Locked Windows and Ubuntu jobs passed lint, formatting and pytest. [CI run](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/47831391820)
- **Pending `PH-01` / `M1` Closure (`DEC-18 [PROPOSED]`):** Sohan (`WS-A`), Yash (`WS-B`), and Saksham (`WS-C`, re-verified on `89fa479` with `30/30` passing in `tests/test_config.py` + `tests/test_telemetry.py` including `test_loopback_transfer_repackaging_trace`) have complete passing receipts. Because `WS-D` (Shivani) is currently inactive after passing `DEL-01`, `pip check`, `hardware_snapshot.py`, and 28/29 CPU checks (sandbox-only `[WinError 10013]` on loopback), `DEC-18 [PROPOSED]` awaits active-team sign-off to formally reassign the unsandboxed loopback verification/sign-off to Saksham (`WS-C`) and close `M1`, `DEC-09`, and `M2`. [Team coordination](https://github.com/YashMishra9/Dhara--Drishti/issues/1)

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
