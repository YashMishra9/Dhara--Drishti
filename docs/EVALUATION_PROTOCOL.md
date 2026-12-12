# Evaluation Protocol

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.4 | **Status:** `LOCKED` (`DEC-12` Gate Thresholds Calibrated in `PH-06` & Enforced via `configs/gates/quality_gate.yaml`) | **Last Updated:** 2026-12-12

---

## 1. Evaluation Objectives

Dhara-Drishti evaluates a budgeted land subsidence mapping pipeline along three orthogonal axes:

1. **Computational Cost:** Verifiable stage-by-stage runtime, CPU effort, peak memory, disk footprint, and optional external cloud/credit usage on laptop-class CPU hardware.
2. **Deformation-Map Quality:** Fidelity relative to an un-optimised internal baseline (`B0`) paired with independent physical plausibility and validation checks.
3. **Cross-City Transferability:** Whether configurations tuned on one pilot Indian city remain valid when applied via configuration-only changes to contrasting cities (Delhi NCR, Kolkata, Ahmedabad).

> **NON-NEGOTIABLE REPORTING RULE:**  
> **Never report computational savings without reporting the corresponding change in output quality.** Every runtime, memory, or storage improvement claim MUST sit directly beside its paired map-quality deltas, uncertainty summaries, and coverage retention metrics.

---

## 2. Baseline Definition (`PART 5` — Method-Agnostic Specification)

### 2.1 Mandatory Scientific & Processing Requirements for `B0`

While the exact software stack and city dataset remain under live verification (`PH-01`–`PH-03`), any valid **`B0` Primary Baseline** MUST satisfy five invariants:

1. **Un-optimised Community Reference:** Uses a conventional, full-resolution/standard-posting multi-temporal InSAR workflow without budget shortcuts (no aggressive network pruning, no aggressive pre-unwrap masking beyond physical water/decorrelation masks, and full spatial coverage of the defined urban AOI + reference border).
2. **Fixed Study Inputs:** Operates over a single pre-registered study AOI, verified orbit track(s), and complete available date catalog within the chosen multi-year span (exact dates, scene count, and posting are **not** invented in advance; they are locked per city in `PH-03`).
3. **Standardized Required Outputs:** Produces calibrated surface deformation velocity (`mm/yr`, explicitly tagged as **Line-of-Sight `LOS`** unless dual-geometry ascending + descending decomposition is validated), epoch displacement time series, formal per-pixel fit uncertainty (`mm/yr`), and quality/coherence masks.
4. **Full Stage Telemetry:** Records wall-clock time, CPU time, peak resident memory (`RSS`), raw download volume, peak scratch disk, and retained output disk for every pipeline stage (`MOD-02`).
5. **Physical Plausibility Verified (`B1` / `B2`):** Must pass qualitative/spatial sanity checks against published literature (`B1`) and stable-area noise floors before acting as the benchmark for optimisation (`DEC-07`).

### 2.2 Expected Inputs and Outputs

- **Baseline Inputs:** Phase-preserving SAR `SLC` acquisitions (burst-cropped via `burst2safe` or equivalent SAFE staging), precise orbits, DEM, and validated `CityConfig` (`AOI`, orbit geometry, stable reference region/point).
- **Baseline Outputs:** `DeformationProductManifest` (geocoded `velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`), `CostLedger`, and immutable `run_summary.json`.

### 2.3 Candidate Baseline Methods & Provisional Choice (`PROPOSED`)

| Candidate Method | Characteristics | Suitability for `B0` | Status |
|---|---|---|---|
| **Conventional Small Baseline Subset (`SBAS`)** | Redundant short-temporal/perpendicular baseline interferogram network + weighted least-squares time-series inversion (`ISCE2 topsStack + MintPy` provisional stack) | **Provisional `B0` Recommendation:** Handles mixed built-up and peri-urban distributed scatterers (`Kolkata`, `Ahmedabad` fringes), integrates natively on CPU laptops without GPU phase linking, and exposes direct `D3` levers (network density, multilooking, coherence masking). | `PROPOSED` (until `PH-02`/`PH-03` stack & gap checks complete) |
| **Persistent Scatterer InSAR (`PS-InSAR`)** | Single-reference stack targeting point-like dominant urban scatterers | High spatial resolution in dense concrete cores, **but** becomes sparse in vegetated/cropland deltaic margins where subsidence occurs (e.g., Kolkata fringes). Better tested as a `D3` scatterer lever (`ps_only`) rather than baseline. | Alternative / Lever (`UNDER EVALUATION`) |
| **Full-Stack `PS+DS` Phase Linking** | Full covariance matrix phase-linking (`Dolphin` / `OPERA` style) | Mathematically strong on distributed scatterers, **but** heavier setup/covariance complexity; reserved for `D2` switch-over if `PH-05` profiling shows phase linking dominates. | Switch-Over Option (`PROPOSED` `D2`) |

