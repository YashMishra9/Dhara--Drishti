# DOC01 — Project Definition

**Project:** Dhara-Drishti  
**Challenge ID:** `EYICPS#50` (e-Yantra Innovation Challenge)  
**Document Version:** 0.4 | **Status:** `CONFIRMED` (`PH-01`–`PH-06` Complete; `PH-07`/`PH-08` Active Under `DEC-09`–`DEC-20`) | **Last Updated:** 2026-12-12

---

## 1. Project Title and Metadata

| Attribute | Value | Classification |
|---|---|---|
| **Project Name** | Dhara-Drishti | `CONFIRMED` |
| **Challenge ID** | `EYICPS#50` | Official Challenge Info |
| **Domain** | Sustainability / Urban | Official Challenge Info |
| **Area** | Environment | Official Challenge Info |
| **Problem** | Land Subsidence Mapping | Official Challenge Info |
| **Primary Direction** | D3 — Budgeted Land Subsidence Mapping Pipeline | `CONFIRMED` |
| **Initial Target Cities** | Delhi NCR, Kolkata, Ahmedabad | `CONFIRMED` |
| **Team Members** | Yash Mishra (`WS-B`), Sohan (`WS-A`), Saksham (`WS-C`), Shivani (`WS-D`); PR reviewers & secondary support `TBD` | `CONFIRMED` |
| **Current Maturity** | `PH-01`–`PH-06` Complete (`M1`–`M6`); `PH-07` (`D3` sweeps) & `PH-08` staging in progress | `VERIFIED` |

---

## 2. Executive Summary

**Dhara-Drishti** is an engineering and empirical research project addressing urban land subsidence mapping across Indian cities under strict computational budgets. Its core framing is:

> **An India-specific study of computational cost, deformation-map quality, and cross-city transferability of a budgeted land subsidence mapping pipeline.**

While academic InSAR studies have already shown localized subsidence in major Indian metropolitan centers, existing workflows remain one-off, expert-driven pipelines whose runtime, memory, and storage bottlenecks on standard laptop-class CPU hardware are rarely measured systematically. Dhara-Drishti addresses this engineering gap by first establishing a reproducible conventional baseline (`B0`) on one evidence-selected pilot city, profiling every processing stage, and then evaluating controlled cost-reduction levers inside a single configurable pipeline (`D3`) against a pre-registered quality gate across Delhi NCR, Kolkata, and Ahmedabad.

---

## 3. Official Problem Statement

The following text represents the **authoritative challenge requirements**, quoted verbatim:

- **Official Problem Description:** *"Land subsidence is understudied in India and satellite image processing for it is computationally intensive, though potential remains high with new programmes such as NISAR."*
- **Engineering Opportunity:** *"Create land subsidence maps for Indian cities with a scalable, computationally cheap model."*

### Boundary Between Official Requirements and Engineering Approach

| Layer | Statement | Authority Status |
|---|---|---|
| **Deliverables implied by official text** | Land subsidence maps (`maps`) across multiple Indian cities (`Indian cities`) produced via a scalable, computationally cheap model/workflow | Official Challenge Requirement |
| **Context in official text** | India understudied gap; compute intensity of satellite processing; NISAR named as a promising opportunity (**not** a mandatory sensor) | Official Challenge Context |
| **Omitted by official text** | No prescribed satellite mission, algorithm, programming language, framework, dataset, or official judging weights | Official Boundary (`TO VERIFY` if portal publishes rubrics later; ideation attachment mention of judging criteria remains unverified `[A?]`) |
| **Our Proposed Engineering Approach** | D3 Budgeted Pipeline, candidate Sentinel-1/InSAR processing, optional NISAR cross-check, laptop-first CPU execution | `CONFIRMED` team direction / `PROPOSED` technical choices |

*(In this project, "model" in the official brief is interpreted operationally as a configurable, reproducible geospatial processing pipeline rather than a black-box predictive machine-learning model, while remaining open to revision if justified in `DECISION_LOG.md`.)*

---

## 4. Background and Problem Context

Land subsidence in Indian cities—frequently linked in scientific literature to heavy groundwater extraction and compaction of compressible alluvial or deltaic sediments—poses long-term hazards to urban buildings, transport corridors, drainage, and coastal flood resilience.

### Why Existing Work Does Not Solve the Engineering Gap

