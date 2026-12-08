# PH-02 Real Two-Epoch Sentinel-1 Handoff (`2021-01-03` × `2021-01-15`, `WS-B`)

**Date:** 2026-12-08 | **Owner:** Yash Mishra (`WS-B`) | **Status:** `VERIFIED` (Real Sentinel-1 Processing; Not Multi-Year Scientific Velocity Validation)

This report records the end-to-end execution of the real two-epoch Sentinel-1 Delhi smoke stack (`2021-01-03` × `2021-01-15`, track `27` ascending, `IW2` VV bursts `056011` and `056012`) through **ASF burst staging → `ISCE2 topsStack` → `MOD-05` (`SNAPHU` and `tophu`) → `MOD-06` (`MintPy` geocoding + `EPSG:32643` UTM GeoTIFF export) → `MOD-08` (`grid_from_manifest`)**.

---

## 1. Environment, Inputs, & Provenance

* **Host & WSL2 Runtime:** Ubuntu WSL2 (`Lelouch`, `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64`), configured `8 GB` RAM / `4 GB` swap, ~`948 GiB` free ext4 storage.
* **Verified Toolchain (`dhara-insar`, Python `3.11.17`):** `isce2 2.6.3`, `mintpy 1.6.4`, `tophu 0.2.1`, `snaphu 0.4.1` (`SNAPHU v2.0.7`), `burst2safe 2.0.3`, `asf_search 14.1.1`, `rasterio 1.4.3`, `h5py 3.13.0`, `GDAL 3.10.3`.
* **Real Inputs:**
  * Bursts: `S1_056011_IW2_20210103T125528_VV_D83B-BURST`, `S1_056012_IW2_20210103T125531_VV_D83B-BURST`, `S1_056011_IW2_20210115T125527_VV_E749-BURST`, `S1_056012_IW2_20210115T125530_VV_E749-BURST`.
  * DEM & Auxiliaries: Checksum-pinned Copernicus GLO-30 + EGM2008 (`3996 x 2232` WGS84 DEM), `S1A_AUX_CAL`, and both `AUX_POEORB` orbit files ([sources.json](../configs/proposals/delhi_ncr/sources.json)).
* **Raw Telemetry JSON:** [real_pair_handoff.json](evidence/ph02/real_pair_handoff.json).

---

## 2. Co-Registration (`ISCE2 topsStack`, Attempt `0e31c4fb2dea436ca470cb9f8d781763`)

* **Merged Radar Dimensions:** `25,389 x 2,847` (`SLC.full`), multilooked `9x3` geometry (`949 x 2821` in `merged/geom_reference/*.rdr`).
* **Measured Baseline & NESD:** `Bperp = -17.4117 m`; NESD azimuth `-0.000250 px`, range `-0.072799 px`.
* **Measured Cost (`MOD-02`):** `tops_stack` wall **`386.4608 s`**, CPU **`707.62 s`**, Peak RSS **`1,176.46 MB`**, Peak scratch **`8.7835 GB`** (`614 MB` staged SAFEs).

---

## 3. Real-Pair `MOD-05` (`SNAPHU` vs. `tophu`) & `MOD-06` (`MintPy`) Measurements

All three runs consumed the identical co-registered `tops` stack at `(9, 3)` looks (`949 x 2821` radar grid → `1486 x 2586` `EPSG:32643` UTM GeoTIFFs at `38.7115 m` posting, `geometry="LOS"`, `units="mm/yr"`, `nodata="nan"`, `velocity_std = NaN` for 2 epochs):