### 2.4 Separation of Mandatory Baseline Rules vs. Implementation Choices

| Mandatory Baseline Requirement (Invariant) | Implementation-Specific Choice (Locked in `PH-02`–`PH-03`) |
|---|---|
| Phase-preserving multi-temporal SAR input covering the full AOI & window | Specific sensor track ID, exact start/end dates, acquisition count, and burst IDs |
| Full un-pruned conventional pair topology preserving temporal redundancy | Exact SBAS max temporal/perpendicular baseline criteria (`ISCE2` / `MintPy` defaults) |
| Standard spatial posting preserving urban subsidence gradients | Exact range × azimuth multilook factors and output grid spacing (`m`) |
| Reproducible CPU execution with stage profiling and sanity checks (`B1`) | Specific toolchain (`ISCE2 + MintPy` provisional vs. `GMTSAR + MintPy` fallback) and unwrapper (`SNAPHU` vs. `tophu`) |

### 2.5 What MUST Remain Fixed During Optimisation Comparisons

Every optimisation experiment (`EXP-*`) compared against `B0` in `PH-07` MUST hold fixed:
1. Study AOI polygon, target map CRS, and evaluation comparison grid definition.
2. Satellite orbit track(s) and viewing geometry (`LOS` vs. decomposed vertical).
3. Base acquisition catalog / study start-and-end dates (if a lever subsamples dates, it subsamples from `B0`'s exact date catalog and accounts for download vs. compute savings explicitly).
4. Stable reference region/point definition.
5. Evaluation masking, resampling, and spatial block-sampling rules (`MOD-08`).
6. Host laptop CPU/RAM hardware environment (or explicit annotation if cloud fallback is ever invoked).

### 2.6 Reference Tiers (`B0`, `B1`, `B2`)

| Tier | Identifier | Role | Critical Boundary |
|---|---|---|---|
| **Primary Internal Baseline** | **`B0`** | Un-optimised conventional time-series run on our shared pipeline | Measures approximation fidelity (`Delta_B0`). **`B0` is an estimate, NOT ground truth.** |
| **Published Literature Sanity Check** | **`B1`** | Published city InSAR maps (`Garg et al., 2022`; `Pandit et al., 2025`; `Thakur et al., 2026`) | Checks hotspot location, sign, and order of magnitude; shares Sentinel-1 radar geometry limits. |
| **External Processor Check** *(Optional)* | **`B2`** | Overlapping pairs/series via ASF `HyP3` Multi-Burst or COMET `LiCSAR` (`UNDER EVALUATION`) | Rules out local co-registration/unwrapping wrapper bugs. |

---

## 3. Output-Quality Evaluation (`PART 7`)

Metrics are strictly separated into **internal agreement with `B0`** and **independent physical/geodetic checks**.

### 3.1 Map-Quality Metrics and Reference Requirements

| Metric | Formula / Scope | Required Reference Data | When Appropriate vs. Inappropriate |
|---|---|---|---|
| **Mean Bias (`Bias_B0`)** | Mean signed velocity difference $\frac{1}{N}\sum (\hat{v}_i - v^{B0}_i)$ (`mm/yr` LOS) over block-sampled common valid pixels | Aligned `B0` map on common mask | Detects systematic reference-point shifts or residual planar ramps. Does **not** measure absolute truth accuracy. |
| **Mean Absolute Error (`MAE_B0` / `MAE_truth`)** | $\frac{1}{N}\sum \lvert \hat{v}_i - v^{\text{ref}}_i \rvert$ (`mm/yr` LOS) | `B0` (`MAE_B0`) OR LOS-projected GNSS/levelling (`MAE_truth`) | **Never label `MAE_B0` as ground-truth error.** Report `MAE_truth` only where independent time-overlapping GNSS/levelling exists. |
| **Root Mean Square Error (`RMSE_B0` / `RMSE_truth`)** | $\sqrt{\frac{1}{N}\sum (\hat{v}_i - v^{\text{ref}}_i)^2}$ (`mm/yr` LOS) | `B0` OR independent GNSS/levelling | Sensitive to localized $2\pi$ unwrapping jumps. Must distinguish `RMSE_B0` vs. `RMSE_truth`. |
| **Spatial Agreement (`r`, Spearman $\rho$)** | Pearson $r$ and rank correlation $\rho$ computed on **spatially de-correlated blocks** | Aligned `B0` (or digitized/gridded `B1`) | Evaluates pattern consistency regardless of global datum offset; uninformative if scene has negligible deformation variance. |
| **Hotspot Rate & Gradient Fidelity (`Delta_Hotspot`)** | Differences in `P5`, `P95`, and peak velocities inside documented subsidence bowls (`mm/yr`) | Un-coarsened `B0` + `B1` hotspot zones | **Essential for multilooking levers:** catches spatial smoothing/dilution of localized bowls (e.g., Kapashera) that whole-city `RMSE` obscures! |
| **Hotspot Classification Agreement (`Precision`, `Recall`, `F1`)** | Binary agreement exceeding a pre-set deformation threshold $T_{\text{sub}}$ (e.g., $\lvert v \rvert > T_{\text{sub}}$) | `B0` (or `B1` polygons) | Valid only if $T_{\text{sub}}$ exceeds the empirical stable-area noise floor. |
| **Valid-Pixel Coverage (`Coverage_%` & `Mask_Diff_%`)** | Fraction of urban AOI pixels passing coherence, connected-component, and closure masks | City AOI polygon + validity masks | **Mandatory alongside every error metric:** prevents gaming low `RMSE_B0` by masking out noisy/deforming margins. |
| **Uncertainty & Internal Consistency** | Median formal velocity standard error (`mm/yr`), median temporal coherence, closure-loop failure rate | Internal time-series inversion outputs | Quantifies formal precision—**never** equate high coherence alone with zero deformation bias. |

---

## 4. Grid Alignment, Masking, Resampling & Spatial Resolution Rules (`PART 7`)

To prevent apples-to-oranges map comparisons in `MOD-08`:

1. **Raster Grid & CRS Alignment:** Before computing any pixel-wise metric, `B0` and `EXP-*` outputs are projected onto the identical metric `UTM` CRS per city with exact common origin, pixel bounds, and snapping via `rasterio`/`pyproj`. Unaligned array indexing is forbidden.
2. **`NoData` & Valid-Pixel Mask Handling:**
   - All comparisons evaluate over the **strict intersection mask**: $\mathcal{M}_{\text{common}} = \mathcal{M}_{B0} \cap \mathcal{M}_{\text{EXP}} \cap \{\text{finite pixels}\}$.
   - `NoData` pixels are **never** filled with zeros or interpolated prior to computing `Bias_B0`, `RMSE_B0`, or $r$.
   - `MOD-08` always records both **absolute coverage** (`valid_px / AOI_px`) and **retained coverage relative to `B0`** (`|M_common| / |M_B0|`) so aggressive coherence masking is immediately visible.
3. **Comparing Different Spatial Resolutions:** When an experiment runs at coarser posting than `B0` (e.g., `40 m` or `80 m` multilooking vs. finer `B0`), `MOD-08` runs a **dual-scale check**:
   - **Grid-Matched Bulk Comparison:** Block-average fine `B0` valid pixels onto the coarser `EXP` pixel grid (requiring $\ge 50\%$ valid fine sub-pixels per coarse cell; otherwise mask `NoData`) to measure bulk `RMSE_B0`, `Bias_B0`, and $r$.
   - **Fine-Grid Hotspot Preservation Check (`Delta_Hotspot`):** Upsample `EXP` onto `B0`'s native grid (or evaluate inside hotspot polygons) strictly to quantify **peak gradient attenuation** (`P5`/`P95` loss) caused by spatial coarsening.
4. **Why Resampling Affects Results (Locked Policy):**
   - *Nearest-neighbor* resampling preserves original extreme pixel values without smoothing, **but** introduces sub-pixel spatial shift artifacts along steep subsidence boundaries.
   - *Bilinear/cubic* resampling reduces grid jitter **but** blurs localized peak velocities and artificially shrinks sample variance (`RMSE` looks artificially cleaner!).
   - Therefore, **area/block-averaging** (for coarsening `B0` down to `EXP`) is locked as the primary bulk-comparison operator, and the exact resampling method must be logged in `run_summary.json` and kept constant across all experiments.

---

## 5. Statistical Validity & Missing Reference Data (`PART 7`)

### 5.1 Spatial Dependence (`Spatial Autocorrelation`)
Adjacent InSAR pixels are **not** statistically independent observations because spatial multilooking, phase filtering, smoothly varying tropospheric delays, and continuous 2D unwrapping correlate errors over hundreds of meters to kilometers ($N_{\text{eff}} \ll N_{\text{pixels}}$).

**Protocol Rule:** `MOD-08` MUST NOT report naive pixel-count $p$-values or confidence intervals computed over all raw pixels. Correlations ($r$, $\rho$) and uncertainty summaries are computed on **spatially thinned / block-averaged grids** whose spacing exceeds the spatial filter/smoothing radius (exact block size documented per city in `PH-05`).

### 5.2 Reporting When Independent Reference Data Is Missing
Dense public continuous GNSS/levelling networks are not yet confirmed across all three cities (`DELH`/`DELI` UNR station overlap over 2021–2026 is `TO VERIFY`; `KOLK`/`AHMD` public stations not located). `MOD-08` therefore stamps every city report with its explicit **Validation Evidence Grade**:

| Grade | Available External Evidence | Required Reporting Caveat |
|---|---|---|
| **Grade A (Direct Geodetic)** | Time-overlapping LOS-projected GNSS (e.g., verified `DELH`/`DELI`) or spirit levelling | Report `RMSE_truth` / `MAE_truth` at station locations alongside `Delta_B0`; state point-to-pixel footprint mismatch. |
| **Grade B (Multi-Proxy Cross-Check)** | Dual-track asc/desc consistency + optional `B2` (`HyP3`/`LiCSAR`) + `CGWB` temporal/spatial correlation | Explicitly state absence of direct GNSS truth; report cross-geometry & hydrological consistency alongside `Delta_B0`. |
| **Grade C (Baseline + Literature Sanity Only)** | `B0` comparison + `B1` published InSAR hotspot overlap + stable-area noise floor | **Mandatory explicit disclaimer:** *"No independent geodetic truth available; quality metrics reflect consistency with conventional baseline `B0` and published InSAR studies, not absolute accuracy."* |

---

## 6. Computational Performance Evaluation

All resource metrics are logged consistently by `MOD-02` (`ARC-10`):

| Metric | Exact Definition | Measurement Rules |
|---|---|---|
| **Total Processing Runtime** | End-to-end compute wall-clock seconds/minutes (`Prep` through `Map Export`) | **Always separate network download time from local compute time.** Explicitly label **Cold Run** vs. **Warm-Cache Run** (e.g., reused co-registered SLCs). |
| **Runtime per Stage** | Wall-clock time AND CPU user+system seconds (`Acquisition`, `Prep/Coreg`, `Interferogram/Coherence`, `Filtering/Unwrapping`, `Inversion/Correction`, `Map/Eval`) | Identifies real bottlenecks (`PH-06`) and tests OPERA's unwrapping-dominance hypothesis locally. |
| **Peak Memory (`Peak RSS`)** | Maximum resident set size (`GB`) across parent Python process **and all child subprocesses** (`psutil` recursive tree) | Prevents undercounting external binaries (`ISCE2`, `SNAPHU`, `GMTSAR`). |
| **Storage Consumption** | Three separate values: (1) Raw download GB, (2) Peak intermediate scratch GB, (3) Retained final output GB | Distinguishes pre-download pruning (cuts 1 & 2) from post-download filtering (cuts 2 only). |
| **CPU Utilization** | Mean/peak core utilization (`%`) where captured | Clarifies single-threaded vs. multi-core stage scaling. |
| **External / Cloud Cost** | Cloud VM hours × rate, `HyP3`/`CDSE` credits spent, queue wait time, and human onboarding effort | Mandatory if optional `D1`, `B2`, or cloud VM fallback runs are executed (`0` for purely local runs). |

---

## 7. Multi-City Evaluation (`Cross-City Transfer Protocol`)

1. **Single-City Tuning (`PH-07`):** Exploratory lever sweeps occur strictly on the pilot city (`Delhi NCR [PROPOSED]`).
2. **Configuration-Only Transfer (`PH-08`):** Candidate configuration(s) run on the remaining cities (`Ahmedabad`, `Kolkata`) changing **only** city YAML files (`AOI`, `track`, `dates`, `reference point`)—zero source edits.
3. **Separate City Reporting:** Results are reported **separately per city** alongside each city's own `B0` and validation grade (`A`/`B`/`C`). Never average across cities to mask failure in vegetated/deltaic terrain.

---

## 8. Reproducibility & Experimental Procedure

Every recorded run (`B0` or `EXP-*`) saves an immutable `run_summary.json` capturing: git commit SHA + clean flag, config SHA hashes, hardware specs (`CPU model`, cores, `RAM GB`, `SSD/HDD`, `OS/WSL2`), exact `acquisition_manifest.json`, reference coordinates, resampling rule, cache state (`cold`/`warm`), and repetition count (`>=3` repetitions on tractable stage benchmarks where practical; exact `n = 1` stated honestly for multi-hour full runs).

### Controlled Sweep Procedure
1. Lock `B0` outputs (`PH-04`–`PH-05`).
2. Freeze `configs/gates/quality_gate.yaml` (`PH-06`).
3. Vary only the targeted cost lever(s) while holding invariants fixed (`Section 2.5`).
4. Run `MOD-07` with `MOD-02` profiling -> align maps & intersect masks via `MOD-08` -> record paired cost + quality metrics and binary `PASS`/`FAIL`.

---

## 9. Procedure for Defining Quality-Gate Thresholds (`PH-06`)

**Current Threshold Status:** **`TO BE DEFINED AFTER BASELINE`** (`PH-06`).

To ensure thresholds are empirically grounded rather than arbitrary or tuned post-hoc, the team MUST define `configs/gates/quality_gate.yaml` in `PH-06` using this exact 4-step procedure **before** running `PH-07` sweeps:

1. **Measure Baseline Noise Floor ($\sigma_{\text{stable}}$) & Fit Precision ($\sigma_{\text{fit}}$):** Compute the empirical standard deviation of `B0` velocities across a presumed-stable non-subsiding bedrock/urban reference region and record `B0`'s median per-pixel velocity standard error.
2. **Measure City Signal Contrast (`SNR`):** Record `B0`'s `P5`–`P95` subsidence signal magnitude and localized hotspot rate ($v_{\text{hotspot}}$) so tolerances scale meaningfully relative to real signal amplitude vs. background noise.
3. **Lock Five Pre-Registered Gate Rules:**
   - `valid_pixel_retention_pct >= MIN_COVERAGE_PCT` (`TBD` — anchored to keeping target urban hotspots & stable reference border intact).
   - `rmse_mmyr <= MAX_RMSE_VS_B0` (`TBD` — anchored as a bounded multiple/fraction relative to $\sigma_{\text{stable}}$ and target signal magnitude).
   - `abs(bias_mmyr) <= MAX_ABS_BIAS_VS_B0` (`TBD` — strictly below $\sigma_{\text{stable}}$ to rule out datum drift).
   - `spatial_corr_pearson >= MIN_SPATIAL_R` and `hotspot_f1 >= MIN_HOTSPOT_F1` (`TBD` — ensuring spatial pattern & hotspot localization survive coarsening/masking).
   - **Independent Sanity Guard:** `stable_area_std_mmyr` must remain comparable to `B0` and `B1` known hotspots must remain detectable.
4. **Commit & Lock Before `PH-07`:** Freeze `quality_gate.yaml` via PR in `PH-06` (`DEC-12`). Any run failing any of the five rules is reported honestly as **`FAIL`**.

---

## 10. Reporting Format & Templates

### 10.1 Experiment Comparison Table Schema

| Run ID | City | Varied Lever(s) | Cache State | Compute Time (s) [vs. B0] | Peak RSS (GB) [vs. B0] | Peak Disk (GB) | Coverage Retention (%) | `RMSE_B0` (`mm/yr`) | `Bias_B0` (`mm/yr`) | Spatial $r$ (Block) | Hotspot F1 | `Delta_Hotspot` Peak (`mm/yr`) | Stable Noise (`mm/yr`) | Val. Grade | Gate Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `B0` | `<city>` | None (Baseline) | Cold | `<val>` (`1.00x`) | `<val>` | `<val>` | `100%` | `0.0` | `0.0` | `1.00` | `1.00` | `0.0` | `<val>` | `<A/B/C>` | `BASELINE` |
| `EXP-01` | `<city>` | `<lever=val>` | `<Cold/Warm>` | `<val>` (`-X%`) | `<val>` (`-Y%`) | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<val>` | `<A/B/C>` | `PASS/FAIL` |

### 10.2 Cost-vs-Quality Trade-off Framework

All configurations are plotted in **(Normalized Compute Cost vs. Quality Loss)** space:
- **Dominated points:** Higher cost and worse quality -> discarded.
- **Pareto frontier:** Lowest compute cost at each quality tier -> checked against the frozen quality gate.
- **Selected config:** Cheapest Pareto configuration achieving `PASS` across all five gate conditions; if none passes, report **No Passing Configuration Found** openly.

### 10.3 Result-Record Template (`YAML`)

```yaml
experiment_id: "EXP-XX"
city_id: "<delhi_ncr | kolkata | ahmedabad>"
config_hash: "<sha256>"
baseline_ref_id: "B0"
validation_grade: "<A | B | C>"
cache_state: "<cold | warm_coreg>"
resampling_method: "block_average"
block_spacing_m: 0
hardware_snapshot:
  cpu_model: "<string>"
  cores_logical: 0
  ram_gb: 0
  disk_type: "<NVMe_SSD | SATA_SSD | HDD>"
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
  mask_diff_pct: 0.0
  bias_mmyr: 0.0
  rmse_mmyr: 0.0
  mae_mmyr: 0.0
  spatial_corr_block_pearson: 0.0
  hotspot_f1: 0.0
  delta_peak_hotspot_mmyr: 0.0
  median_vel_std_mmyr: 0.0
independent_checks:
  stable_area_std_mmyr: 0.0
  b1_hotspot_overlap_status: "<PASS | WARN | FAIL>"
  asc_desc_consistency_r: null
  cgwb_correlation_note: "<string or N/A>"
  gnss_rmse_mmyr: null
gate_verdict: "<PASS | FAIL>"
notes: ""
```

---

## 11. Hypothetical Worked Example (`[HYPOTHETICAL ILLUSTRATION ONLY]`)

> **WARNING:** Every number in this section is **100% fabricated solely to demonstrate the evaluation protocol**. No experiments have been run, and these numbers do **not** represent real results or targets.

Suppose in `PH-06` (after measuring a hypothetical `B0` stable-area noise floor of `1.8 mm/yr`), the team locked hypothetical gate bounds: `Coverage >= 85%`, `RMSE_B0 <= 3.0 mm/yr`, `|Bias_B0| <= 1.0 mm/yr`, `Block Spatial r >= 0.90`, `Hotspot F1 >= 0.85` (`[HYPOTHETICAL]`).

| Run ID | Description (`[HYPOTHETICAL]`) | Compute Time (`[HYPOTHETICAL]`) | Peak RSS (`[HYPOTHETICAL]`) | Coverage Retention (`[HYPOTHETICAL]`) | `RMSE_B0` (`[HYPOTHETICAL]`) | `Bias_B0` (`[HYPOTHETICAL]`) | Block $r$ (`[HYPOTHETICAL]`) | Hotspot F1 (`[HYPOTHETICAL]`) | Gate Verdict |
|---|---|---|---|---|---|---|---|---|---|
| `B0` *(Hypothetical)* | Un-optimised `SBAS`, standard posting | `420 min` (`1.00x`) | `11.4 GB` | `100%` | `0.0 mm/yr` | `0.0 mm/yr` | `1.00` | `1.00` | `BASELINE` |
| `EXP-A` *(Hypothetical)* | Sparse redundant network + coherence mask | `135 min` (`-67.9%`) | `6.8 GB` (`-40.4%`) | `91%` | `2.1 mm/yr` | `-0.3 mm/yr` | `0.94` | `0.91` | **`PASS`** |
| `EXP-B` *(Hypothetical)* | Coarse 120 m posting + heavy date drop | `55 min` (`-86.9%`) | `3.9 GB` (`-65.8%`) | `88%` | `4.6 mm/yr` | `-0.8 mm/yr` | `0.81` | `0.68` | **`FAIL`** (RMSE, $r$, F1 fail) |

**Interpretation:** `EXP-B` cuts compute time by `86.9%`, **but** smears localized hotspots (`Hotspot F1 = 0.68`, `RMSE_B0 = 4.6 mm/yr`) and fails three frozen gate criteria -> rejected (`FAIL`). `EXP-A` cuts time by `67.9%` and peak RAM by `40.4%` while satisfying all five gate checks -> retained as the `D3` candidate for `PH-08` multi-city testing.
