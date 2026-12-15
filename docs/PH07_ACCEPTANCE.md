# PH-07 Budget Sweeps & Cost-Quality Acceptance Record

**Phase:** `PH-07` (`DEL-05`) | **Status:** `COMPLETED` (`2026-12-15`)  
**City Pilot:** Delhi NCR (Southwest Corridor, Path 27 Ascending, IW2, `61` epochs, `230` dense SBAS pairs)  
**Locked Quality Gate:** [`configs/gates/quality_gate.yaml`](../configs/gates/quality_gate.yaml) (`DEC-12`, unmodified)

---

## 1. Gate Thresholds & Baseline (`B0`) Anchor

`quality_gate.yaml` derives quantitative thresholds directly from the completed Delhi NCR `B0` baseline (`config_hash = 22c362e2e9ebe4c21862fbe077f001bb31e54eb736a0402052645ba3f001c0ef` on WSL2 Linux):
- Stable-ground noise floor: `sigma_stable = 3.8236 mm/yr`
- Required pixel coverage retention vs. `B0`: `>= 85.0%` (`B0` valid UTM pixels: `934,462`)
- Maximum RMSE vs. `B0` (500 m blocks): `<= 6.6912 mm/yr` (`1.75 * sigma_stable`)
- Maximum absolute bias shift vs. `B0`: `<= 2.2941 mm/yr` (`0.60 * sigma_stable`)
- Minimum spatial Pearson correlation (500 m blocks): `>= 0.90`
- Minimum hotspot cluster F1 (`|v| >= 11.4707 mm/yr`, 8-connected `>= 25 px`): `>= 0.85`
- Maximum stable-ground residual noise: `<= 5.7353 mm/yr` (`1.50 * sigma_stable`)
- Independent literature direction check (`B1`, Garg et al. 2022): `PASS`

---

## 2. Full Controlled Sweep Results (`D3-001`–`D3-009`)

All candidate runs executed from identical staged `ISCE2 topsStack` coregistered SLCs (`warm_coreg` start) evaluated with `scripts/run_ph07_sweep_eval.py` (with `--b1-config configs/evaluation/b1_hotspots.yaml` and Delhi/Haryana CGWB CSVs). Full comparison CSV and per-run records are archived in [`docs/evidence/ph07/`](evidence/ph07/).

| Run ID | Varied Lever(s) | Post-Coreg Compute (s) | Delta vs B0 | Peak RSS (GB) | Coverage vs B0 (%) | RMSE vs B0 (mm/yr) | Spatial r (500 m) | Hotspot F1 | Stable Noise (mm/yr) | Gate Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`B0`** | Reference Baseline (`9x3`, `48d`, `snaphu`) | `16,262.23` | `0.00%` | `4.641` | `100.00%` | `0.000` | `1.0000` | `1.0000` | `5.239` | **`BASELINE`** |
| `D3-001` | `max_temporal_days=24` (`117` pairs) | `8,042.27` | `-50.55%` | `6.169` | `99.99%` | `6.064` | `0.8517` | `0.2260` | `12.476` | **`FAIL`** |
| `D3-002` | `max_temporal_days=36` (`174` pairs) | `14,218.30` | `-12.57%` | `4.263` | `99.91%` | `2.949` | `0.9673` | `0.5093` | `7.010` | **`FAIL`** |
| `D3-003` | `multilook_looks=[18, 6]` | `3,492.10` | `-78.53%` | `3.418` | `98.07%` | `4.385` | `0.9164` | `0.4373` | `5.442` | **`FAIL`** |
| `D3-004` | `multilook_looks=[27, 9]` | `1,519.54` | `-90.66%` | `2.672` | `99.36%` | `3.757` | `0.9247` | `0.4948` | `5.464` | **`FAIL`** |
| `D3-005` | `network_strategy=redundant_k` (`176` pairs) | `14,385.04` | `-11.54%` | `4.089` | `99.89%` | `2.918` | `0.9667` | `0.5176` | `7.001` | **`FAIL`** |
| `D3-006` | `network_strategy=sparse_long_baseline` | `55.19` | `N/A` | `0.206` | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` | **`FAIL`** (topology abort) |
| `D3-007` | `pre_unwrap_coherence_min=0.25` | `27,859.58` | `+71.3%` (slower) | `4.920` | `N/A` | `N/A` | `N/A` | `N/A` | `N/A` | **`FAIL`** (`reference_point` mask fail) |
| `D3-008` | `pre_unwrap_coherence_min=0.45` (`24` pairs inspected) | `N/A` | `N/A` | `N/A` | `0.0%` intersection | `N/A` | `N/A` | `N/A` | `N/A` | **`FAIL`** (0.0% `.conncomp` overlap in first 10 pairs) |
| `D3-009` | `unwrapper=tophu`, `tophu_callback=icu`, `goldstein_alpha=0.5` | `5,379.73` | `-66.92%` | `4.256` | `34.02%` | `5.981` | `0.6759` | `0.1512` | `7.364` | **`FAIL`** (coverage, `r`, `F1`, noise) |

- **Pareto Summary:** Non-dominated cost-quality frontier is `['D3-004', 'D3-002', 'D3-005']`; `selected_experiment_id = null` (`No Passing Configuration Found`). **Zero of nine tested `D3` configurations pass the locked gate.**
- **`tophu_icu` Transfer Finding:** The `30.3×` single-pair speedup (`2.84 s` vs. `86.09 s`) on a winter scene (`2021-01-03` vs. `2021-01-15`) required `goldstein_alpha=0.5` in `D3-009` to survive monsoon pairs, cutting post-coregistration compute by `66.92%`, yet conservative ICU region-growing retained only `34.02%` of valid baseline pixels and dropped hotspot `F1` to `0.1512`.

---

## 3. Empirical Stack-Length Scaling (`DEL-05`)

Four subset runs (`N = 15, 30, 45, 61` epochs; `50, 110, 169, 230` pairs) at locked `B0` parameters (`9x3`, `snaphu`) fit empirical post-coregistration power laws (`T_postcoreg ~ N^0.7654`, `T ~ E^0.6965`) with peak RSS remaining between `4.64 GB` and `5.35 GB`:
- Scaling evidence archived in [`docs/evidence/ph07/scaling/scaling_curve_summary.json`](evidence/ph07/scaling/scaling_curve_summary.json) and [`docs/evidence/ph07/scaling/scaling_curve.png`](evidence/ph07/scaling/scaling_curve.png).
- Updated Pareto trade-off plot archived in [`docs/evidence/ph07/figures/cost_quality_pareto.png`](evidence/ph07/figures/cost_quality_pareto.png).