| Variant | Unwrapper | Stage 1 IFG+Coh Wall / RSS | Stage 2 Unwrap Wall / CPU / Peak RSS | Stage 3 `MOD-06` (`MintPy`) Wall / Peak RSS | Valid UTM Pixels (`/ 3,842,796`) | Median `coh` | Phase Agreement vs. `snaphu` (`coh >= 0.4`, `918,825 px`) |
|---|---|---:|---:|---:|---:|---:|---|
| `snaphu` | `snaphu-py` (`v2.0.7`) | `6.0172 s` / `844.09 MB` | `86.0893 s` / `87.55 s` / `1521.06 MB` | `14.3642 s` / `923.51 MB` | `1,352,924` | `0.4371` | Reference (`B0` unwrapper) |
| `tophu_icu` | `tophu 0.2.1` (`ICUUnwrap`) | `5.5007 s` / `1002.28 MB` | **`2.8414 s`** / `3.47 s` / `1080.20 MB` | `16.3643 s` / `1457.88 MB` | `1,380,469` | `0.4364` | **`99.88%`** within $\pi$ rad, `RMSE = 0.3270 rad`, `r = 0.9960` |
| `tophu_snaphu` | `tophu 0.2.1` (`snaphu-py`) | `8.7759 s` / `1505.04 MB` | `90.4298 s` / `106.30 s` / `2261.33 MB` | `14.5244 s` / `1498.80 MB` | `1,380,469` | `0.4364` | **`99.99%`** within $\pi$ rad, `RMSE = 0.0528 rad`, `r = 0.9999` |

* **UTM `EPSG:32643` Cross-Check (`1,352,924` common valid pixels) & `MOD-08`:** Both `tophu_icu` (`r = 0.9968`) and `tophu_snaphu` (`r = 0.9999`) agree tightly with `snaphu` (`0.00 mm/yr` median diff), and `MOD-08 grid_from_manifest()` ingests all three outputs at `(1486, 2586)`, `EPSG:32643`.

---

## 4. Technical Bugs Found & Fixed During Real Execution

1. **`MintPy` ISCE Metadata Sidecars & Config Wiring:**
   * `MintPy` `prep_isce.py` requires `.xml` ISCE metadata sidecars (`filt_fine.unw.xml`, `filt_fine.cor.xml`, `filt_fine.unw.conncomp.xml`) and `mintpy.load.baselineDir`, plus matching multilooked `geom_reference/*.rdr` files (`hgt.rdr` vs. full-res `hgt.rdr.full`). Fixed in [unwrap.py](../src/dhara_drishti/interferometry/unwrap.py) and [inversion.py](../src/dhara_drishti/deformation/inversion.py).
2. **`MintPy 1.6.4` 2-Epoch (1-Pair) Structural Constraint:**
   * Upstream `MintPy 1.6.4`'s `modify_network`, `ifgram_inversion`, and `timeseries2velocity` crash on a single interferogram (`1-D` `coherenceSpatialAvg.txt` and rank-deficient `(2,2)` temporal regression matrix). [velocity.py](../src/dhara_drishti/deformation/velocity.py) now runs `smallbaselineApp.py --dostep load_data` + `reference_point.py`, writes explicit 2-epoch `velocity.h5` (`m/year`, `velocityStd = NaN`), and finishes through `geocode.py` + `save_gdal.py` + `gdalwarp -t_srs EPSG:<utm_epsg>`. Multi-epoch stacks (`>= 3` epochs for `PH-04 B0`) run full `smallbaselineApp.py` cleanly.
3. **`gdalwarp` Self-Overwrite Guard (`velocity.py`):**
   * Reprojecting existing `.tif` sidecar files (`geo_velocityStd.tif`) previously reused the source filename. Warped sidecars now write cleanly to `*_epsg<utm>.tif`.

---

## 5. Honest Scope Caveat

* This verifies **real Sentinel-1 ingestion, `ISCE2 topsStack`, `MOD-05` (`SNAPHU`/`tophu`), `MOD-06` (`MintPy`), UTM geocoding, NoData preservation, and `MOD-08` ingestion**.
* A **single 12-day pair (`2021-01-03` → `2021-01-15`)** without atmospheric correction or multi-epoch regression (`velocity_std = NaN`) is **not** a scientifically validated subsidence velocity map. Multi-epoch `PH-04 B0` (`61` epochs) plus `WS-C` (`MOD-08`) checks remain required before any physical deformation claim.
