# Evaluation Protocol

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.1 | **Status:** `PROPOSED` (Thresholds `TO BE DEFINED AFTER BASELINE`) | **Last Updated:** 2026-12-06

---

## 1. Evaluation Objectives

Dhara-Drishti evaluates a budgeted land subsidence mapping pipeline along three orthogonal axes:

1. **Computational Cost:** Verifiable stage-by-stage runtime, CPU effort, peak memory, disk footprint, and optional external cloud/credit usage on laptop-class CPU hardware.
2. **Deformation-Map Quality:** Fidelity relative to a full conventional baseline (`B0`) paired with independent physical sanity checks.
3. **Cross-City Transferability:** Whether configurations tuned on one pilot Indian city remain valid when applied via configuration-only changes to contrasting cities (Delhi NCR, Kolkata, Ahmedabad).

> **NON-NEGOTIABLE REPORTING RULE:**  
> **Never report computational savings without reporting the corresponding change in output quality.** Every runtime, memory, or storage improvement claim MUST sit directly beside its paired map-quality deltas and coverage retention metrics.

---

## 2. Baseline Definition

| Tier | Identifier | Definition | What It Proves (and Does Not Prove) |
|---|---|---|---|
| **Primary Internal Baseline** | **`B0`** | Conventional full-stack Sentinel-1 small-baseline (`SBAS`) time-series pipeline on one verified orbit track and a fixed multi-year window using standard posting, full dense/nearest-neighbor network, and full stage profiling. | Measures how closely a budgeted experiment reproduces a standard unbudgeted pipeline (`Delta_B0`). **`B0` is an estimate, NOT independent ground truth.** |
| **Literature Sanity Check** | **`B1`** | Published peer-reviewed InSAR deformation studies covering the same target city (`Garg et al., 2022` for Delhi NCR; `Thakur et al., 2026` for Kolkata; `Pandit et al., 2025` for Ahmedabad). | Verifies that `B0` recovers known hotspot locations, subsidence signs, and expected velocity scales. Shares Sentinel-1 sensor limitations. |
| **Independent Processor Check** *(Optional)* | **`B2`** | Overlapping interferogram/time-series comparison against an external processor such as ASF `HyP3` or COMET `LiCSAR` (`UNDER EVALUATION`). | Rules out systematic toolchain bugs in our local `B0` co-registration/unwrapping wrapper. |

---

## 3. Output-Quality Evaluation

Metrics are divided strictly into **agreement against `B0`** (always computable once `B0` exists) and **independent accuracy/plausibility checks** (dependent on available external reference data).

### Map-Quality Metrics and Reference Requirements

