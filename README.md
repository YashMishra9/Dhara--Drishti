# Dhara-Drishti

> **Status:** Foundation Documentation Established (`PH-01` Pending) | **Implementation Status:** Not Started

**Dhara-Drishti** is an open, documentation-first engineering and research project for the **e-Yantra Innovation Challenge (`EYICPS#50`)**. Its goal is an India-specific study of computational cost, deformation-map quality, and cross-city transferability for a **budgeted land subsidence mapping pipeline** targeting Indian cities on standard laptop-class CPU hardware.

---

## 1. Challenge Information

| Field | Value |
|---|---|
| **Project Name** | Dhara-Drishti |
| **Challenge ID** | `EYICPS#50` |
| **Domain** | Sustainability / Urban |
| **Area** | Environment |
| **Problem** | Land Subsidence Mapping |
| **Official Problem Description** | *"Land subsidence is understudied in India and satellite image processing for it is computationally intensive, though potential remains high with new programmes such as NISAR."* |
| **Engineering Opportunity** | *"Create land subsidence maps for Indian cities with a scalable, computationally cheap model."* |

*Note: The official challenge statement does not prescribe a specific satellite, algorithm, programming language, framework, dataset, or judging weights. All technical choices below represent proposed engineering directions rather than official mandates.*

---

## 2. Problem Being Addressed

Satellite interferometric studies have already documented localized urban land subsidence in Indian cities (including Delhi NCR, Kolkata, and Ahmedabad), yet existing studies are largely one-off, expert-run analyses. The practical gap is a **repeatable, computationally measured, laptop-feasible workflow** that can be configured for a new Indian city without specialized GPUs or ad-hoc engineering.

At the same time, transferring global or North American workflows directly to India carries major technical assumptions that must be verified rather than assumed:

- Satellite revisit cadence over India differs from dual-satellite 6-day global assumptions (Sentinel-1 over India must be planned around a nominal 12-day single-satellite cadence with potential gaps).
- Continental pre-registered stacks (such as OPERA DISP-S1) cover North America, not India.
- Bottleneck profiles reported for continental cloud pipelines (such as phase unwrapping dominance) are hypotheses until measured locally for city-scale AOIs on CPU laptops.

---

## 3. Proposed Solution (`D3 — Budgeted Pipeline`)

Dhara-Drishti adopts **D3 — Budgeted Land Subsidence Mapping Pipeline** as its confirmed primary direction (`CONFIRMED`).

Rather than claiming to invent a new InSAR estimator or skipping directly to heuristic shortcuts, the project follows a disciplined sequence:

1. **Conventional Baseline First (`B0`):** Build and profile a reproducible, full-stack baseline workflow for one evidence-selected pilot city, recording stage-by-stage wall-clock time, CPU usage, peak memory, and storage.
2. **Bottleneck Diagnosis:** Identify where compute and memory actually dominate before changing any algorithmic parameters.
3. **Controlled Budget Sweeps:** Evaluate explicit cost levers (such as temporal network geometry/density, spatial multilooking/posting, coherence-based masking, burst/AOI cropping, and scatterer mode) inside one shared configurable pipeline against a pre-registered quality gate.
4. **Cross-City Transfer Evaluation:** Apply configurations tuned on the pilot city to additional study cities via configuration changes only, reporting computational cost alongside output-quality changes separately for every city.

Computational savings will **never** be reported without the corresponding output-quality delta, and negative results (if no lever passes the quality gate) will be documented transparently.

---

## 4. Initial Target Cities

1. **Delhi NCR**
2. **Kolkata**
3. **Ahmedabad**

These three cities span contrasting urban, alluvial/deltaic, and semi-arid settings. The architecture is designed to support additional Indian cities through configuration rather than code modifications. **No pilot city has been finalised yet**, and dataset/reference availability across all three remains `UNDER EVALUATION`.

---

## 5. Planned Capabilities (`PROPOSED` — Not Yet Implemented)

- Configuration-driven city definitions (AOI geometry, track parameters, study period, processing levers).
- Reproducible conventional baseline runner (`B0`) with stage-level CPU, memory, and disk telemetry.
- Controlled cost-versus-quality experiment harness enforcing pre-registered quality gates.
- Geocoded line-of-sight (LOS) deformation-rate maps (targeting mm/yr where supported) paired with uncertainty and quality/coherence masks.
- Independent validation checks (stable-region residuals, published hotspot cross-checks, ascending/descending consistency where available, and optional CGWB groundwater context).
- Cross-city transferability reporting (leave-one-city-out evaluation).

*(All listed capabilities are `PROPOSED` or `UNDER EVALUATION`; none are `IMPLEMENTED`.)*

---

## 6. High-Level Architecture Overview (`PROPOSED`)

```mermaid
flowchart LR
    CFG["ARC-01: Config & Budget Control"] --> ORCH["ARC-07: Pipeline & Sweep Orchestrator"]
    ACQ["ARC-02: Data Acquisition Gateway"] --> PREP["ARC-03: Prep & Co-registration"]
    PREP --> IFG["ARC-04: Network & Coherence"]
    IFG --> UNW["ARC-05: Filtering & Unwrapping"]
    UNW --> INV["ARC-06: Time-Series & Deformation"]
    INV --> MAP["ARC-08: Map & Mask Generator"]
    INV --> EVAL["ARC-09: Validation & Quality Gate"]
    ORCH --> ACQ
    ORCH --> PREP
    ORCH --> IFG
    ORCH --> UNW
    ORCH --> INV
    ORCH --> EVAL
    TEL["ARC-10: Telemetry, Profiling & Provenance"] --- ORCH
    TEL --- EVAL
```

