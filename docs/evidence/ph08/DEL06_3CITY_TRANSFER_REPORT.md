# DEL-06 — Three-City Conventional Baseline (`B0`) & Transfer Report

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Phase:** `PH-08` (Config-Only Multi-City Execution) | **Date:** 2026-12-23  
**Aggregation Rule:** Strictly **per city** — zero cross-city averaging (`EVALUATION_PROTOCOL.md` §7.2).

---

## 1. Study Matrix (Same Shared `ISCE2 topsStack + SNAPHU + MintPy` Pipeline, Zero `src/` Edits)

All three cities ran through the exact same `B0` configuration ([`baseline_b0.yaml`](../../../configs/experiments/baseline_b0.yaml): `dense_sbas`, `max_temporal_days: 48`, `max_perp_baseline_m: 200`, `multilook_looks: [9, 3]`, `snaphu`, `pre_unwrap_coherence_min: 0.0`) on CPU-only WSL2 hardware (Intel Core i5-1135G7, 4 cores / 8 threads, no GPU).

| Metric | Delhi NCR (Pilot) | Ahmedabad | Kolkata |
|---|---|---|---|
| **City Config** | `configs/cities/delhi_ncr.yaml` | `configs/cities/ahmedabad.yaml` | `configs/cities/kolkata.yaml` |
| **Orbit / Swath / CRS** | Path 27 Asc · `EPSG:32643` | Path 34 Desc · IW3 · `EPSG:32643` | Path 12 Asc · IW2 · `EPSG:32645` |
| **Hydrogeological Regime** | Dense inland alluvial | Semi-arid growing basin | Humid vegetated delta |
| **Date Window (`2021–2022`)** | `2021-01-03 .. 2022-12-24` | `2021-01-04 .. 2022-12-25` | `2021-01-02 .. 2022-12-23` |
| **Epochs / SBAS Pairs** | `61` / `230` (`0` failed) | `58` / `206` (`0` failed) | `61` / `228` (`0` failed) |
| **Effective Reference (`lat, lon`)** | `[28.61864281, 77.03276062]` (`DEC-19`) | `[23.050289, 72.582848]` (`DEC-24` `PROPOSED`) | `[22.516275, 88.320493]` (`DEC-25` `PROPOSED`) |
| **Reference `tcoh` / `vel` (`mm/yr`)** | `0.9862` / `-0.24` | `0.9957` / `-0.05` | `0.9995` / `-0.17` |
| **Valid Pixels / Coverage** | `934,462` (`24.32%`) | `380,866` (`10.80%`) | `364,997` (`9.38%` of `1488×2614`) |
| **Native Grid (`shape` @ posting)** | `1486 × 2586` @ `38.71 m` | `1486 × 2374` @ `37.09 m` | `1488 × 2614` @ `~38.7 m` |
| **LOS Velocity `p5` / `median` / `p95` (`mm/yr`)** | `-5.50` / `+3.81` / `+9.59` | `-15.78` / `+0.96` / `+12.38` | `-13.76` / `-4.23` / `+1.01` |
| **LOS Peak Subsidence (`mm/yr`)** | `-87.26` | `-77.11` | `-60.44` |
| **Median `1σ` Fit Uncertainty (`mm/yr`)** | `1.625` | `1.189` | `2.159` |
| **Stable-Area Noise Floor `σ_stable` (`mm/yr`)** | `3.824` (`606,050` px) | `6.526` (`154,549` px) | `3.866` (`175,150` px) |
| **`B1` Literature Check** | **`PASS`** (`Garg et al., 2022`) | **`FAIL`** (`Pandit et al., 2025`: `SW Edge` peak `-54.29` vs `52.5` bound; `SE Vatwa` `WARN`) | **`FAIL`** (`Thakur et al., 2026`: mean `-4.40` / median `-3.92` inside `[-5.5, -2.8]`; peak `-55.79` vs `54.0` bound) |
| **`B2` COMET-LiCSAR (`500 m` blocks)** | `027A`: **`r = +0.9748`**, `RMSE = 2.551 mm/yr` (`526` blocks) | No active LiCSAR frame | `012A` (sign-aligned): **`r = +0.8175`**, `ρ = +0.8123`, `RMSE = 2.195 mm/yr` (`919` blocks) |
| **`X2` CGWB Wells** | `n = 15`, `r = -0.150` (depth-confounded) | `n = 2`, sign-consistent (`r = null`) | `n = 4`, `r = +0.9659`, `ρ = +0.8000` (small-sample context only) |
| **Validation Grade** | **`B`** (Multi-Proxy; zero 2021–2022 GNSS) | **`C`** (Zero GNSS, no LiCSAR frame) | **`C`** pending `WS-C` review of `B2` sign-aligned check (`B` candidate; zero GNSS) |
| **`INT-2` Release Check** | `PASSED` | `PASSED` | `PASSED` |
| **PROD-05 Bundle (`city-release.mjs`)** | Published (`ph04-b0-delhi-v1`) | Draft (`ph08-b0-ahmedabad-v1`, `3,095` grid cells) | Draft (`ph08-b0-kolkata-v1`, `2,522` grid cells) |