| Metric | Formula / Scope | Required Reference Data | When Appropriate vs. Inappropriate |
|---|---|---|---|
| **Mean Bias (`Bias_B0`)** | Mean signed velocity difference $\frac{1}{N}\sum (\hat{v}_i - v^{B0}_i)$ (`mm/yr` LOS) over block-sampled common valid pixels | `B0` baseline map on identical grid/mask | Appropriate for detecting systematic reference-point shifts or global ramp drift. Does **not** measure absolute truth error. |
| **Mean Absolute Error (`MAE_B0` / `MAE_truth`)** | $\frac{1}{N}\sum \lvert \hat{v}_i - v^{\text{ref}}_i \rvert$ (`mm/yr` LOS) | `B0` (for `MAE_B0`) OR independent GNSS/levelling (`MAE_truth`) | **Inappropriate to label `MAE_B0` as ground-truth accuracy.** Only report `MAE_truth` if independent LOS-projected GNSS/levelling exists. |
| **Root Mean Square Error (`RMSE_B0` / `RMSE_truth`)** | $\sqrt{\frac{1}{N}\sum (\hat{v}_i - v^{\text{ref}}_i)^2}$ (`mm/yr` LOS) | `B0` OR independent GNSS/levelling | Sensitive to localized unwrapping outliers ($2\pi$ jumps). Must distinguish `RMSE_B0` from `RMSE_truth`. |
| **Spatial Agreement (`r`, Spearman $\rho$)** | Spatial Pearson $r$ and rank correlation $\rho$ across de-correlated spatial blocks | `B0` or digitized/gridded `B1` map | Appropriate for pattern fidelity even when absolute reference offsets differ. Fails if scene is mostly zero/flat noise. |
| **Deformation-Rate Differences (`Delta_Hotspot`)** | Peak and percentile (`P5`, `P95`) velocity differences inside documented subsidence bowls | `B0` and/or `B1` hotspot polygons | Essential when spatial smoothing (`multilook`) dilutes sharp urban cones that global `RMSE` might hide! |
| **Hotspot Classification Agreement (Precision / Recall / F1)** | Binary hotspot agreement at a pre-defined rate threshold $T_{\text{sub}}$ (e.g., $\lvert v \rvert > T_{\text{sub}}$) | `B0` (or `B1` zones) | Meaningful only if $T_{\text{sub}}$ is fixed in advance above the stable-area noise floor. |
| **Valid-Pixel Coverage (`Coverage_%`)** | Fraction of target urban AOI retained after coherence, connected-component, and closure masking | City AOI polygon + quality masks | **Mandatory alongside error metrics:** an experiment cannot game low `RMSE_B0` simply by masking away 80% of difficult pixels! |
| **Uncertainty & Coherence Indicators** | Median temporal coherence, per-pixel formal velocity standard error (`mm/yr`), loop phase-closure failure rate | Internal time-series inversion outputs | Measures internal self-consistency and precision—**never** equate high coherence alone with zero bias. |

---

## 4. Computational Performance Evaluation

All resource metrics are logged by `MOD-02` (`ARC-10`) across identical hardware and study windows:

| Metric | Exact Definition | Measurement Protocol & Caveats |
|---|---|---|
| **Total Processing Runtime** | End-to-end compute wall-clock seconds/minutes (`Prep` through `Map Export`) | **Always separate network download time from local compute time.** Explicitly label **Cold Run** vs. **Warm-Cache Run** (e.g., if co-registered stack is reused). |
| **Runtime per Stage** | Wall-clock time AND CPU user+system seconds per stage (`Acquisition`, `Prep/Coreg`, `Interferogram/Coherence`, `Filtering/Unwrapping`, `Inversion/Correction`, `Map/Eval`) | Identifies real bottlenecks (`PH-06`) and validates whether unwrapping dominates on CPU laptop. |
| **Peak Memory Usage (`Peak RSS`)** | Maximum resident set size (`GB`) across the parent Python process **and all spawned child subprocesses** | Essential for laptop feasibility; prevents undercounting C binaries (`SNAPHU`, `ISCE`) invoked via subprocess. |
| **Storage Consumption** | Three separate numbers: (1) Raw download GB, (2) Peak intermediate scratch GB, (3) Retained final output GB | Dropping dates *before* download reduces (1)–(2); dropping dates *after* download only reduces (2). |
| **CPU Utilization** | Mean/peak CPU core saturation (`%` across logical cores) where practical | Explains wall-clock vs. CPU-second divergence on multi-threaded vs. single-threaded stages. |
| **External / Cloud Cost** | Cloud VM hours $\times$ instance rate, HyP3/CDSE credits consumed, queue wait duration, and human onboarding hours | Mandatory if optional `D1` or cloud VM fallback runs are evaluated (`0` for purely local runs). |

---

## 5. Multi-City Evaluation (`Cross-City Protocol`)

1. **Pilot Tuning Only:** All exploratory parameter tuning (`PH-07`) occurs exclusively on the single pilot city chosen in `PH-03`.
2. **Configuration-Only Transfer (`PH-08`):** The candidate budgeted configuration(s) are applied to the remaining two cities (among Delhi NCR, Kolkata, Ahmedabad) **without modifying code**—changing only the city YAML config (`AOI`, `track`, `dates`, `reference point`).
3. **Leave-One-City-Out Reporting:** Results MUST be reported **separately per city** alongside each city's own `B0` baseline and independent checks. Never pool pixels across cities to obscure a failure in one regime (e.g., humid deltaic Kolkata vs. semi-arid Ahmedabad).