1. **One-off studies exist, repeatable low-cost workflows do not:** Peer-reviewed InSAR studies already map hotspots in Delhi NCR (e.g., Kapashera and Faridabad), Ahmedabad (SBAS), and Kolkata (PS-InSAR), plus a 2026 national coastal study. The gap is not merely showing that Indian cities subside—it is providing a **cheap, repeatable, transparent workflow** whose cost-quality trade-offs are measured and transferable to new cities by configuration.
2. **India-specific data realities break naive global assumptions:**
   - **Sentinel-1 cadence over India (`RESEARCH FINDING`):** Unlike regions with dual-satellite 6-day coverage, ESA's Sentinel-1 mission status over India reflects single-satellite acquisition (Sentinel-1A until retirement on 29 June 2026, transitioning to Sentinel-1D, with Sentinel-1C/D not intended to add Indian capacity and missed passes unrecoverable). Any Indian Sentinel-1 pipeline must plan for a **nominal 12-day cadence with gaps**, not a 6-day cadence.
   - **Pre-processed continental stacks exclude India (`VERIFIED`):** NASA OPERA `DISP-S1` covers North America, meaning Indian cities cannot rely on OPERA co-registered stacks.
   - **NISAR maturity constraint (`VERIFIED`):** Validated NISAR Level 0–2 products released in November 2026 cover acquisitions starting 21 October 2026 (with provisional records back to 17 June 2026 and full historical backlog reprocessing planned for 2027). Consequently, NISAR cannot yet support multi-year trend baselines in late 2026, though it offers a valuable optional spatial cross-check.
3. **Unmeasured compute claims:** While OPERA's continental North American production documentation identifies phase unwrapping as the dominant runtime stage, laptop-scale CPU execution for Indian city footprints has not been systematically profiled across stages.

---

## 5. Problem Definition

Dhara-Drishti investigates three concrete engineering questions:

1. **Where does the compute actually go?** When mapping urban land subsidence on a CPU-only laptop for an Indian city, which stages (acquisition, co-registration, interferogram generation, phase unwrapping, time-series inversion, corrections, or geocoding) dominate wall-clock time, peak resident memory, and disk footprint?
2. **Which cost levers preserve map credibility?** Which controlled parameter adjustments—such as sparse long-baseline temporal networks, spatial multilooking/posting, coherence-based masking, AOI/burst cropping, or scatterer selection—materially cut compute while staying within pre-registered accuracy tolerances relative to a full conventional baseline (`B0`) and independent checks?
3. **Do budgeted settings transfer across diverse Indian cities?** Does a configuration tuned on one pilot city transfer cleanly to cities with markedly different urban density, vegetation/deltaic coherence, and subsidence rates (Delhi NCR, Kolkata, Ahmedabad)?

---

## 6. Project Objectives

| ID | Objective | Category |
|---|---|---|
| `OBJ-01` | Establish a reproducible conventional full-stack baseline (`B0`) on one evidence-selected pilot city and profile every processing stage on CPU laptop hardware. | Core Engineering (`CONFIRMED`) |
| `OBJ-02` | Define pre-registered output-quality tolerances and evaluation metrics before running optimisation experiments. | Scientific Rigor (`CONFIRMED`) |
| `OBJ-03` | Measure computational savings alongside output-quality changes across controlled processing levers inside one unified pipeline (`D3`). | Core Research (`CONFIRMED`) |
| `OBJ-04` | Evaluate cross-city transferability across Delhi NCR, Kolkata, and Ahmedabad via configuration-only onboarding, reporting each city separately. | Scalability & Generalisation (`CONFIRMED`) |
| `OBJ-05` | Produce geocoded deformation-rate maps (targeting mm/yr LOS with uncertainty/quality masks) and full cost-accuracy comparisons. | Primary Deliverable (`CONFIRMED`) |
| `OBJ-06` | Optionally evaluate bounded differentiators (`X1` NISAR spatial pattern cross-check, `X2` CGWB groundwater overlay) strictly after core multi-city coverage succeeds. | Optional Differentiators (`PROPOSED`) |

---

## 7. Proposed Solution

Rather than building fragmented per-member prototypes, Dhara-Drishti uses **one shared configurable pipeline** coupled to a stage-level profiler and evaluation harness.

### Candidate Directions Evaluated During Ideation

