# Contributing to Dhara-Drishti

**Project:** Dhara-Drishti (`EYICPS#50` — Land Subsidence Mapping)  
**Document Version:** 0.1 | **Status:** `CONFIRMED` | **Last Updated:** 2026-12-06

This guide defines a lightweight, practical workflow for our four-member student team (Yash Mishra, Sohan, Saksham, and Shivani). Primary workstream ownership (`WS-A`–`WS-D`) is defined in [TEAM_AND_TASKS.md](docs/TEAM_AND_TASKS.md) (`DEC-17`), while PR reviewer pairings and secondary support remain `TBD`.

---

## 1. Repository Contribution Workflow

1. **Sync `main`:** Pull the latest changes before starting any task.
2. **Pick an assigned or agreed task within your workstream:** Check [TEAM_AND_TASKS.md](docs/TEAM_AND_TASKS.md), [PROJECT_STATUS.md](docs/PROJECT_STATUS.md), and [DOC04_IMPLEMENTATION_PLAN.md](docs/DOC04_IMPLEMENTATION_PLAN.md) so work follows phase dependencies (especially completing the conventional baseline before optimisation).
3. **Create a focused branch** from `main`.
4. **Keep changes scoped:** Work inside the relevant module boundary from [DOC03_MODULE_BREAKDOWN.md](docs/DOC03_MODULE_BREAKDOWN.md).
5. **Run tests & checks locally** on CPU before opening a Pull Request (PR).
6. **Update documentation** alongside code, data findings, or decisions.
7. **Open a PR** for peer review by at least one teammate.

---

## 2. Branch Naming Conventions

Use short, descriptive lowercase branch names with hyphens:

- `docs/<topic>` — Documentation updates (e.g., `docs/city-feasibility-notes`)
- `feat/<module-id>-<short-name>` — New module or feature work (e.g., `feat/mod01-config-schema`)
- `exp/<city>-<lever>` — Controlled baseline or optimisation experiment configs/scripts (e.g., `exp/pilot-network-sparsity`)
- `fix/<short-description>` — Bug fixes (e.g., `fix/unwrapper-mask-nodata`)
- `test/<scope>` — Test additions or fixtures (e.g., `test/eval-metrics-synthetic`)

---

## 3. Commit Message Conventions

Use clear, imperative commit messages in `type(scope): summary` format:

- `docs(data): add Sentinel-1 acquisition gap check for Ahmedabad`
- `feat(mod02): implement stage wall-clock and peak-RSS profiler`
- `fix(mod05): handle empty valid-pixel mask before unwrapping`
- `test(mod08): add synthetic spatial-agreement metric tests`
- `chore(env): pin baseline CPU dependencies`

Keep each commit logically self-contained.

---

## 4. Code Formatting and Style Expectations

- **Readability first:** Write clean, well-structured Python that any teammate can debug without guessing hidden magic.
- **Functions and docstrings:** Keep functions focused with shallow nesting and explicit early returns; include concise docstrings for public classes, functions, and modules explaining inputs, outputs, and units (e.g., `mm/yr` LOS vs `radians`).
- **Consistency:** Follow PEP 8 formatting (`4`-space indentation, descriptive variable names, type hints on module interfaces). Automated formatter/linter choices (e.g., `ruff`) will be finalized in Phase 1 (`PH-01`).
- **No GPU lock-in:** Do not merge changes that require a dedicated GPU or commercial cloud account to run or test core code.

---

## 5. Testing Requirements

Once coding starts in `PH-01`–`PH-04`:

- Every module PR must include unit tests covering normal behavior, boundary inputs, and explicit error handling (using lightweight synthetic fixtures rather than multi-GB real SAR granules).
- Never merge changes with failing or skipped tests unless the skip is explicitly documented and justified.
- For any PR claiming a computational improvement (runtime, memory, or storage), **you must attach paired output-quality metrics** from the exact same hardware and study window per [EVALUATION_PROTOCOL.md](docs/EVALUATION_PROTOCOL.md).

---

## 6. Pull Request Expectations

Before requesting review, confirm your PR includes:

- [ ] Clear summary of *what* changed and *why* (linking the relevant `PH-XX` / `MOD-XX` / `ARC-XX` ID).
- [ ] Confirmation that all tests pass on standard CPU hardware.
- [ ] Zero raw satellite files, credentials, or multi-MB binary outputs committed.
- [ ] Any pipeline performance change accompanied by its corresponding output-quality impact.
- [ ] Documentation updates if interfaces, verified datasets, or project decisions changed.

**Review Rule:** At least one teammate (`Reviewer: TBD`) must review and approve before merging into `main`. Keep reviews constructive, focusing on correctness, geophysical validity, reproducibility, and simplicity.

---

## 7. Documentation Update Requirements

Treat documentation as a first-class engineering artifact:

| Change Type | Required Documentation Update |
|---|---|
| Verified dataset, API limit, or literature finding | Update [DATA_AND_RESEARCH.md](docs/DATA_AND_RESEARCH.md) with source URL, access date, and status |
| Module interface or dependency change | Update [DOC03_MODULE_BREAKDOWN.md](docs/DOC03_MODULE_BREAKDOWN.md) (and [DOC02_SYSTEM_ARCHITECTURE.md](docs/DOC02_SYSTEM_ARCHITECTURE.md) if architectural) |
| Toolchain, pilot city, or threshold choice | Add a new entry in [DECISION_LOG.md](docs/DECISION_LOG.md) |
| Completed phase task or newly discovered blocker | Update [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) |
| New runnable commands or dependencies | Update setup instructions in [README.md](README.md) |

---

## 8. Dataset and Large-File Handling Rules

- **Never commit satellite imagery or large derivatives** (`*.SAFE`, `*.zip`, `*.h5`, `*.nc`, `*.tif`, `*.slc`, `*.unw`, `data/`, `outputs/`). Check `git status` carefully before committing; `.gitignore` is configured as a safeguard, not a substitute for care.
- **Never commit secrets:** Keep Earthdata Login credentials, `.netrc`, CDSE tokens, or cloud keys outside the repository.
- **Track provenance, not blobs:** Store lightweight text manifests (scene IDs, acquisition dates, track/orbit IDs, checksums, AOI polygons) in versioned configs/metadata rather than raw binaries.
- **Clean up scratch caches carefully:** Document disk-footprint measurements before clearing large intermediate unwrapped/interferogram scratch directories.

---

## 9. Collaboration Expectations

- **One shared framework:** Everyone contributes to the same configurable pipeline rather than building separate personal prototypes (`D1`/`D2`/`D3` splits).
- **Honest reporting:** Negative results (e.g., an optimisation lever violating the quality gate or failing on a deltaic city) are valid research findings and must be documented openly rather than hidden.
- **Clear handoffs:** Whenever finishing a task that blocks another teammate's phase, post the exact input/output paths, schema version, and verification notes in [PROJECT_STATUS.md](docs/PROJECT_STATUS.md).