---

## 6. Reproducibility Requirements

Every recorded experiment run (`B0` or `EXP-*`) must persist an immutable `run_summary.json` containing:

- Git commit SHA + clean/dirty working tree flag.
- Exact `CityConfig`, `PipelineConfig`, and `GateConfig` SHA hashes and serialized YAML snapshots.
- Hardware & OS environment (`CPU model`, physical/logical core count, total RAM GB, disk type SSD/HDD, OS/WSL2 version, Python + library versions).
- Exact scene ID manifest (`acquisition_manifest.json`) and reference point coordinates.
- Cold vs. warm cache indicator, run repetitions (`>= 3` repetitions recommended on tractable stage benchmarks to measure variance; for multi-hour full runs, state exact sample count `n = 1` honestly without extrapolating variance).

---

## 7. Statistical Validity, Spatial Autocorrelation, and Validation Data

### Why Adjacent Pixels Are NOT Independent Observations
InSAR velocity pixels are strongly **spatially autocorrelated** due to:
- Spatial multilooking and phase-filtering windows mixing adjacent radar resolution cells.
- Smoothly varying tropospheric/ionospheric phase screens over kilometer scales.
- Spatial continuity constraints imposed during 2D phase unwrapping.

**Protocol Rule:** Treating all $N = 500{,}000$ pixels as independent samples yields artificially tiny standard errors and false statistical confidence. Therefore, `MOD-08` evaluation metrics MUST compute correlations, confidence intervals, and block-level distributions over **spatially thinned/block-averaged grids** (e.g., block spacing exceeding the spatial correlation/filter radius, exact block size documented per city).

### Why Baseline Agreement (`Delta_B0`) Does Not Establish Accuracy
`B0` and `EXP-*` ingest the same Sentinel-1 SAR acquisitions, share the same radar look vector (`LOS`), suffer the same C-band temporal decorrelation gaps, and depend on the same reference-point assumption. Thus, small `RMSE_B0` only proves our budgeted shortcuts approximate `B0` faithfully—**never** that the map matches true ground motion if `B0` itself contains an unmodeled atmospheric ramp, unstable reference point, or systematic unwrapping jump. Independent validation requires external constraints.

---

## 8. Experimental Procedure

1. **Lock Baseline (`B0`):** Complete `PH-04`–`PH-05` for the pilot city and archive immutable `B0` outputs.
2. **Freeze Quality Gate (`PH-06`):** Commit `configs/gates/quality_gate.yaml` with numerical tolerances derived from `B0` noise floor *before* running any optimisation.
3. **Controlled Variable Design:**
   - **Parameters Held Constant:** Study AOI, orbit track, start/end dates, reference region, DEM, evaluation mask protocol, and laptop hardware.
   - **Parameters Varied:** Only the targeted cost lever(s) (`network_strategy`, `multilook_looks`, `pre_unwrap_coherence_min`, `crop_mode`, `scatterer_mode`, or `mini_stack_size`).
4. **Execution & Cost Capture:** Run candidate config cold (or document warm cache explicitly), logging every stage via `MOD-02`.
5. **Common-Mask Alignment:** Intersect valid pixels of `B0` and `EXP-*` (recording lost valid pixel percentage separately).
6. **Paired Evaluation & Gate Verdict:** Run `MOD-08` to compute quality deltas, independent checks, and binary `PASS` / `FAIL`.

---

## 9. Reporting Format

### 9.1 Experiment Comparison Table Schema