| Direction | Core Mechanism | Assessment Summary | Project Role |
|---|---|---|---|
| **D1 — Reuse-and-audit** | Ingest ready-made unwrapped interferograms (`HyP3`, `LiCSAR`, `NISAR GUNW`), run light inversion and closure-error screening | Laptop-light, but shifts compute upstream and faces quota/queue/resolution limits (`80–111 m`) | **Fallback & `B2` Sanity Reference** (`PROPOSED`) |
| **D2 — Sequential phase-linking engine** | Mini-stack phase linking with compressed SLCs (e.g., `dolphin`) bounding per-new-date covariance cost | Strong incremental scaling per new acquisition, high integration complexity, speeds up covariance stage that may not dominate runtime | **Switch-over Option** if `PH-05` profiling shows phase linking/covariance dominates (`PROPOSED`) |
| **D3 — Budgeted pipeline** | One configurable standard-toolchain pipeline exposing explicit cost levers tested against full baseline `B0` across 3 cities | Directly measures where compute lives, optimizes dominant bottleneck once verified, tests cross-city transferability | **Primary Confirmed Direction** (`CONFIRMED`) |

Operational interpretations of **"scalable"** and **"computationally cheap"** (`PROPOSED`, subject to verification in `PH-05`/`PH-07`):
- **Scalable (`PROPOSED`):** Adding a new city requires only a city configuration file (no code modifications); resource cost grows predictably with AOI area and pair count (and per-date incremental cost if `D2` is triggered).
- **Computationally cheap (`UNDER EVALUATION`):** Hypothesis `[U]` that city-scale processing can finish in hours on a standard CPU-only laptop without a dedicated GPU, tracked alongside peak RAM, disk volume, and optional cloud/credit expenditure. No specific runtime or memory limit is promised until measured.

---

## 8. Primary Direction: D3 Budgeted Pipeline

The D3 pipeline executes two modes through the **exact same codebase**:

1. **Conventional Baseline Mode (`B0`):** Full recommended pair network, standard posting/multilooking, full AOI coverage, and complete stage timing.
2. **Budgeted Lever Mode (`EXP-*`):** Controlled perturbation of explicit candidate cost levers:
   - **Temporal network geometry / density:** e.g., sparse redundant or long-temporal/short-perpendicular-baseline pairs vs. dense sequential networks (avoiding naive temporal subsampling that aliases seasonal monsoon/groundwater cycles).
   - **Spatial resolution / posting (multilooking):** e.g., coarser spatial posting reducing pixel count fed into filtering and unwrapping.
   - **Coherence-based masking:** masking low-coherence water/vegetated cells prior to expensive unwrapping.
   - **Study-area / burst cropping:** restricting processing footprint strictly to the urban AOI + stable reference margin.
   - **Scatterer / processing configuration:** e.g., PS-only vs. PS+DS (noting PS sparsity risk in vegetated/deltaic zones) or optional mini-stack parameterisation if profiled bottleneck warrants it.

**Honesty & Pivot Rule (`CONFIRMED`):** If profiling reveals phase linking dominates instead of unwrapping, Dhara-Drishti may pivot to `D2`. If `B0` cannot complete on a laptop even for one city, a single cloud VM (with full cost logged) is evaluated. If no lever satisfies the pre-registered quality gate, that negative result is reported openly alongside `D1` fallback outputs.

---

## 9. Project Scope

Dhara-Drishti covers end-to-end research, architecture, configurable CPU-first pipeline implementation, profiling instrumentation, multi-city experimentation, map generation, and reproducible validation across three Indian metropolitan study areas. It excludes algorithm invention claims, mandatory GPU/cloud architectures, and unverified predictive risk modelling.

---

## 10. Features and Capabilities Within Scope (`PROPOSED` / `UNDER EVALUATION`)

- **City Configuration Profiles:** YAML/JSON schemas defining AOI bounds, tracks/orbits, fixed study time windows, and lever settings.
- **Data Acquisition & Staging:** Automated metadata querying, download manifests, checksum validation, and burst/AOI subsetting.
- **Reproducible Baseline Runner (`B0`):** End-to-end execution of a conventional open-source InSAR chain with deterministic stage checkpoints.
- **Stage Resource Profiler:** Per-stage wall-clock runtime, CPU-seconds, peak RSS memory, raw/scratch/retained storage, and cold vs. warm run tracking.
- **Controlled Lever Sweeps:** Parameter sweeps generating paired cost-vs-quality curves and Pareto candidates.
- **Deformation Map Export:** Geocoded GeoTIFF velocity maps (preferably mm/yr LOS), per-pixel fit uncertainty/standard error, coherence/closure masks, and visual comparison figures.
- **Validation Harness:** Baseline agreement (`Delta_B0`), stable-region residual floor, published hotspot comparison (`B1`), ascending/descending consistency (if both geometries are feasible), and optional independent processor (`B2`) / CGWB groundwater attribution (`X2`) / NISAR cross-check (`X1`).

