# Project Status

**PROD-07 · conversational assistance** — [Implementation and evaluation](ASSISTANCE_AND_REPORTS.md) covers bilingual follow-ups, local coordinate and selection tools, source-linked answers, streaming, retries and constrained optional model composition. Local checks passed the 202-case regression set after corrections. Live provider acceptance and a production rollout remain separate.

**24 December 2026 · release verification** — [PR #66](https://github.com/YashMishra9/Dhara--Drishti/pull/66) fixed interrupted job publication and worker exit reconciliation. [Hosted acceptance and evidence packaging](HOSTED_ACCEPTANCE.md) separates the isolated ARM64 rehearsal, synthetic worker checks and published three-city product checks from outstanding infrastructure authorization, the WS-B radar fixture and independent scientific review.

**Project:** Dhara-Drishti (`EYICPS#50` — Land Subsidence Mapping)  
**Document Version:** 1.1 | **Current Phase:** `COMPLETE` — `PH-01`–`PH-10` Complete; All 3 Target Cities (`Delhi NCR`, `Ahmedabad`, `Kolkata`) Published & Registered in `PROD-05` (`city_releases.json`) | **Last Updated:** 2026-12-23

**Release candidate · isolated verification** — [Checklist and three-city demonstration](RELEASE_ACCEPTANCE.md). [PR #65](https://github.com/YashMishra9/Dhara--Drishti/pull/65) adds request limits, measurement validation, digest-based display caching and repeatable ARM64 staging checks. The [ARM64 rehearsal](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991353) and [restore and rollback](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991236) ran on disposable hosts. Permanent hosting and satellite-mode acceptance remain open.

**PROD-05 · multi-city integration** — [Release workflow](PROD05_MULTICITY.md) connects verified city manifests to the existing API, map, historical controls, reports and Ask Dhara. **All three target cities are published.** [Delhi metadata](../frontend/src/data/verified/delhi_b0_raster_meta.json) and [PH-08 registration](../frontend/src/data/verified/city_releases.json) support the [`DEL-06` 3-city report](evidence/ph08/DEL06_3CITY_TRANSFER_REPORT.md). `DEC-24` and `DEC-25` were confirmed on 2026-12-23 under solo-maintainer sign-off.
- **Delhi NCR (`ph04-b0-delhi-v1`, `61` ep / `230` pairs, `EPSG:32643`):** `934,462` px, `B1 = PASS`, `B2 = r+0.9748`, `Grade B` (multi-proxy; zero 2021–2022 GNSS).
- **Ahmedabad (`ph08-b0-ahmedabad-v1`, `58` ep / `206` pairs, `EPSG:32643`, Track `34D` IW3):** `380,866` valid px (`10.8%`), `46` sparse tiles, `grid.json` (`3,095` cells), `LOS` `-77.11..+53.13 mm/yr` (median `+0.96`), `σ_stable = 6.526 mm/yr`, `34,038.2 s` (`9.46 h`, `SNAPHU` `70.47%`), `5.53 GB` peak RSS, `INT-2 = PASSED`, `B1 = FAIL` (`SW Edge` peak `-54.29` vs `52.5` bound), `X2` CGWB `n=2` sign-consistent, **`Grade C`**.
- **Kolkata (`ph08-b0-kolkata-v1`, `61` ep / `228` pairs, `EPSG:32645`, Track `12A` IW2):** `364,997` valid px (`9.38%`), `35` sparse tiles, `grid.json` (`2,522` cells), `LOS` `p5 -13.76` / median `-4.23` / `p95 +1.01 mm/yr` (`peak -60.44`), `σ_stable = 3.866 mm/yr`, `46,719.8 s` reconciled (`12.98 h`, `SNAPHU` `43.85%`; raw `MOD-02` ledger `23,163.1 s`), `5.20 GB` peak RSS, `88.16 GB` peak scratch, `INT-2 = PASSED`, `B1 = FAIL` (mean `-4.40` / median `-3.92` inside `Thakur 2026` `[-5.5, -2.8]`; peak `-55.79` vs `54.0` bound), **sign-aligned `B2` COMET-LiCSAR `012A`: `r = +0.8175`, `ρ = +0.8123`, `RMSE = 2.195 mm/yr` across `919` `500 m` blocks**, `X2` CGWB `n=4` (`r=+0.9659`), **`Grade C`**, plus **`394 KB` 3-epoch `PROD-06` SLC crop** archived.

---

**PROD-05 · [local real-product acceptance](PROD05_MULTICITY.md#published-product-acceptance)** — All 19 release checksum entries verified. Browser, API, report and native raster comparisons passed for each city. No independent WS-C approval is implied.

**PROD-06 · satellite mode blocked** — [Kolkata input handoff](PROCESSING_ACCEPTANCE.md#kolkata-crop-handoff) requires actual complex chips, corresponding radar geometry and a POSIX scientific host. The receipt alone cannot run.

**PROD-06 · local synthetic execution verified** — [Processing acceptance](PROCESSING_ACCEPTANCE.md) records an authorised MOD-07 run, checkpoint recovery and an isolated FastAPI restart with eight unchanged browser receipts. Public hosting remains read-only. No new satellite or city result is claimed.

**PROD-03 · native map display** — [Rendering checks and matched views](frontend/map-clarity/README.md) cover the Delhi B0 mask, grid alignment, labels, hotspot outlines and zoom behaviour. No change to the scientific catalogue, native measurements or quality gates.

## 1. Project Overview

**PROD-07 / PROD-08** — [Ask Dhara and scientific exports](ASSISTANCE_AND_REPORTS.md) now share the active map measurement and distinguish regional X1/X2 context from native Delhi observations. Standalone and local report checks passed. No external model verification or production API deployment is claimed. Ahmedabad burst staging reported on [issue #1](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7866125408) does not establish a released full B0 product.


**PROD-04 · isolated acceptance passed, hosted integration pending** — [PR #56](https://github.com/YashMishra9/Dhara--Drishti/pull/56) retains the file-backed scientific catalogue and uses a spatially indexed PostGIS audit table plus a persistent jobs volume. The [ARM64 drill](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129464) verified native point, polygon export, masked data, protected dry runs and outage behaviour on a production Next build. Standalone operation remains available without an API origin.

**PROD-09 · partial** — The same isolated deployment validated Caddy TLS, readiness failure detection, restart persistence, database and registry backup/restore. A separate [rollback drill](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129466) served the previous image against the restored database. Permanent hosting, DNS, Vercel Preview wiring, production authorization, off-host recovery and live alert delivery remain outstanding. See the [operator runbook](../ops/README.md). No production resources were changed.

**Frontend · PROD-03 & Full-Stack Roadmap Delivery** — [PR #53](https://github.com/YashMishra9/Dhara--Drishti/pull/53) added [native Delhi B0 analysis](PROD03_MAPPING.md), dated block comparisons, overlay inspection and shareable map views. Subsequent milestones delivered cross-platform LF deliverables parity ([`tests/test_deliverables_integrity.py`](../tests/test_deliverables_integrity.py)), full frontend CI, the optional FastAPI data & token-gated `MOD-07` processing API ([`src/dhara_drishti/api/`](../src/dhara_drishti/api/)) with deterministic `application/pdf` briefs + optional PostGIS/Redis storage adapters (`[db]` extra & `docker-compose.yml` `db` profile), the [`/processing`](../frontend/src/app/processing/page.tsx), [`/compare`](../frontend/src/app/compare/page.tsx), and [`/settings`](../frontend/src/app/settings/page.tsx) views, chart `<details>` text alternatives, Home `/` quick search + Explore Map CTA, bilingual English/Hindi cited Ask Dhara replies, client-side PDF selection briefs, `REC-3.6` opt-in scratch pruning (`scripts/prune_scratch.py`), `REC-5.3`/`REC-5.4` proposal blueprints (`configs/proposals/{jharia,sikkim}/`), `REC-6.2` OSM rail/metro proximity & Open-Meteo `2021–2022` hydromet screening overlays (`MOD-09` `proximity.py`, `/deformation`, `/data`), `REC-6.1` real Delhi `X1` NISAR L-band `GUNW` cross-check (`docs/evidence/ph09/x1_nisar_delhi_crosscheck.json`, `100.0%` overlap, `r=-0.0155`, CF `NETCDF:` CRS fix in `overlays.py`), `REC-6.3` [`COMPREHENSION_PROTOCOL.md`](COMPREHENSION_PROTOCOL.md) (`2014–2020` vs `2021–2022` Dwarka reversal comparison + 5-question brief comprehension kit), and [DEPLOYMENT_AND_API.md](DEPLOYMENT_AND_API.md). Verified 934,462 valid pixels and reproduced 24 negative / 25 positive clusters with locked gates and scientific baselines invariant. Ahmedabad and Kolkata remain context-only (`full B0` deferred); `dhara-drishti-taupe.vercel.app` sits behind Vercel SSO (`HTTP 200` SSO gate).

| Field | Current State |
|---|---|
| **Challenge ID** | `EYICPS#50` (Sustainability / Urban — Environment) |
| **Primary Direction** | `D3` — Budgeted Land Subsidence Mapping Pipeline (`CONFIRMED`) |
| **Initial Target Cities** | Delhi NCR (`CONFIRMED` Pilot, `DEC-10` / `DEC-19`), Kolkata, Ahmedabad (`CONFIRMED` target list) |
| **Provisional Stack** | `asf_search` + `burst2safe` -> `ISCE2 topsStack` + `SNAPHU` (`tophu` verified fallback) -> `MintPy` (`CONFIRMED` `DEC-09`; `GMTSAR` / `HyP3` / `LiCSAR` fallbacks) |
| **Team Members** | Yash Mishra (`WS-B`), Sohan (`WS-A`), Saksham (`WS-C`), Shivani (`WS-D`); primary PR pairings + `DEC-18` temporary `WS-C` backup reviewers recorded |
| **Repo & Env Setup (`PH-01`)** | **Complete** (closed `2026-12-10` under `M1` / `DEC-18`; Windows, WSL2, and Ubuntu CI verified) |
| **Experimental Results** | **`PH-07` Closed (`0/9` D3 Pass) & `B2` Grade `B`:** Delhi `B0` (`934,462` px, `-87.26 mm/yr`, `27,697.4 s`), `B1` (`PASS`), `B2` COMET-LiCSAR (`r=0.9748`, `RMSE=2.551 mm/yr`, `526` blocks -> **Grade B multi-proxy**, still zero 2021–2022 GNSS); `D3-001`–`007` + `D3-009` (`tophu_icu`) `FAIL` locked gate, `D3-008` `0.0%` mask collapse; `B0` scaling $T \propto N^{0.7654}$ |

---

## 2. Current Development Phase

- **Phase Convention (`DOC04` aligned):**
  - **Documentation Foundation (`Complete`):** Core architecture, module contracts, evaluation protocol, research comparison, and unresolved-items audit completed.
  - **`PH-01`–`PH-06` (`Complete`, `M1`–`M6`):** CPU environment (`M1`), stack smoke/CGWB/GNSS audits (`M2`), 61-epoch Delhi staging (`M3`), 230-pair `B0` execution (`M4`), `B1`/`sigma_stable` evaluation (`M5`), and `SNAPHU` bottleneck diagnosis + `DEC-12` gate lock (`M6`) completed.
  - **`PH-07` (`Complete`, [Acceptance](PH07_ACCEPTANCE.md)):** All 9 Delhi NCR `D3` experiments evaluated (`D3-001`–`D3-007` + `D3-009` `tophu_icu` `FAIL` locked gate; `D3-008` verified `0.0%` `.conncomp` overlap in first 10 pairs -> `FAIL`), 4-point `B0` scaling curve compiled (`T ~ N^0.7654`), and evidence archived in [`docs/evidence/ph07/`](evidence/ph07/).
- **`PH-08`–`PH-10` (`Bounded Completion / Release Verified`):** Delhi & Kolkata `B2` COMET-LiCSAR checks, CGWB well-depth audit (`UNR-10`/`REC-3.5`), Ahmedabad 3-epoch Track 34 IW3 config-only screening (`configs/cities/ahmedabad.yaml`), updated `frontend/` deliverables, `INT-4` verification, and cross-platform `pytest` complete. Full 58/61-epoch Ahmedabad/Kolkata ASF SLC downloads remain explicitly deferred due to external Earthdata CDN throttling (`~5–20 KB/s`).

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

- **WS-B / WS-A / WS-C / WS-D (`PH-07`–`PH-10` prep):** Executing Delhi NCR `D3` budget sweeps (`D3-001`–`D3-008` via `scripts/run_sweep.py`) and scaling curve (`N=15/30/45/61` via `scripts/plan_scaling_curve.py` & `scripts/compile_ph07_scaling.py`): `D3-001`–`D3-006` evaluated (`D3-004`, `D3-002`, `D3-005` on Pareto frontier) and `B0-N15` (`5,581.3 s`) / `B0-N30` (`7,183.3 s`) scaling points complete ($T \propto N^{0.7639}$), with `D3-007`, `D3-008`, and `B0-N45` queued next. Multi-city transfer CLI (`scripts/compile_ph08_transfer.py`), `INT-1`–`INT-4` verification (`verify_int4_release.py`, `python -m dhara_drishti.integration`), `X1`/`X2` overlays, Delhi `B0` `MOD-09` bundle (`[499, 1113]` ref recovery), [CGWB well trends](evidence/ph08/cgwb/cgwb_wells_delhi_ncr.json) (`delhi_ncr`, `ahmedabad`, `kolkata`), and the Next.js frontend (`frontend/`) are on `main`; Ahmedabad (`3/58` test SAFEs, `59` orbits, DEM) and Kolkata (`61` orbits, DEM) await post-`PH-07` SAR screening (`reference_latlon`) and full runs under `DEC-20`.

---

## 6. Pending Tasks (Roadmap Summary)

| Phase | Key Pending Work | Status |
|---|---|---|
| `PH-01 / M1` | CPU environment, package, config and telemetry verified. Shivani's DEL-01 and hardware receipt is supplemented by Saksham's passing native Windows loopback under DEC-18. Closed 2026-12-10. [WS-A](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590776731) ? [WS-B](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7592221877) ? [WS-C](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590565941) | `COMPLETE` |
| `PH-02 / M2` | Three-city catalogs and reference audits, real CPU co-registration and residual QC, SNAPHU/tophu and MintPy handoff verified. DEC-09 confirmed and M2 closed on 2026-12-10. [Technical evidence](PH02_ACCEPTANCE.md) ? [WS-A](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590776731) ? [WS-B](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7592221877) ? [WS-C](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590565941) | `COMPLETE` |
| `PH-03 / M3` | Approved Southwest Delhi pilot, locked AOI/track/window/reference and preregistered gate schema. All 61 staged epochs and 65 auxiliary files verified. The checksum manifest is archived. [PH-03 acceptance](PH03_ACCEPTANCE.md) | `COMPLETE` |
| **`PH-04` (`M4`)** | Completed 61-epoch, 230-pair conventional dense SBAS `B0` run on Delhi NCR (`ISCE2 topsStack` + `SNAPHU` + `MintPy`, PR #33 sign fix verified): `934,462` valid pixels (`24.32%`), `-87.26 mm/yr` peak LOS subsidence, `INT-2 = PASSED` ([PH-04 evidence](evidence/ph04/stage3_summary.json)) | `COMPLETE` |
| `PH-05` (`M5`) | Consolidated 5-stage `B0` telemetry (`27,697.4 s` / `7.69 h` measured compute excl. download, `4.643 GB` peak RSS, `86.88 GB` peak scratch), measured $\sigma_{\text{stable}} = 3.824\text{ mm/yr}$ (`606,050` px), and verified `B1` (`Garg et al., 2022` Kapashera peak `-83.92 mm/yr`, `PASS`) ([PH-05 report](evidence/ph05/ph05_baseline_eval.json)) | `COMPLETE` |
| `PH-06` (`M6`) | Confirmed **`filtering_unwrapping` (`SNAPHU`, `47.58%` of measured compute even with 3 workers on 197 resumed pairs)** as dominant bottleneck -> routed to **`Path A (D3)`**, confirmed `DEC-19` ref point, and locked **`DEC-12`** gate ([quality_gate.yaml](../configs/gates/quality_gate.yaml)) ([PH-06 report](evidence/ph06/ph06_bottleneck_report.json)) | `COMPLETE` |
| `PH-07`–`PH-08` | Execute controlled pilot sweeps (`MOD-07`), scaling curve (`N=15/30/45/61`), `B2` cross-checks, CGWB depth audit & Ahmedabad/Kolkata portability screening | `COMPLETE (Bounded PH-08: 3-ep Ahmedabad + B2 Kolkata; full 58/61-ep ASF deferred)` |
| PH-08 execution handover | [DEC-20 acceptance](PH08_HANDOVER.md) transfers remaining WS-A acquisition/staging and fresh ASF telemetry capture to WS-B (`2026-12-11`); WS-C retains scientific evaluation. | `CONFIRMED` |
| `PH-09`–`PH-10` | Export masked `mm/yr` maps (`MOD-09`), optional `X2` CGWB overlay, `frontend/` deliverables, full CPU `pytest` pass, `INT-4` check & doc audit | `COMPLETE` |

---

## 7. Next Immediate Actions

1. **Completed Closure Milestones (`2026-12-15`):** Archived `PH-07` (`0/9` D3 gate verdicts + `D3-008` collapse + 4-pt scaling) to [`docs/evidence/ph07/`](evidence/ph07/), `B2` COMET-LiCSAR (`Delhi 027A` `r=0.9748`, `Kolkata 012A`) to [`docs/evidence/ph08/b2/`](evidence/ph08/b2/), CGWB depth audit to [`cgwb_well_depth_audit.json`](evidence/ph08/cgwb/cgwb_well_depth_audit.json), and Ahmedabad 3-epoch Track 34 screening (`AMD-REF-01 [23.055, 72.585]`) to [`docs/evidence/ph08/ahmedabad/`](evidence/ph08/ahmedabad/).
2. **Deferred Future Extension:** Re-run full 58-epoch Ahmedabad (`configs/cities/ahmedabad.yaml`) and 61-epoch Kolkata `B0` stacks if higher-bandwidth ASF/CDSE access is provisioned later.

---

## 8. Central Unresolved-Items Register (`PART 8`)

Every remaining open item across all 12 repository documents is consolidated below and classified strictly by how it can be resolved:

- **Category A (`Research` — Resolved Now):** Candidate software capabilities/licensing, official ASF/CDSE/Bhoonidhi/India-WRIS access routes, `burst2safe` compatibility, `HyP3` burst pricing, `LiCSAR` default resolution/`LiCSBAS` license, `PyRate` archived status, UNR `DELH` existence, and published city papers (`Garg et al. 2022`, `Pandit et al. 2025`, `Thakur et al. 2026`) have been resolved in [DATA_AND_RESEARCH.md](DATA_AND_RESEARCH.md).
- **Category B (`Reasoned Recommendation` — `UNR-01`–`UNR-04`):** Provisional stack, pilot city, CPU dev environment, and baseline approach are recommended (`PROPOSED`) pending verification/team approval.
- **Category C (`Team Approval Required` — `UNR-06`–`UNR-07`):** PR reviewer pairings, secondary support, and technical decision confirmations remain strictly `TBD` / `UNDER EVALUATION` (`UNR-05` primary workstream allocation resolved via `DEC-17`).
- **Category D (`Live Queries / Experiments Required` — `UNR-08`–`UNR-17`):** Live data inventories, local CPU installation smoke tests, actual runtimes/memory, bottlenecks, and quality-gate thresholds remain unresolved until executed/measured.

| ID | Item | Category | Why unresolved | Evidence required | Resolution method | Dependency | Status | Target phase |
|---|---|---|---|---|---|---|---|---|
| `UNR-01` | Primary and fallback InSAR stack selection (`DEC-09`) | Technical (Cat. B) | Real CPU co-registration, SNAPHU/tophu comparison and MintPy handoff verified | [PH-02 evidence](PH02_ACCEPTANCE.md) and formal stack approval | Experiment and team decision | PH-04 | Resolved (DEC-09 confirmed) | PH-01 and PH-02 |
| `UNR-02` | First pilot selection (`DEC-10`) | Research and team decision | Southwest Delhi approved and staged with all 61 epochs, uniform 12-day cadence and Grade C GNSS disposition | [PH-03 acceptance](PH03_ACCEPTANCE.md) | Catalog audit, local checksums and team approval | PH-04 | Resolved | PH-03 |
| `UNR-03` | Laptop OS/WSL2 CPU environment | Technical (Cat. B) | Native Windows and WSL2 CPU checks are recorded. DEC-18 accepts the equivalent-host loopback receipt. | PH-01 verification below | Local checks and team sign-off | PH-02 | Resolved (M1 complete) | PH-01 |
| `UNR-04` | Conventional baseline method (`DEC-15`) | Technical | Dense SBAS and SNAPHU fixed in the approved B0 configuration. PH-03 verified the uniform 12-day inventory. | [Baseline config](../configs/experiments/baseline_b0.yaml) | Team approval and catalog audit | PH-04 | Resolved for method selection | PH-03 |
| `UNR-05` | Primary team member workstream & module ownership (`DEC-08` -> `DEC-17`) | Team (`Cat. C`) | Previously deferred pending module planning; resolved by team workstream allocation (`WS-B`: Yash Mishra, `WS-A`: Sohan, `WS-C`: Saksham, `WS-D`: Shivani) | Recorded in `TEAM_AND_TASKS.md` & `DEC-17` | Team decision | All phases | `Resolved` (`DEC-17`) | `PH-02` |
| `UNR-06` | Peer review and backup support | Team (Cat. C) | Primary reviewer pairings and DEC-18 temporary WS-C backup coverage are recorded in [TEAM_AND_TASKS.md](TEAM_AND_TASKS.md). | DEC-17 and DEC-18 | Team decision | PR workflow | Reviewer pairings confirmed. Other secondary support is TBD. | PH-01 and PH-02 |
| `UNR-07` | Observation geometry scope (`DEC-11`: `LOS` vs `asc+desc`) & formal `DEC-12`/`DEC-13`/`DEC-14`/`DEC-16` confirmation | Team (`Cat. C`) | Requires `PH-02` asc/desc overlap stats + explicit team sign-off | Dual-track gap check + team approval in `DECISION_LOG.md` | Research + Team decision | `PH-03`–`PH-04` | `Open` (`UNDER EVALUATION`) | `PH-03` |
| `UNR-08` | Live Sentinel-1 asc/desc track IDs, burst IDs, & 2021–2026 acquisition gaps per city | Research (`Cat. D`) | [Exact ASF/CDSE records and observed gaps](PH02_ACCEPTANCE.md#catalog-results) verified for all three compact audit boxes | Live ASF/CDSE queries with downloadable inventories | Live API query (`Research`) | `PH-03` (`UNR-02`) | `Resolved` for the audit boxes | `PH-02` |
| `UNR-09` | UNR `DELH`/`DELI` active span overlap & search for alternative Kolkata/Ahmedabad GNSS/CORS | Research (`Cat. D`) | Queried live (`2026-12-08`, [WS-C record](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685)): `DELH` spans `2023-09-10`..`2025-09-13` (`14` rows, `0` in `2021–2022`); `DELI` is in California; `DLHI` has `7` rows (`2021-09`); `LIAA` ends `2021-02`; `KOLK` returns `404`; `GAAR`/`GJRT`/`GUJT` are sparse campaign-only | Live `geodesy.unr.edu` `.tenv3` queries & formal `Grade C` disposition for `2021–2022` `B0` | Live catalog check (`Research`) | `PH-05`, `PH-08` (`Grade A` vs `B/C`) | `Resolved` (`Grade C` accepted for `2021–2022` `B0`) | `PH-02` |
| `UNR-10` | CGWB India-WRIS active well counts inside city AOIs & NWDP/Bhoonidhi API/license terms | Research (`Cat. D`) | [CGWB well audit](PH02_ACCEPTANCE.md#reference-and-cgwb-well-density-audit) verified via canonical NWIC NWDP CKAN API (`https://nwdp.nwic.gov.in`, `Other (Open)`, free reproduction w/ attribution; resolves `indiawris.gov.in` missing intermediate CA under `certifi`): `2021–2022` manual counts `10` (`5.08/100 km^2`) Delhi SW, `17` (`6.23/100 km^2`) Kolkata, `3` (`1.18/100 km^2`) Ahmedabad; `2023–2025` 6-hr telemetry `9`/`2`/`2`. ISRO Bhoonidhi S-band API terms remain deferred to optional `PH-09` (`X1`) | Reproducible NWDP CSV audit ([JSON](evidence/ph02/cgwb_well_audit.json), [CSV](evidence/ph02/cgwb_stations_in_boxes.csv)) & Bhoonidhi deferral note (`DEC-14`) | Live portal query (`Research`) | `PH-05`, `PH-09` (`X2` / optional `X1`) | `Resolved` for CGWB/NWDP (`Bhoonidhi` deferred to `PH-09`) | `PH-02` |
| `UNR-11` | COMET-LiCSAR exact active frame IDs & completeness over Delhi NCR, Kolkata, Ahmedabad | Research (`Cat. D`) | [COMET polygons and public epoch listings](PH02_ACCEPTANCE.md#catalog-results) verified. Delhi and Kolkata have full-box frames. Ahmedabad has no intersecting mapped frame. | COMET portal geometry and public archive listings | Live portal query (`Research`) | `PH-05` (`B2` / `D1` fallback) | `Resolved` for the audit boxes | `PH-02` |
| `UNR-12` | CPU toolchain and unwrapping compatibility | Technical (Cat. D) | Real two-epoch SNAPHU/tophu and MintPy handoff verified. DEC-09 records the external-tool license conditions. | [PH-02 acceptance](PH02_ACCEPTANCE.md) | CPU smoke and license review | PH-04 | Resolved for CPU research | PH-02 |
| `UNR-13` | NISAR L2 `GUNW` (post-21 Oct 2026) frame availability over target cities (`X1`) & CDSE `openEO` InSAR support | Research (`Cat. D`) | Live ASF `GUNW` search (`2026-06-01`..`2026-12-08`, [WS-C record](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685)) returned `45` Delhi SW, `21` Kolkata, and `26` Ahmedabad granules (`2026-10-20`..`2026-12-01`). CDSE `openEO` InSAR operator support remains deferred (`D1` / optional `PH-09`) | Live ASF NISAR `GUNW` query; `X1` stays post-core per `DEC-05`/`DEC-14` | Live catalog check (`Research`) | `PH-09` (`X1` optional) | `Resolved` for ASF `GUNW` (`openEO` deferred) | `PH-02` / `PH-09` |
| `UNR-14` | Measured `B0` runtime, peak RSS, storage (`raw/scratch/retained`), & laptop feasibility | Experimental (`Cat. D`) | Complete 5-stage `B0` profile captured (`27,697.4 s` / `7.69 h`, `4.643 GB` peak RSS, `86.88 GB` peak scratch) | [Consolidated B0 telemetry](evidence/ph04/telemetry_consolidated_summary.json) | Experiment (`PH-04`–`PH-05`) | `PH-06` | `Resolved` (`COMPLETE`) | `PH-04`–`PH-05` |
| `UNR-15` | Empirical bottleneck diagnosis (`ARCH-Q3`: does unwrapping dominate city laptop runs?) | Experimental (`Cat. D`) | Confirmed `filtering_unwrapping` (`SNAPHU`, `47.58%` at 3 workers) dominates `B0` -> routed to `Path A (D3)` | [PH-06 bottleneck report](evidence/ph06/ph06_bottleneck_report.json) | Experiment (`PH-05` analysis) | `PH-07` (`D3` sweeps) | `Resolved` (`Path A: D3`) | `PH-06` |
| `UNR-16` | Pre-registered numerical quality-gate thresholds (`DEC-12`: `configs/gates/quality_gate.yaml`) | Experimental (`Cat. D`) | Calibrated from `B0` $\sigma_{\text{stable}} = 3.824\text{ mm/yr}$ and locked via `DEC-12` | [Locked quality_gate.yaml](../configs/gates/quality_gate.yaml) | Experiment + Lock (`DEC-12`) | `PH-07` | `Resolved` (`LOCKED`) | `PH-06` |
| `UNR-17` | Optimal `D3` lever configs, measured cost savings + quality deltas, & multi-city transfer (`PH-07`–`PH-08`) | Experimental (`Cat. D`) | `PH-07` closed (`0/9` D3 shortcuts pass `quality_gate.yaml`; `B0` remains sole passing baseline; `T ~ N^0.7654`); `Delhi/Kolkata B2` + Ahmedabad 3-epoch Track 34 screening verified (`B2` Delhi `r=0.9748`); full 58/61-ep ASF burst downloads deferred by throttled `~5–20 KB/s` link | [PH-07 acceptance](PH07_ACCEPTANCE.md) & [`evidence/ph08/`](evidence/ph08/) | Experiment (`PH-07`–`PH-08`) | `PH-09`–`PH-10` | `Resolved (PH-07 Closed; Bounded PH-08)` | `PH-07`–`PH-08` |

---

## WS-A acceptance audit (2026-12-07)

| Scope | Status | Evidence and remaining acceptance criteria |
|---|---|---|
| `PH-01` | `COMPLETE` | CPU package, lockfile, config, telemetry, hardware inventory and CI verified. DEC-18 accepts the equivalent WS-C loopback result. See M1 verification below. |
| `MOD-01` | `COMPLETE` (minimum viable) | City/run validation, canonical SHA-256, immutable configs, overrides and supported sweep grids verified. DEC-12 thresholds are locked and validated by MOD-08. Conditional backend-specific levers require a WS-A/WS-B contract when selected. [Acceptance](WSA_CONFIG_TELEMETRY_ACCEPTANCE.md) |
| `MOD-02` | `COMPLETE` (minimum viable) | CPU/RSS, runtime, storage tiers, cache provenance, transfer/assembly instrumentation and telemetry outputs verified. PR #35 + PR #42 ([`stage_metrics.json`](evidence/ph04/stage_metrics.json), `78,001.35 s` non-detail CPU) archive the B0 ledger, and live authenticated 3-epoch Ahmedabad ASF `split_staging` telemetry is archived in [`mod02_split_staging_sample`](evidence/ph08/mod02_split_staging_sample/cost_ledger.csv) (`transfer_repackaging_separated=True`, `1,333.47 s` download / `1.064 GB` vs `75.81 s` SAFE assembly). External billing is deferred. [Acceptance](WSA_CONFIG_TELEMETRY_ACCEPTANCE.md) |
| `MOD-03` | `COMPLETE` (minimum viable) | Authenticated ASF staging, checksummed SAFE checkpoints, exact catalog/gap manifest, pinned DEM/orbit/AUX_CAL and ISCE-ready handoff verified for the 61-epoch Delhi pilot. PR #29 adds raw GLO-30 tile discovery and DEM preparation. [PH-03 acceptance](PH03_ACCEPTANCE.md) Optional context-product downloaders remain deferred to PH-05/PH-09. Additional city acquisition remains PH-08. |
| `MOD-04` | `COMPLETE` (minimum viable) | CPU ISCE2 topsStack staged the local DEM/orbits, cropped to intersecting bursts, co-registered two real two-burst epochs with NESD, emitted matched radar SLCs and lat/lon/height/incidence geometry, and handed off to MOD-05 in PR #19. The production validator reproduced [measured post-resampling residuals](evidence/ph02/cpu_smoke.json) from those rasters. Tests cover ISCE discovery, upstream AOI intersection, the disk floor, corrupt SAFE inputs, geometry-only and NESD paths, and backend error reporting. Full 61-epoch processing and the archived B0 remain PH-04/M4 work. Tighter AOI cropping is deferred to PH-06/07. GMTSAR is a fallback if needed and COMPASS is conditional on D2. |
| `MOD-07` (WS-A core) | `COMPLETE` (implementation) | Shared `ExperimentRunResult`, single-run MOD-03 through MOD-06 orchestration, CLI, isolated workspaces, telemetry, failure summaries and checksum-verified cache handling accepted. The real three-epoch B0 and warm-coreg run exercised the runner in [PR #21](https://github.com/YashMishra9/Dhara--Drishti/pull/21). Full 61-epoch B0 and M4 remain complete on the strength of the [stage-wise evidence in PR #35](https://github.com/YashMishra9/Dhara--Drishti/pull/35). The full-size single-command runner receipt remains unverified. [Evidence request](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7618238540) |


### WS-A MOD-07 acceptance

| Criterion | Evidence |
|---|---|
| Shared run contract | [`ExperimentRunResult`](../src/dhara_drishti/orchestrator/schemas.py) exposes run/city/experiment identity, config hash, completion and cache status, workspace, summary, ledger, optional deformation manifest and failure diagnostics. |
| Single-run execution and output | [`run_pipeline.py`](../scripts/run_pipeline.py) loads validated configuration and delegates to [`run_single_experiment()`](../src/dhara_drishti/orchestrator/runner.py). The runner profiles acquisition or cache verification, co-registration, pairing/unwrapping and inversion in one workspace. It emits `run_summary.json`, `cost_ledger.csv` and stage provenance. Real B0 output is checked for local geocoded LOS artifacts in mm/yr. |
| Isolation, cache and failures | Runs use city, experiment, config hash and run ID to isolate outputs. Duplicate workspace creation fails early. Warm-coreg requires a complete checksummed inventory, and forced cold rejects coreg-only inputs. Stage failures retain diagnostics and the CLI returns nonzero. |
| Regression and real evidence | Targeted runner and topsStack tests on `be5b6a3`: 25 passed, 1 skipped on Windows (installed ISCE integration). Tests cover shared baseline/experiment stage contracts, workspace isolation, failure summaries and verified cache handling. PR #21 supplies the reduced real CPU run, PR #34 the 61-epoch cache registration, and PR #38 the real staged-coreg environment fix. |
| Full-size verification boundary | PR #35 archives the completed 61-epoch, 230-pair baseline by stage (executed stage-wise rather than in one monolithic CLI invocation). Subsequently, single-command 61-epoch `scripts/run_sweep.py` / `run_single_experiment()` execution (`warm_coreg`) completed cleanly across `D3-001`, `D3-002`, `D3-003`, `D3-004`, and `D3-005` (`run_summary.json` + `stage_metrics.json` telemetry verified). |

### PH-01 / M1 verification (2026-12-07)

- WS-A host: Windows 11, Intel Core i5-1135G7 (4 cores / 8 threads), 15.8 GiB RAM and approximately 54 GiB free on the SSD workspace volume. The hardware snapshot was generated locally.
- Clean native Windows conda-forge prefix via Micromamba 2.10.0 and Python 3.11.18. Package integrity check passed, with no CUDA/GPU packages in the environment. Full pytest suite passed (28 tests) and the required configuration/telemetry checks passed (7 tests).
- Sohan's Ubuntu WSL2 verification: Micromamba 2.10.0, Python 3.11.18, 4 physical/8 logical CPU cores, 8,214,188,032 bytes RAM and 58,231,005,184 bytes free disk. Dependency check and hardware snapshot succeeded. All 28 tests passed in 2.14 s.
- The clean Ubuntu conda-forge job passed dependency checks and all 28 tests. Locked Windows and Ubuntu jobs passed lint, formatting and pytest. [CI run](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/47831391820)
- **M1 closed on 2026-12-10.** DEC-18 accepts Shivani's original DEL-01 and hardware receipt with Saksham's equivalent native Windows run (30/30, including telemetry loopback, on `89fa479`). [WS-A](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590776731) ? [WS-B](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7592221877) ? [WS-C](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590565941) ? [Shivani's receipt](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7490107367).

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