| Run ID | City | Varied Lever(s) | Cache State | Compute Time (s) [vs. B0] | Peak RSS (GB) [vs. B0] | Peak Disk (GB) | Valid Pixel Retention (%) | `RMSE_B0` (`mm/yr`) | `Bias_B0` (`mm/yr`) | Spatial $r$ | Hotspot F1 | Stable Noise Floor (`mm/yr`) | Gate Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `B0` | `<city>` | None (Full baseline) | Cold | `<val>` (`1.00x`) | `<val>` | `<val>` | `100%` (ref) | `0.0` (ref) | `0.0` (ref) | `1.00` | `1.00` | `<val>` | `BASELINE` |
| `EXP-01` | `<city>` | `<lever=val>` | `<Cold/Warm>` | `<val>` (`-X%`) | `<val>` (`-Y%`) | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `PASS/FAIL` |

### 9.2 Cost-vs-Quality Trade-off Evaluation Framework

Configurations are plotted in 2D **(Normalized Compute Cost vs. Quality Loss)** space:
- **Dominated configurations:** Higher cost and worse quality than another tested config -> discard from candidates.
- **Pareto frontier configurations:** Lowest cost at each achievable quality tier -> inspect strictly against the pre-registered quality gate boundary.
- **Recommended per-city configuration:** The cheapest Pareto configuration whose **entire** metric vector passes the frozen gate (`PASS`) and maintains independent sanity checks (`B1`, stable floor). If none passes, report **No Passing Configuration Found**.

### 9.3 Result-Record Template (`YAML`)

```yaml
experiment_id: "EXP-XX"
city_id: "<delhi_ncr | kolkata | ahmedabad>"
config_hash: "<sha256>"
baseline_ref_id: "B0"
cache_state: "<cold | warm_coreg>"
hardware_snapshot:
  cpu_model: "<string>"
  cores_logical: 0
  ram_gb: 0
  os: "<string>"
varied_parameters:
  lever_name: "<value>"
held_constant:
  track: "<string>"
  date_range: ["YYYY-MM-DD", "YYYY-MM-DD"]
  reference_point_latlon: [0.0, 0.0]
computational_cost:
  download_time_sec: 0.0        # Kept strictly separate
  compute_wall_sec: 0.0
  stage_wall_sec:
    prep_coreg: 0.0
    interferogram_coherence: 0.0
    filtering_unwrapping: 0.0
    inversion_velocity: 0.0
    mapping_eval: 0.0
  peak_rss_gb: 0.0
  raw_download_gb: 0.0
  peak_scratch_gb: 0.0
  retained_output_gb: 0.0
  cloud_credits_or_cost: 0.0
output_quality_vs_b0:
  valid_pixel_retention_pct: 0.0
  bias_mmyr: 0.0
  rmse_mmyr: 0.0
  mae_mmyr: 0.0
  spatial_corr_pearson: 0.0
  hotspot_f1: 0.0
  delta_peak_hotspot_mmyr: 0.0
independent_checks:
  stable_area_std_mmyr: 0.0
  b1_hotspot_overlap_status: "<PASS | WARN | FAIL>"
  asc_desc_consistency_r: null  # null if single geometry
  cgwb_correlation_note: "<string or N/A>"
  gnss_rmse_mmyr: null          # null if unavailable
gate_verdict: "<PASS | FAIL>"
notes: ""
```

---

## 10. Acceptance Criteria (Quality Gate — Locked Pre-Optimisation)

**Status:** Numerical thresholds are **`TO BE DEFINED AFTER BASELINE`** (`PH-06`).

Before `PH-07` begins, the team will freeze exact upper/lower bounds in `configs/gates/quality_gate.yaml` across five required gate conditions (no cherry-picking):
1. `valid_pixel_retention_pct >= MIN_COVERAGE_PCT` (`TBD` after `B0`)
2. `rmse_mmyr <= MAX_RMSE_VS_B0` (`TBD` after `B0` noise floor measured)
3. `abs(bias_mmyr) <= MAX_ABS_BIAS_VS_B0` (`TBD`)
4. `spatial_corr_pearson >= MIN_SPATIAL_R` and `hotspot_f1 >= MIN_HOTSPOT_F1` (`TBD`)
5. Independent sanity check stability: `stable_area_std_mmyr` does not degrade beyond tolerance relative to `B0`, and `B1` known hotspots remain detected.