---

## 11. Explicit Exclusions and Out-of-Scope Items

1. **No claim of inventing a new InSAR mathematical estimator:** Core interferometry and unwrapping rely on validated open-source algorithms; our contribution is measured cost-quality engineering and cross-city India evaluation.
2. **No mandatory GPU or CUDA requirement:** GPU-only libraries are excluded from required dependencies.
3. **No mandatory commercial cloud infrastructure:** Cloud VMs or paid credits are fallback options only if laptop execution fails profiling.
4. **No near-real-time streaming product track:** Single-satellite 12-day cadence with gaps undermines NRT urban subsidence alerting; focus remains multi-year deformation velocity mapping.
5. **No detect-first supervised ML models (`PARKED`):** Excluded due to absence of labelled Indian urban subsidence training sets, poor generalization on sparse velocity fields, and regional aquifer signals defeating small-patch detection assumptions.
6. **No ML-assisted atmospheric correction (`PARKED`):** Excluded as core work because literature indicates long Sentinel-1 series already average down tropospheric noise and no evidence identifies atmospheric correction as the compute bottleneck.
7. **No conflation of LOS with vertical subsidence:** Single-track LOS estimates will **not** be labelled as vertical displacement unless multi-geometry decomposition (`ascending + descending`) is explicitly performed and justified.
8. **No predictive susceptibility or hazard forecasting models:** Supplementary overlays (e.g., CGWB wells) provide physical attribution context only, not geotechnical risk forecasting.

---

## 12. Initial Target Cities

| City | Candidate Characteristics (Hypothesis / Literature Context) | Selection Role | Data & Reference Status |
|---|---|---|---|
| **Delhi NCR** | Dense inland urban core; strong published subsidence (`Kapashera >11–17 cm/yr`, `Faridabad ~3 cm/yr` LOS in `Garg et al., 2022`); UNR NGL `DELH` checked | **`CONFIRMED` Pilot (`DEC-10`/`DEC-19`)** (SW Delhi corridor `[77.00, 28.48, 77.13, 28.62]`) | **`VERIFIED` (`PH-04`–`PH-06` Complete):** `61` epochs (`0` gaps `>12 d`), `DELH` `0` overlap in `2021–2022` (`Grade B/C` w/ `CGWB`), `B0` `934,462` px |
| **Kolkata** | Vegetated deltaic coastal city (~196 sq km core); slower published rates (`-2.8` to `-5.5 mm/yr` mean in `Thakur et al., 2026`); higher C-band decorrelation risk | Mandatory `PH-08` test of `mm/yr` sensitivity & coherence limits (`DEC-20`) | `VERIFIED` catalog (`61` ep, `0` gaps), DEM & orbits staged; SAR screening & execution queued (`PH-08`) |
| **Ahmedabad** | Semi-arid growing urban basin; published SBAS rates (`-1.5` to `-3.5 cm/yr` LOS in SW/SE sectors, `Pandit et al., 2025`) with CGWB link | Mandatory `PH-08` arid-basin test (`DEC-20`) | `VERIFIED` track `34` catalog (`59` ep; `3` test epochs staged), DEM & orbits staged; SAR execution queued (`PH-08`) |

