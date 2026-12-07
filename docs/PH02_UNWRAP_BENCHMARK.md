# PH-02 Unwrapping CPU Comparison: `SNAPHU` vs. `tophu` (`WS-B`)

**Date:** 2026-12-07 | **Owner:** Yash Mishra (`WS-B`) | **Status:** `VERIFIED` (Synthetic Masked GeoTIFF Benchmark in WSL2 `dhara-insar`; Real Two-Burst Sentinel-1 Pair Pending Staged SLC Handoff)

This report records the `PH-02` CPU comparison of unwrapping backends required by [PH02_ACCEPTANCE.md](PH02_ACCEPTANCE.md) and [DOC04_IMPLEMENTATION_PLAN.md](DOC04_IMPLEMENTATION_PLAN.md) (`ARCH-Q2` / `UNR-11` / `DEC-09`).

---

## 1. Execution Environment & Command

* **Environment:** Ubuntu WSL2 (`Linux-6.18.58.1-microsoft-standard-WSL2-x86_64`), Python `3.11.17`, `6` physical / `12` logical cores, ~`7.38 GiB` WSL2 host RAM (`7,921,750,016` bytes).
* **Measured Packages:** `snaphu 0.4.1` (`SNAPHU v2.0.7`), `tophu 0.2.1`, `rasterio 1.4.3`, `GDAL 3.10.3`, `numpy 1.26.4`, `scipy 1.17.1`, `psutil 7.2.2`.
* **Reproducible Script:** [benchmark_ph02_unwrap.py](../scripts/benchmark_ph02_unwrap.py)
* **Raw Telemetry JSON:** [unwrap_benchmark.json](evidence/ph02/unwrap_benchmark.json)

```bash
PYTHONPATH=src python scripts/benchmark_ph02_unwrap.py --sizes 256,512,1024 \
  --json-out docs/evidence/ph02/unwrap_benchmark.json
```

---

## 2. Benchmark Design

* **Input Rasters:** Masked `float32` coherence + `complex64` wrapped GeoTIFFs (`EPSG:32643`) containing a multi-fringe subsidence field (localized `-14.0 rad` and `-8.5 rad` Gaussian bowls plus linear ramp), background coherence around `0.78`, a low-coherence patch (`0.22`), and coherence-coupled phase noise (`pre_unwrap_coherence_min = 0.1`, target evaluation mask `coh >= 0.35`).
* **Backends Compared (all profiled with `MOD-02` `profile_stage`):**
  1. `snaphu_py`: `unwrap_raster_with_snaphu()` (`snaphu-py 0.4.1` / `SNAPHU v2.0.7`, MCF smooth cost).
  2. `tophu_snaphu`: `unwrap_raster_with_tophu(..., callback="snaphu", downsample_factor=(2, 2))` (multiscale `tophu 0.2.1` + `snaphu-py`).
  3. `tophu_icu`: `unwrap_raster_with_tophu(..., callback="icu", downsample_factor=(2, 2))` (permissive `Apache-2.0`/`BSD-3-Clause` multiscale `ICUUnwrap`).
* **Tiling:** `ntiles=(1, 1)` at `256x256`; `ntiles=(2, 2)` at `512x512` and `1024x1024`.

---

## 3. Measured CPU Results

| Grid Size | Pixels | Backend | Status | Wall (s) | CPU (s) | Peak RSS (MB) | Target Retention (%) | RMSE (rad) | P95 Abs Err (rad) | Peak Err (rad) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `256x256` | `65,536` | `snaphu_py` | `COMPLETED` | `0.1864` | `0.10` | `123.25` | `100.00` | `0.0416` | `0.0816` | `0.0667` |
| `256x256` | `65,536` | `tophu_snaphu` | `COMPLETED` | `2.6322` | `1.88` | `275.52` | `100.00` | `0.0978` | `0.0816` | `0.0667` |
| `256x256` | `65,536` | `tophu_icu` | `COMPLETED` | `0.1085` | `0.22` | `266.08` | `100.00` | `0.0416` | `0.0816` | `0.0667` |
| `512x512` | `262,144` | `snaphu_py` | `COMPLETED` | `0.9688` | `0.93` | `327.65` | `100.00` | `0.0425` | `0.0815` | `0.0050` |
| `512x512` | `262,144` | `tophu_snaphu` | `COMPLETED` | `0.6783` | `1.53` | `458.89` | `100.00` | `0.0425` | `0.0815` | `0.0050` |
| `512x512` | `262,144` | `tophu_icu` | `COMPLETED` | `0.2142` | `0.35` | `360.17` | `100.00` | `0.0425` | `0.0815` | `0.0050` |
| `1024x1024` | `1,048,576` | `snaphu_py` | `COMPLETED` | `6.3144` | `6.30` | `560.96` | `100.00` | `0.0422` | `0.0814` | `0.0198` |
| `1024x1024` | `1,048,576` | `tophu_snaphu` | `COMPLETED` | `3.8807` | `13.13` | `1052.65` | `100.00` | `0.0422` | `0.0814` | `0.0198` |
| `1024x1024` | `1,048,576` | `tophu_icu` | `COMPLETED` | `0.2874` | `0.70` | `645.45` | `100.00` | `0.0423` | `0.0814` | `0.0198` |

---

## 4. Technical & Licensing Takeaways for `DEC-09`

1. **Runtime Scaling (`1024x1024`):**
   * `tophu_icu` finished in **`0.2874 s`** wall-clock (**~22x faster** than `snaphu_py` at `6.3144 s`, and **9x fewer CPU-seconds**) with virtually identical phase accuracy (`0.0423 rad` vs. `0.0422 rad` RMSE).
   * `tophu_snaphu` improved wall-clock time at `512x512` (`0.6783 s` vs. `0.9688 s`) and `1024x1024` (`3.8807 s` vs. `6.3144 s`), at the cost of higher multi-tile CPU seconds (`13.13 s`) and peak RSS (`1052.65 MB` vs. `560.96 MB`).
   * At small `256x256` grids, multiscale setup overhead penalized `tophu_snaphu` (`2.6322 s`, slightly higher RMSE `0.0978 rad`).
2. **Adapter Integration Finding Fixed in `MOD-05`:**
   * Both `snaphu 0.4.1` and `tophu 0.2.1` lack CLI `__main__` entrypoints (`python -m snaphu` / `python -m tophu`), and conda-forge `isce3` builds (`0.24.4`/`0.25.7`) lack `isce3.unwrap.snaphu`.
   * [unwrap.py](../src/dhara_drishti/interferometry/unwrap.py) now implements both `unwrap_raster_with_tophu()` (supporting permissive `callback="icu"` and `snaphu-py` fallback) and `unwrap_raster_with_snaphu()`, and prioritizes ISCE2 `topsStack/unwrap.py` or Python APIs cleanly without invoking nonexistent CLI entrypoints.
3. **Important Scope Caveat:**
   * This benchmark evaluates synthetic noisy urban subsidence GeoTIFFs, **not** a real staged Sentinel-1 two-burst radar pair with layover/shadow/unconnected urban corridors. Final baseline (`B0`) vs. `tophu` acceptance still requires running on real co-registered Sentinel-1 bursts once Earthdata-staged `PH-02`/`PH-03` SLCs are available.
   * For permissive downstream licensing (`UNR-11`), `tophu` (`ICUUnwrap`) avoids SNAPHU's evaluation-only IG Systems terms while keeping peak RSS under ~`650 MB` at `1024x1024`.
