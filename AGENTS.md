# AGENTS.md — Repository Instructions for Coding Agents

**Project:** Dhara-Drishti (`EYICPS#50` — Land Subsidence Mapping)  
**Document Version:** 0.1 | **Status:** `CONFIRMED` | **Last Updated:** 2026-12-06

This file defines mandatory operating rules for AI coding assistants (GitHub Copilot, Antigravity, or other automated agents) contributing to **Dhara-Drishti**.

---

## 1. Project Context and Challenge Boundaries

- **Challenge ID:** `EYICPS#50` | **Domain:** Sustainability / Urban | **Area:** Environment.
- **Official Problem Statement:** *"Land subsidence is understudied in India and satellite image processing for it is computationally intensive, though potential remains high with new programmes such as NISAR."*
- **Engineering Opportunity:** *"Create land subsidence maps for Indian cities with a scalable, computationally cheap model."*
- **Primary Project Direction (`CONFIRMED`):** **D3 — Budgeted Land Subsidence Mapping Pipeline**: an India-specific study of computational cost, deformation-map quality, and cross-city transferability using one shared configurable pipeline.
- **Distinguish Authorities:** Never present our proposed engineering approach (e.g., Sentinel-1 InSAR, specific Python packages, D3 levers) as official challenge requirements.

---

## 2. Confirmed Project Decisions (`CONFIRMED`)

Agents MUST respect all confirmed decisions tracked in [DECISION_LOG.md](docs/DECISION_LOG.md):

1. `DEC-01`: D3 Budgeted Pipeline is the primary project direction.
2. `DEC-02`: Initial target cities are **Delhi NCR**, **Kolkata**, and **Ahmedabad** (architecture extensible via config).
3. `DEC-03`: **Laptop-first, CPU-based execution** is the primary computational target.
4. `DEC-04`: Dedicated GPU is **not** required.
5. `DEC-05`: **NISAR is optional**, not a mandatory dependency.
6. `DEC-06`: Sentinel-1/InSAR is a candidate technical direction, not an official challenge requirement.
7. `DEC-07`: A **conventional baseline (`B0`) must precede any optimisation**.
8. `DEC-08` *(Superseded by `DEC-17`)*: Primary workstreams are allocated across the four-member team (`Yash Mishra`: `WS-B`, `Sohan`: `WS-A`, `Saksham`: `WS-C`, `Shivani`: `WS-D`); PR reviewers and secondary support remain **`TBD`**.

---

## 3. Mandatory Reading Before Implementation

Before creating or editing code for any module, read the authoritative design documents:

- Scope and constraints: [DOC01_PROJECT_DEFINITION.md](docs/DOC01_PROJECT_DEFINITION.md)
- Component design & data flows (`ARC-01`–`ARC-10`): [DOC02_SYSTEM_ARCHITECTURE.md](docs/DOC02_SYSTEM_ARCHITECTURE.md)
- Module boundaries & proposed interfaces (`MOD-01`–`MOD-09`): [DOC03_MODULE_BREAKDOWN.md](docs/DOC03_MODULE_BREAKDOWN.md)
- Dependency-ordered phases (`PH-01`–`PH-10`): [DOC04_IMPLEMENTATION_PLAN.md](docs/DOC04_IMPLEMENTATION_PLAN.md)
- Verified sources & constraints: [DATA_AND_RESEARCH.md](docs/DATA_AND_RESEARCH.md)
- Measurement rules & quality gates: [EVALUATION_PROTOCOL.md](docs/EVALUATION_PROTOCOL.md)
- Decision state: [DECISION_LOG.md](docs/DECISION_LOG.md)

---

## 4. Critical Rules for Coding Agents

1. **Do not invent datasets, results, benchmarks, citations, URLs, or experimental findings.**
2. **Do not claim an optimisation works without measured benchmark evidence.** Never report computational savings without the paired change in output quality.
3. **Do not introduce GPU-only dependencies.** Any CUDA/GPU acceleration (e.g., GPU-only JAX/CuPy paths) may only exist as an optional non-default extra, never as a hard requirement.
4. **Do not make cloud execution mandatory.** All core pipelines must support local CPU execution; external cloud services (HyP3, CDSE openEO, single VM fallback) require explicit configuration and cost accounting.
5. **Do not modify unrelated modules unnecessarily.** Respect module interfaces and boundaries defined in `DOC03_MODULE_BREAKDOWN.md`.
6. **Preserve reproducibility.** Every pipeline run must capture configuration parameters, software versions, hardware environment, random seeds (if any), and input manifests.
7. **Update relevant documentation when implementation decisions change.** Keep `DECISION_LOG.md`, `PROJECT_STATUS.md`, `DOC03_MODULE_BREAKDOWN.md`, and `DATA_AND_RESEARCH.md` synchronized with code.
8. **Read the relevant module documentation before implementing a module.**
9. **Prefer simple, maintainable, beginner-readable code over unnecessary abstraction.** Avoid deep inheritance hierarchies, metaprogramming, or speculative plugin frameworks.
10. **Treat unresolved technical decisions as unresolved.** Do not silently pick a processing toolchain, pilot city, or quality-gate numerical threshold inside code without an explicit decision update.
11. **Do not silently change confirmed project decisions.** Propose changes via `DECISION_LOG.md` first.
12. **Do not assign unapproved reviewers or alter confirmed workstream ownership without approval.** Keep unassigned reviewer and secondary-support fields `TBD`.