---

## 2. Computational Cost & Bottleneck Diagnosis (Download Excluded)

| Cost Metric | Delhi NCR (`61` ep / `230` p) | Ahmedabad (`58` ep / `206` p) | Kolkata (`61` ep / `228` p)* |
|---|---|---|---|
| **Total Compute Wall Time** | `27,697.4 s` (`7.69 h`) | `34,038.2 s` (`9.46 h`) | `46,719.8 s` (`12.98 h`)* |
| **`SNAPHU` (`filtering_unwrapping`)** | `13,178.3 s` (**`47.58%`**) | `23,985.5 s` (**`70.47%`**) | `20,487.3 s` (**`43.85%`**)* |
| **Peak RSS (GB)** | `4.64` | `5.53` | `5.20` |
| **Peak Scratch (GB)** | `86.88` | `41.58` | `88.16` |
| **Raw Staged SAFE (GB)** | `~18` | `17.12` | `19.04` |
| **GPU Required?** | No | No | No |

*\*Kolkata total wall time reconciles three paused/resumed segments from `stage_events.jsonl` timestamps (`run_09` `10,458.3 s`, `run_10` part 1 `1,173.1 s`, and Stage 2b session 1 `101` pairs @ 2 workers `11,925.2 s`) alongside the raw `MOD-02` consolidated ledger (`23,163.1 s`). Kolkata `run_09`–`run_10` ran single-threaded at `nice -n 10`, which increased coregistration's share relative to `SNAPHU`.*

---

## 3. Cross-City Findings & Honest Limitations

1. **Zero-code-change config portability achieved:** Both Ahmedabad (`EPSG:32643`, descending IW3) and Kolkata (`EPSG:32645`, ascending IW2) completed full `58/61`-epoch `ISCE2 topsStack + SNAPHU + MintPy + MOD-09 + PROD-05` runs with **zero modifications under `src/dhara_drishti/`**.
2. **Pre-inversion connectivity screening is mandatory across cities:** Initial screening points failed full-stack `SNAPHU` connectivity in **all three** cities (Delhi `DEC-19`: `154.8 m` snap; Ahmedabad `DEC-24`: `568.2 m` snap; Kolkata `DEC-25`: `284 m` snap from `56/228` -> `228/228` connected at `avgSpatialCoh = 0.9498`).
3. **Kolkata `B2` sign-audit catch:** The earlier Dec 15 ad-hoc `kolkata_012A_b2_vel_los_mmyr.tif` had an inverted phase sign (verified directly against official COMET `012A_06687_181919.geo.vlos_eur.tif`: `b0` vs `vlos_eur` `r = +0.3078`, `b2_raw` vs `vlos_eur` `r = -0.4689`). Negating (`-1×`) restores **`r = +0.8175`, `ρ = +0.8123`, `RMSE = 2.195 mm/yr`** across `919` `500 m` blocks and places `B0` (`-3.78 mm/yr` block median / `-4.40 mm/yr` stable mean) squarely inside `Thakur et al. (2026)` (`-2.8` to `-5.5 mm/yr`).
4. **Honest `B1` & GNSS limits:** Neither Ahmedabad nor Kolkata (nor Delhi) has overlapping `2021–2022` continuous GNSS (`Grade A` unachieved). Both Ahmedabad and Kolkata match published subsidence **signs and bulk rates**, while extreme single-pixel localized peaks exceeded the strict `1.5×` published-range bound by `1.8 mm/yr` (Kolkata) and `1.8 mm/yr` (Ahmedabad `SW Edge`), honestly recorded as `B1 = FAIL`.
5. **CPU bottleneck universality:** `SNAPHU` phase unwrapping remained the single dominant or co-dominant cost (`43.9%–70.5%` of total runtime) on every city laptop run, confirming the Delhi `PH-06` diagnosis.
6. **Bonus `PROD-06` offline satellite fixture captured:** Kolkata Stage 2a preserved a 3-epoch `128×128` coregistered SLC crop (**`394,218` bytes**, well below the `16 MiB` API cap) with SHA-256 checksums (`kolkata/kolkata_prod06_slc_crop_manifest.json`).