**Pilot Selection Rule (`CONFIRMED`):** **Delhi NCR** (burst-cropped SW corridor) is recommended as the **`PROPOSED`** pilot city based on signal-to-noise ratio and `DELH` GNSS potential, with **Ahmedabad** as backup. Final team approval occurs in `PH-03` strictly after completing live `asf_search` gap audits and burst sizing checks (see [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md#132-pilot-city-recommendation-proposed--subject-to-verification-gate--team-approval)). Additional cities can be added later via configuration files.

---

## 13. Initial Technical Direction and Geophysical Distinctions

- **Candidate Sensor & Method (`UNDER EVALUATION`):** Sentinel-1 IW `SLC-BURST` + InSAR time-series processing (with conventional `SBAS` provisionally recommended for `B0`, `PROPOSED`) is our primary candidate direction, not an official challenge mandate. NISAR L-band (`GUNW`, 80 m) is optional (`X1`).
- **Provisional Stack (`PROPOSED`, `DEC-09`):** Research-based comparison recommends **`asf_search` + `burst2safe` (`BSD-2-Clause`) -> `ISCE2 topsStack` (`Apache-2.0`, Linux/WSL2 CPU) + `SNAPHU` (benchmarking permissive `tophu`) -> `MintPy` (`GPL-3.0-or-later`)**, with **`GMTSAR + MintPy`** as lightweight CPU fallback and **`ASF HyP3` / `COMET LiCSAR`** as `B2` sanity checks or `D1` fallback. Local laptop installation and compatibility remain `TO VERIFY` in `PH-01`–`PH-02`.

### Mandatory Technical Distinctions

| Concept A | vs. Concept B | Why Dhara-Drishti Never Conflates Them |
|---|---|---|
| **Raw SAR Imagery (`SLC` / `GRD`)** | **Processed Deformation Products (`GUNW` / `DISP-S1`)** | `SLC` retains phase needed for InSAR; `GRD` discards phase and cannot generate interferograms. Pre-processed products inherit upstream unwrapping choices. |
| **Interferogram (Wrapped / Unwrapped Phase)** | **Deformation Map (`mm/yr` Velocity)** | A single interferogram contains topography, atmosphere, noise, and unwrapping errors; velocity maps require multi-temporal inversion, referencing, and error screening. |
| **Line-of-Sight (`LOS`) Displacement** | **Vertical Land Subsidence** | Radar measures 1D displacement along the satellite look vector, mixing vertical and horizontal components. Single-track results remain `LOS` unless decomposed with ascending + descending geometries. |
| **Interferometric Coherence** | **Deformation Accuracy** | High coherence ensures stable phase statistics, but systematic unwrapping errors, reference bias, or unmodeled troposphere can still yield wrong velocities. |
| **Baseline Agreement (`Delta_B0`)** | **Independent Ground Truth** | Matching `B0` verifies approximation fidelity relative to our reference pipeline, **not** true geophysical accuracy against GNSS or levelling. |

---

## 14. Computational Constraints (`CONFIRMED`)

- **Laptop-first development:** All core workflow code and tests must run on standard team laptops.
- **No dedicated GPU required:** CPU-based processing is the primary assumption.
- **Optional cloud:** Cloud computing (e.g., HyP3, CDSE openEO, or a single CPU VM) is strictly optional and justified only if `PH-05` profiling demonstrates laptop infeasibility, with monetary/credit costs recorded in full.
- **No unmeasured SLA promises:** No target runtime, RAM ceiling, or disk cap is claimed or promised prior to empirical measurement.

---

## 15. Success Criteria (Without Invented Numerical Thresholds)

Dhara-Drishti will be considered successful when all of the following structural outcomes are demonstrated honestly:

1. **Reproducible Baseline & Bottleneck Profile:** A complete conventional baseline (`B0`) runs end-to-end on one evidence-selected pilot city with verified stage-by-stage runtime, peak memory, and disk telemetry.
2. **Pre-Registered Quality Gate Evaluated:** Quantitative acceptance criteria relative to `B0` and independent checks are locked prior to optimisation sweeps and applied strictly without post-hoc tuning.
3. **Paired Cost-Quality Evidence:** Every tested optimisation configuration reports computational savings **side-by-side** with corresponding deformation-map quality deltas.
4. **Multi-City Maps with Uncertainty:** Geocoded deformation-rate maps (targeting mm/yr LOS, or vertical where dual-geometry supports it) accompanied by uncertainty/quality masks are produced and reported separately for at least two—and preferably all three—initial cities (Delhi NCR, Kolkata, Ahmedabad).
5. **Configuration-Only Scalability:** Onboarding a new city requires configuration inputs rather than code edits, supported by measured scaling curves across pair/date counts and AOI size.
6. **Leave-One-City-Out Generalisation & Honesty:** A configuration tuned on the pilot city is evaluated blindly on the remaining cities, and any negative findings (failures to meet the quality gate or poor cross-city transfer) are documented transparently.

---

## 16. Expected Deliverables

| ID | Deliverable | Phase | Status |
|---|---|---|---|
| `DEL-01` | Project foundation, architecture, research registry, evaluation protocol, and governance documentation | Documentation Foundation | `VERIFIED` (Merged & maintained across `PH-01`–`PH-08`) |
| `DEL-02` | Evidence-backed dataset audit, toolchain license/benchmark report, and pilot city selection matrix | `PH-02`–`PH-03` | `VERIFIED` ([PH02_ACCEPTANCE.md](PH02_ACCEPTANCE.md), [PH03_ACCEPTANCE.md](PH03_ACCEPTANCE.md)) |
| `DEL-03` | Reproducible conventional baseline (`B0`) pipeline and initial pilot deformation map | `PH-04` | `VERIFIED` ([PH-04 evidence](evidence/ph04/stage3_summary.json)) |
| `DEL-04` | Stage-level CPU/memory/storage baseline profile and bottleneck diagnosis report | `PH-05`–`PH-06` | `VERIFIED` ([PH-05](evidence/ph05/ph05_baseline_eval.json), [PH-06](evidence/ph06/ph06_bottleneck_report.json), `DEC-12`) |
| `DEL-05` | Budgeted parameter sweep results, Pareto cost-vs-quality curves, and gate compliance tables | `PH-07` | `IN PROGRESS` (`D3` sweeps & scaling plan active) |
| `DEL-06` | Multi-city deformation maps (`mm/yr` + uncertainty/quality masks) and cross-city transfer report | `PH-08`–`PH-09` | `IN PROGRESS` (`compile_ph08_transfer.py` & Delhi `B0` bundle ready) |
| `DEL-07` | Optional bounded differentiators (`X1` NISAR cross-check, `X2` CGWB groundwater overlay) if core passes | `PH-09` | `IMPLEMENTED` (`X2` verified on Delhi `B0`; `X1` CLI optional post-core) |
| `DEL-08` | Final automated test suite, updated documentation, reproducibility package, and demo artifacts | `PH-10` | `IN PROGRESS` (`INT-1`–`INT-4` & `frontend/` added) |

---

## 17. Team Information

| Member | Assigned Workstream | Primary Responsibility | Module Ownership |
|---|---|---|---|
| Yash Mishra | `WS-B` | Interferometry, deformation estimation, optimisation experiments | `MOD-05`, `MOD-06`, `MOD-07` (`sweeps`) |
| Sohan | `WS-A` | Data acquisition, preprocessing, baseline pipeline | `MOD-01`, `MOD-02`, `MOD-03`, `MOD-04`, `MOD-07` (`B0` core) |
| Saksham | `WS-C` | Evaluation, reference data, GNSS validation, cross-city analysis | `MOD-08` |
| Shivani | `WS-D` | Mapping, visualisation, cost accounting, integration | `MOD-09`, Integration (`INT-1`–`INT-4`) |

Primary workstreams and module ownership follow `DEC-17` ([TEAM_AND_TASKS.md](TEAM_AND_TASKS.md)); PR reviewer pairings and secondary support remain `TBD`.

---

## 18. Assumptions and Risks

| ID | Category | Item | Impact | Mitigation |
|---|---|---|---|---|
| `RSK-01` | Hypothesis `[U]` | Laptop CPU + RAM cannot finish full-stack `B0` baseline for an entire city in practical time | Blocks `PH-04`/`PH-05` | Crop `B0` pilot AOI to key urban bursts first; verify laptop feasibility early; keep single metered cloud VM or `D1` as documented fallback |
| `RSK-02` | Research Risk | Sentinel-1 single-satellite 12-day cadence over India suffers severe acquisition gaps in a target city | Breaks temporal continuity / causes unwrapping failures | Audit exact ASF/CDSE frame timelines per city during `PH-02` before locking pilot city or study period |
| `RSK-03` | Hypothesis `[U]` | No budgeted configuration passes the pre-registered quality gate across cities | Central cost-saving claim yields negative result | Enforce honest reporting policy; analyze *why* levers failed; evaluate `D2` or `D1` per profiling evidence |
| `RSK-04` | Technical Risk | C-band temporal decorrelation in vegetated/deltaic zones (especially Kolkata outskirts) reduces valid pixel coverage | Biased spatial interpolation or missed deltaic subsidence | Measure coherence loss explicitly; test PS+DS vs PS-only carefully; never extrapolate masks across incoherent terrain |
| `RSK-05` | Validation Risk | Public dense GNSS/levelling ground truth may be unavailable for target Indian cities | Limits absolute `mm/yr` error measurement | Distinguish `Delta_B0` from true accuracy; combine stable-area residuals, published maps (`B1`), asc/desc checks, and CGWB correlation |
| `RSK-06` | Legal / Tooling Risk | Selected unwrapper (e.g., Stanford SNAPHU) restricts non-academic/commercial use | Limits open distribution or challenge flexibility | Audit licenses in `PH-02`; evaluate permissive alternatives (`tophu`, `spurt`, etc.) alongside SNAPHU |
| `RSK-07` | Team Risk | Unbalanced workload or duplicated incompatible scripts among 4 developers | Integration failure | Enforce single shared codebase, config schema, metrics schema, and dependency-gated PRs |