---

## 5. Coding Principles and Module Boundaries

- **Single Shared Pipeline Principle:** Never fork separate codebases for "baseline" (`B0`) vs. "optimised" runs. Both must execute through `MOD-07` (Pipeline Runner & Budget Experiment Orchestrator) using different parameter configurations so comparisons stay valid.
- **Configuration Over Hardcoding:** Never hardcode city names, bounding boxes, relative orbit numbers, date ranges, or local filesystem paths in processing code. Pass all study-area and lever settings through validated config objects (`MOD-01`).
- **Acyclic Dependency Graph:** Follow the `MOD-01`–`MOD-09` dependency hierarchy in [DOC03_MODULE_BREAKDOWN.md](docs/DOC03_MODULE_BREAKDOWN.md). Processing modules (`MOD-03`–`MOD-06`) must not import `MOD-08` (Evaluation) or `MOD-09` (Mapping).
- **Naming Conventions:**
  - Python packages/modules: `snake_case` matching `DOC03_MODULE_BREAKDOWN.md`.
  - Functions/variables: `snake_case`; classes: `PascalCase`; constants: `UPPER_SNAKE_CASE`.
  - Configuration files: lowercase `<city>_<experiment_id>.yaml` (or `.json`).
  - Stable document identifiers (`ARC-XX`, `MOD-XX`, `PH-XX`, `DEC-XX`, `DEL-XX`) must never be reused for different entities.

---

## 6. Error Handling, Logging, and Performance Expectations

- **Fail Loudly and Early:** Validate city configurations, file paths, coordinate reference systems, and tool availability before starting long-running SAR steps. Never silently swallow exceptions or return zero-filled rasters on failure.
- **Structured Logging (`MOD-02`):** Emit machine-parseable logs with timestamps, module ID, stage name, run ID, and config hash. Never rely solely on ad-hoc `print()` statements in pipeline modules.
- **Stage Profiling Separation:** Always measure wall-clock time, CPU time, peak resident set size (RSS), and disk usage per stage. **Always separate data download time from local compute time**, and record cold-cache vs. warm-cache runs explicitly.
- **Memory Discipline:** Design array operations and raster I/O to stream or chunk where possible so laptop RAM is respected; do not load entire multi-year SLC stacks into dense in-memory arrays unnecessarily.

---

## 7. Testing Expectations

- Write unit tests for all pure-Python logic (config validation, pair-network construction, metric calculation, quality-gate rules, cost ledger formatting) using deterministic synthetic fixtures.
- Mock or isolate external CLI wrappers (`ISCE2`, `MintPy`, `Dolphin`, `SNAPHU`, etc.) for fast unit tests, and keep small real/synthetic end-to-end smoke tests separate from heavyweight city benchmarks.
- Never relax assertions, skip failing tests silently, or substitute synthetic metrics as real benchmark evidence.

---

## 8. Geospatial and Data-Handling Integrity

- **Never commit raw satellite data or large outputs** (`.SAFE`, `.zip`, `.h5`, `.nc`, `.tif`, `.slc`, `.unw`) or credentials (`.netrc`, `.env`, API tokens) to git. Ensure `.gitignore` covers them.
- **Use Technically Accurate Terminology in Code, Comments, and Outputs:**
  - Never label `GRD` imagery as usable for interferometric phase processing (`SLC` required).
  - Never label raw interferograms (`wrapped`/`unwrapped` phase) as deformation velocity maps.
  - Label deformation outputs explicitly as **Line-of-Sight (LOS)** unless validated ascending + descending decomposition supports a vertical estimate.
  - Never equate **interferometric coherence** with **deformation accuracy**.
  - Never label agreement with baseline `B0` as ground-truth accuracy.
- **License Awareness:** Check third-party tool licenses before introducing hard dependencies (e.g., verify constraints on tools like SNAPHU before bundling or assuming permissive commercial redistribution).

---

## 9. Documentation Maintenance Checklist

Whenever an agent implements or modifies code:

1. Update `Status` labels (`PROPOSED` -> `IMPLEMENTED`, `TO VERIFY` -> `VERIFIED`) only when backed by actual files or tool outputs.
2. Record any resolved tool, city, or threshold decision in [DECISION_LOG.md](docs/DECISION_LOG.md).
3. Update [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) with completed tasks and new blockers.
4. Keep `README.md` setup and usage instructions strictly aligned with what is actually runnable.