**All five** conditions must pass simultaneously for a `PASS` verdict.

---

## 11. Known Evaluation Limitations and Missing-Reference-Data Handling

- **If Dense GNSS / Levelling Is Absent (`TO VERIFY` in `PH-02`):**
  1. Explicitly state that absolute ground-truth validation (`RMSE_truth`) could not be computed due to missing public geodetic stations.
  2. Rely on **multi-proxy independent evidence**: (a) stable-region velocity residual floor, (b) ascending vs. descending LOS projection consistency where dual tracks exist, (c) overlap with `B1` published studies, (d) optional `B2` HyP3/LiCSAR processor agreement, and (e) physical correlation with CGWB groundwater declines (`X2`).
  3. Never disguise `Delta_B0` or `B1` agreement as independent geodetic proof.
- **If Dual-Geometry Tracks Are Incomplete:** Report deformation strictly as **1D Line-of-Sight (`LOS`)** velocity with incidence/heading angles exported so physical geometry remains unambiguous.

---

## 12. Hypothetical Worked Example (`[HYPOTHETICAL ILLUSTRATION ONLY]`)

> **WARNING:** Every number in this section is **100% fabricated solely to illustrate how the evaluation framework operates**. No experiments have been run, and these numbers do **not** represent real project findings or targets.

Suppose in `PH-06` (after observing a hypothetical `B0` stable-area noise floor of `1.8 mm/yr`), the team froze hypothetical gate thresholds: `Coverage >= 85%`, `RMSE_B0 <= 3.0 mm/yr`, `|Bias_B0| <= 1.0 mm/yr`, `Spatial r >= 0.90`, `Hotspot F1 >= 0.85` (`[HYPOTHETICAL]`).

| Run ID | Description (`[HYPOTHETICAL]`) | Compute Time (`[HYPOTHETICAL]`) | Peak RSS (`[HYPOTHETICAL]`) | Coverage Retention (`[HYPOTHETICAL]`) | `RMSE_B0` (`[HYPOTHETICAL]`) | `Bias_B0` (`[HYPOTHETICAL]`) | Spatial $r$ (`[HYPOTHETICAL]`) | Hotspot F1 (`[HYPOTHETICAL]`) | Gate Verdict |
|---|---|---|---|---|---|---|---|---|---|
| `B0` *(Hypothetical)* | Full dense SBAS, 20 m posting | `420 min` (`1.00x`) | `11.4 GB` | `100%` | `0.0 mm/yr` | `0.0 mm/yr` | `1.00` | `1.00` | `BASELINE` |
| `EXP-A` *(Hypothetical)* | Sparse redundant network + `gamma >= 0.25` mask | `135 min` (`-67.9%`) | `6.8 GB` (`-40.4%`) | `91%` | `2.1 mm/yr` | `-0.3 mm/yr` | `0.94` | `0.91` | **`PASS`** |
| `EXP-B` *(Hypothetical)* | Coarse 120 m posting + heavy temporal drop | `55 min` (`-86.9%`) | `3.9 GB` (`-65.8%`) | `88%` | `4.6 mm/yr` | `-0.8 mm/yr` | `0.81` | `0.68` | **`FAIL`** (RMSE, $r$, F1 fail gate) |

**How This Worked Example Is Interpreted:**
- `EXP-B` achieves the largest runtime savings (`-86.9%`), **but** smears localized urban subsidence bowls (`Hotspot F1 = 0.68`, `RMSE_B0 = 4.6 mm/yr`), violating three frozen gate rules -> **rejected (`FAIL`)**.
- `EXP-A` cuts compute time by `67.9%` and peak RAM by `40.4%` while satisfying all five gate criteria -> accepted as a valid budgeted candidate for leave-one-city-out transfer testing in `PH-08`.
- Notice how reporting `-86.9%` speed-up for `EXP-B` without its paired `RMSE_B0` and `Hotspot F1` failures would be scientific misrepresentation—which our protocol strictly forbids.