For full component specifications, candidate InSAR stages, and data flows, see [System Architecture](docs/DOC02_SYSTEM_ARCHITECTURE.md).

---

## 7. Technology Stack

**Status:** `UNDER EVALUATION`

No programming language dependencies, InSAR libraries, or data providers have been finalised yet. Candidate components currently under evaluation include:

- **Primary Candidate Earth Observation:** ESA Copernicus Sentinel-1 IW SLC (candidate direction, not an official mandate); NASA-ISRO NISAR L2 GUNW (`OPTIONAL` cross-check candidate); HyP3 / COMET LiCSAR (`UNDER EVALUATION` as sanity checks or fallback).
- **Candidate Processing Ecosystem:** Python-based open-source geospatial and InSAR tooling (e.g., ISCE2/ISCE3, Dolphin, MintPy, SNAPHU/tophu/spurt, GMTSAR, ESA SNAP, PyRate — subject to laptop CPU compatibility and software license review during Phase 2).
- **Primary Compute Target:** Laptop-first, CPU-only execution (`CONFIRMED`). No dedicated GPU is required; cloud VMs are optional and strictly contingent on profiling evidence.

---

## 8. Repository Structure

```text
Dhara-Drishti/
├── .gitignore
├── README.md
├── AGENTS.md
├── CONTRIBUTING.md
└── docs/
    ├── DOC01_PROJECT_DEFINITION.md
    ├── DOC02_SYSTEM_ARCHITECTURE.md
    ├── DOC03_MODULE_BREAKDOWN.md
    ├── DOC04_IMPLEMENTATION_PLAN.md
    ├── DATA_AND_RESEARCH.md
    ├── EVALUATION_PROTOCOL.md
    ├── TEAM_AND_TASKS.md
    ├── PROJECT_STATUS.md
    └── DECISION_LOG.md
```

*Note: Implementation directories (`src/`, `configs/`, `tests/`, `scripts/`) are defined as proposed layouts in [Module Breakdown](docs/DOC03_MODULE_BREAKDOWN.md) and do not exist yet.*

---

## 9. Documentation Index

| Document | Purpose |
|---|---|
| [Project Definition](docs/DOC01_PROJECT_DEFINITION.md) | Official problem boundary, objectives, scope, constraints, and success criteria |
| [System Architecture](docs/DOC02_SYSTEM_ARCHITECTURE.md) | End-to-end proposed architecture (`ARC-01`–`ARC-10`), data flows, and failure modes |
| [Module Breakdown](docs/DOC03_MODULE_BREAKDOWN.md) | Practical software modules (`MOD-01`–`MOD-09`), interfaces, and traceability matrices |
| [Implementation Plan](docs/DOC04_IMPLEMENTATION_PLAN.md) | Dependency-based roadmap (`PH-01`–`PH-10`) starting with baseline before optimisation |
| [Data and Research](docs/DATA_AND_RESEARCH.md) | Evidence-tagged catalog of missions, products, validation data, licenses, and city feasibility |
| [Evaluation Protocol](docs/EVALUATION_PROTOCOL.md) | Cost/quality metrics, statistical validity rules, quality gates, and reporting templates |
| [Team and Tasks](docs/TEAM_AND_TASKS.md) | Workstreams and collaboration structure (individual assignments `TBD`) |
| [Project Status](docs/PROJECT_STATUS.md) | Current phase, completed milestones, blockers, and immediate next actions |
| [Decision Log](docs/DECISION_LOG.md) | Ledger of confirmed, proposed, and under-evaluation decisions (`DEC-01`+) |
| [Agent Instructions](AGENTS.md) | Rules and boundaries for AI coding assistants working in this repository |
| [Contributing Guide](CONTRIBUTING.md) | Branching, commits, testing, PR checks, and large-file rules for the team |

---

## 10. Setup Instructions

**Status:** Pending (`IMPLEMENTED` = No)

Implementation has not started yet, and there is no runnable codebase, package manifest, or execution CLI at this stage. Environment setup instructions will be added during **Phase 1 (`PH-01`: Repository and Environment Setup)** once the candidate processing stack is evaluated and pinned in **Phase 2 (`PH-02`)**.

---

## 11. Team Members

- Yash Mishra — Role `TBD`
- Sohan — Role `TBD`
- Saksham — Role `TBD`
- Shivani — Role `TBD`

All module ownership and workstream assignments remain `TBD` pending completion of dataset research and architecture validation. See [Team and Tasks](docs/TEAM_AND_TASKS.md).

---

## 12. Current Project Status

- **Current Phase:** Foundation documentation complete (`PH-01` environment setup and `PH-02` dataset verification pending).
- **Coding Status:** Not started; zero source modules or experimental benchmarks exist yet.
- **Next Major Coding Milestone:** Establish a reproducible conventional baseline (`B0`) for one evidence-selected pilot city before attempting any optimisation.

See [Project Status](docs/PROJECT_STATUS.md) for full details.

---

## 13. Future Development Direction

Once the conventional baseline (`PH-04`) is profiled (`PH-05`) and bottlenecks are diagnosed (`PH-06`), the project will evaluate controlled cost levers (`PH-07`), test transferability across Delhi NCR, Kolkata, and Ahmedabad (`PH-08`), and—only if core coverage succeeds—consider up to two bounded differentiators: an optional NISAR L-band spatial cross-check (`X1`) and a CGWB groundwater overlay (`X2`).
