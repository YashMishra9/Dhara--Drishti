# PH-02 dataset and CPU-toolchain evidence

**Snapshot** 2026-12-07. **PH-02 / M2** partial. **DEC-09** proposed.

| Acceptance item | Evidence or remaining dependency |
| --- | --- |
| ASF/CDSE three-city exact inventory | Complete for the audit boxes and 2021-01-01 through 2026-12-07 UTC snapshot. [Burst records](evidence/ph02/bursts.csv) and [gap records](evidence/ph02/gaps.csv) include provider, platform, track and date. |
| COMET-LiCSAR and HyP3 feasibility | COMET polygons and public epoch directories checked. HyP3 public quota and unit costs checked. An authenticated read-only balance check returned 8,000 remaining credits on the local Earthdata account. B2 job selection stays with the team. |
| Documented CPU stack and WS-A smoke | **Passed.** WSL2 recovered on E:. The existing ISCE2 2.6.5, topsStack, asf_search 14.1.1, burst2safe 2.0.3, sentineleof 0.13.1 and GDAL 3.10.3 were reused. The repaired environment passed `pip check`. MintPy 1.6.4 and standalone SNAPHU 2.0.7 passed CLI startup checks. The real two-epoch, two-burst CPU smoke generated and validated both merged radar SLCs, common geometry and NESD offsets. [Smoke evidence](evidence/ph02/cpu_smoke.json) |
| Unwrapping and fallback | **Verified (`PR #16`, `PR #17`, `PR #19`, `PR #20`).** Standalone `SNAPHU 2.0.7` and `tophu 0.2.1` passed synthetic `64`–`1024` benchmarks ([benchmark](PH02_UNWRAP_BENCHMARK.md)), and `WS-B` completed real two-epoch Sentinel-1 unwrapping (`snaphu-py` vs. `tophu_icu` `r=0.9960` / UTM `r=0.9968`, `tophu_snaphu` `r=0.9999`) + `MintPy` `EPSG:32643` export & `MOD-08 grid_from_manifest()` ingestion ([real-pair handoff](PH02_REAL_PAIR_HANDOFF.md) · [JSON](evidence/ph02/real_pair_handoff.json)). |
| References | **Resolved for `PH-02` (`WS-C`).** Complete live `UNR-09` GNSS/CORS (`DELH` 14 rows 2023–2025, `0` rows 2021–2022; `DELI` California; `DLHI` 7 rows 2021-09; `LIAA` ends 2021-02; `KOLK` 404; Gandhinagar campaign-only), `UNR-13` NISAR `GUNW` ASF query (`45` Delhi SW, `21` Kolkata, `26` Ahmedabad; 2026-10-20..2026-12-01), and `UNR-10` CGWB well-density & NWDP open-access audit ([JSON](evidence/ph02/cgwb_well_audit.json) · [CSV](evidence/ph02/cgwb_stations_in_boxes.csv)) are complete. Optional `X1` (Bhoonidhi S-band) and `X2` (CGWB attribution) remain strictly post-core (`PH-09`, `DEC-14`). [WS-C GNSS/NISAR record](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685) |
| M1 and sign-off | Sohan (`WS-A`, Windows + WSL2), Yash (`WS-B`, Windows + WSL2), and Saksham (`WS-C`, Windows `89fa479` `30/30` config/telemetry incl. loopback, `pip check`, `hardware_snapshot.py`) passed all `PH-01` CPU checks. Shivani (`WS-D`) posted `DEL-01`, `pip check`, `hardware_snapshot.py`, `25/25` `test_config.py`, and `3/4` `test_telemetry.py` (loopback hit sandbox `[WinError 10013]`). Pending active-team approval of `DEC-18 [PROPOSED]` (`M1` loopback verification reassignment to `WS-C` + acceptance exception) and formal `DEC-09` / `M1` / `M2` sign-off. [WS-C receipt and approval](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590565941) ? [WS-A approval](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7590776731) ? [Merged DEC-18 proposal](https://github.com/YashMishra9/Dhara--Drishti/pull/25) · [Shivani receipt](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7490107367) |

## Catalog results

Audit AOIs use WGS84 west/south/east/north. Counts below are full-box acquisition dates (ASF / CDSE). The longest interval is between successive full-box dates on a track, using all cataloged platforms. The gap CSV also lists within-platform intervals over 12 days and projects possible missing dates for exact 12-day multiples between observations. A gap may reflect coverage, catalog availability, collection scheduling or a change in platform operations. Catalog footprints establish spatial coverage. The co-registration smoke separately checks adjacent burst compatibility.

| Audit box | Ascending track, dates, max interval | Descending track, dates, max interval |
| --- | --- | --- |
| Delhi NCR [77.00, 28.48, 77.13, 28.62] | 27, 179 / 179, 24 d | 136, 147 / 148, 108 d |
| Kolkata [88.30, 22.47, 88.45, 22.63] | 12, 180 / 180, 24 d | 48, 162 / 163, 36 d |
| Ahmedabad [72.50, 22.95, 72.65, 23.10] | Zero intersecting VV acquisitions returned | 34, 176 / 176, 24 d |

The inventory contains 2,348 ASF and 2,350 CDSE burst records. Secondary partial tracks include descending 107 over Ahmedabad and 150 over Kolkata. ASF also reports one date each for Delhi track 36 and Kolkata track 50, both 2026-03-10. CDSE has no entries with those track labels for these boxes. Retain the source records and inspect these isolated track assignments before using them for processing. The product families, date limits and AOIs are visible in the [audit script](../scripts/audit_ph02_catalogs.py). The checked-in snapshot reused the previous ASF query responses and fetched CDSE live with paginated counts and distinct ID checks. [ASF search](https://docs.asf.alaska.edu/asf_search/searching/) · [CDSE burst API](https://documentation.dataspace.copernicus.eu/APIs/Sentinel-1%20SLC%20Burst.html)

COMET lists two full-box frames for Delhi (`027A_06190_131313`, `136D_06053_131313`) and one for Kolkata (`012A_06687_181919`). Kolkata `150D_06725_151616` intersects only part of the box. No mapped frame intersects the Ahmedabad box. The [frame table](evidence/ph02/licsar_frames.csv) captures portal counts and the [epoch table](evidence/ph02/licsar_epochs.csv) captures 945 dates across four public frame directories. Both the epoch and interferogram listings returned HTTP 200 for all four frames. Portal totals and visible directories can cover different archive partitions. [COMET portal](https://cometarchive.leeds.ac.uk/licsar/LiCSAR_portal.html)

HyP3 Basic publishes 8,000 free credits per user per month. A small B2 Burst InSAR product at 40 m uses one credit for 1–3 burst pairs and five credits for 4–9 pairs. The local Earthdata account's authenticated `GET /user` returned HTTP 200 and `remaining_credits: 8000` on 2026-12-07. The audit submitted zero jobs. [HyP3 credits and pricing](https://hyp3-docs.asf.alaska.edu/using/credits/) · [HyP3 API](https://hyp3-docs.asf.alaska.edu/using/api/)

## DEC-09 candidate and license review

PR #16 integrated the WS-B synthetic CPU comparison of standalone SNAPHU and tophu callbacks. PR #17 integrated merged-SLC pair support. PRs #19 and #20 subsequently verified real two-epoch unwrapping and MintPy handoff. The CPU research route and upstream license conditions are documented below. Formal confirmation remains pending. [Benchmark](PH02_UNWRAP_BENCHMARK.md) · [WS-B disposition](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7493582761)

The recovered WSL2 host verified the CPU tools and the local HyP3 balance. The four planned burst TIFFs and two extractor XMLs were retrieved via authenticated ASF byte ranges after the initial combined staging attempt failed. The recovery checked range bounds and lengths and reused matching existing partial files. `burst2safe` 2.0.3's `local2safe` assembled the same two planned epochs using explicit PROJ/GDAL data directories. Each SAFE contains 16 checksum-verified files. The 2021-01-03 SAFE is 307,083,211 bytes and the 2021-01-15 SAFE is 307,082,733 bytes. The resumed smoke verified both local checkpoints.

The initial topsStack invocation completed steps 01–06 and stopped at step 07 because `looks.py` was missing from PATH. The same workspace completed steps 07–13 after adding the installed ISCE2 applications directory. Both merged radar SLCs and the lat/lon/height/LOS geometry are 25,389 × 2,847. A 256 × 128 read sample found 1,731 finite nonzero SLC samples inside the AOI in each epoch. The secondary perpendicular baseline is −17.41 m. Estimated NESD azimuth/range shifts are −0.000250 / −0.072799 pixels. Post-resampling residuals are recorded below.

The physical E: volume stayed above 25 GiB throughout sampled processing and reached a minimum of 40,384,659,456 free bytes. The minimum sampled free space on C: during the co-registration restart was 5,385,437,184 bytes. The [receipt](evidence/ph02/cpu_smoke.json) records the failed initial stage and successful resumed stages separately. Local handoff is under `outputs/ph02/attempts/a4bb104af10a44eb8a13eb41c937ec3c/tops`, with `merged/SLC`, `merged/geom_reference`, `merged/baselines` and `coreg_stack_manifest.json`.

Keep `asf_search → burst2safe → ISCE2 topsStack → SNAPHU or tophu → MintPy` as the `DEC-09` stack (`snaphu` locked for `B0` per `DEC-15`, with `tophu` verified as a permissive `Apache-2.0`/`BSD-3-Clause` candidate on both synthetic rasters and the real Sentinel-1 pair in [PH02_REAL_PAIR_HANDOFF.md](PH02_REAL_PAIR_HANDOFF.md)). Run external binaries with their upstream licenses; the SNAPHU distribution README includes evaluation-only terms for incorporated IG Systems code, requiring license review before any commercial redistribution. Awaits formal active-team `DEC-09` confirmation and `M2` closure alongside `DEC-18`. [ISCE2](https://github.com/isce-framework/isce2) · [burst2safe](https://github.com/ASFHyP3/burst2safe) · [SNAPHU distribution README](https://web.stanford.edu/group/radar/softwareandlinks/sw/snaphu/README) · [MintPy](https://github.com/insarlab/MintPy) · [tophu](https://github.com/isce-framework/tophu)

## Residual offset QC

WS-A completed the post-resampling check on the existing 2021-01-03 and 2021-01-15 merged SLCs. The [QC script](../scripts/check_ph02_residual_offsets.py) sampled a 128-pixel radar grid within the audit AOI. It correlated log-amplitude chips within ±4 pixels and fitted each interior peak at subpixel resolution. It accepted 22 of 236 candidate windows after screening for valid pixels, interior peaks, and normalized correlation ≥0.35. Median secondary-minus-reference residuals were +0.0040 px azimuth and −0.0156 px range. The 95th percentiles of absolute residuals were 0.0410 and 0.0432 px, respectively. All 22 accepted windows were subpixel on both axes. The result applies to the accepted windows. The CSV retains rejected centers with blank estimates. The reconciled smoke receipt records the measured summary, original pending status, original manifest SHA-256, and CSV SHA-256. Replaying the measurement on the same merged radar products reproduced the CSV summary. New topsStack runs record diagnostics for each secondary at the end of the profiled MOD-04 stage. A pair with no usable windows is reported as inconclusive. The correlation cutoff screens chips for measurement quality. It does not set a deformation quality gate. [Per-window evidence](evidence/ph02/residual_offsets.csv)

## Resume the WSL2 smoke

Ubuntu now runs from `E:\WSL\Ubuntu\ext4.vhdx` (WSL version 2). Keep raw outputs on E: with at least 25 GiB free, monitor both physical host volumes, and use the existing Earthdata `~/.netrc` (mode 600).

In Ubuntu, activate the repaired Micromamba environment and expose the installed topsStack tools.

```bash
export MAMBA_ROOT_PREFIX="$HOME/.local/share/dhara-mamba"
eval "$("$HOME/.local/bin/micromamba" shell hook -s bash)"
micromamba activate dhara-mod03
cd /mnt/e/Dhara--Drishti-ph02
isce_apps="$(python -c 'import sysconfig; print(sysconfig.get_path("purelib") + "/isce/applications")')"
export PATH="$CONDA_PREFIX/share/isce2/topsStack:$isce_apps:$HOME/.local/share/dhara-ph02-extra/ubuntu/usr/bin:$PATH"
export PYTHONPATH="$PWD/src:$CONDA_PREFIX/share/isce2"
export PROJ_DATA="$CONDA_PREFIX/share/proj" GDAL_DATA="$CONDA_PREFIX/share/gdal"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pip check
command -v burst2safe stackSentinel.py smallbaselineApp.py snaphu
python -c 'import asf_search, isce, isceobj, mintpy'
stackSentinel.py --help
smallbaselineApp.py --help
```

If `stackSentinel.py` is missing from PATH, use the matching ISCE2 release:

```bash
git clone --depth 1 --branch v2.6.5 https://github.com/isce-framework/isce2.git "$HOME/isce2-v2.6.5"
export PATH="$HOME/isce2-v2.6.5/contrib/stack/topsStack:$PATH"
stackSentinel.py --help
```

Run the bounded two-epoch check:

```bash
inputs=/mnt/e/Dhara--Drishti-ph03/configs/proposals/delhi_ncr
assets=/mnt/e/Dhara--Drishti-mod03/outputs/delhi_candidate_assets
python scripts/smoke_ph02_coreg.py "$inputs/city.yaml" "$inputs/inputs.proposed.json" \
  outputs/ph02 --orbit-dir "$assets/orbits" --calibration-dir "$assets"
```

This test selects 2021-01-03 and 2021-01-15 only, with IW2 VV burst IDs 056011 and 056012. Evidence is written under `outputs/ph02/attempts/`: input checksums, stage telemetry, topsStack logs, and the validated acquisition/baseline records on success. The test covers staging and co-registration. Send the validated radar geometry and SLC paths to WS-B for the unwrapping and MintPy handoff.

## Reference and CGWB well-density audit

### India-WRIS TLS diagnosis and canonical NWDP resolution

Strict Python TLS checks (`certifi` / OpenSSL) fail on `https://indiawris.gov.in/` (`CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`) because the server omits the `Sectigo Public Server Authentication CA DV R36` intermediate CA in its TLSv1.3 handshake (`https://indiawris.gov.in/swagger-ui/index.html` also returns HTTP 404). Windows OS trust / AIA chasing resolves `https://indiawris.gov.in/wris/` to HTTP 200. Without bypassing TLS verification, the reproducible programmatic endpoint is **NWIC National Water Data Portal** (`https://nwdp.nwic.gov.in`, CKAN API `/api/3/action/package_search`), operated by the same ministry/agency (**NWIC, Ministry of Jal Shakti**) serving official **CGWB** CSVs (`organization: CGWB`, `license_id: other-open`, `Other (Open)`, [Copyright Policy](https://nwdp.nwic.gov.in/footer/copyrightPolicy) allowing free reproduction with attribution). Both `certifi` and OS trust stores verify `nwdp.nwic.gov.in` natively with HTTP 200. Live probes, raw CSV byte counts, and SHA-256 digests are generated by [audit_ph02_cgwb.py](../scripts/audit_ph02_cgwb.py) into [cgwb_well_audit.json](evidence/ph02/cgwb_well_audit.json) and [cgwb_stations_in_boxes.csv](evidence/ph02/cgwb_stations_in_boxes.csv).

### Verified CGWB well availability and density (`2021–2025` NWDP exports)

| City / Audit Box | Manual Quarterly `2021–2025` (Stations / Unique Coords / Density) | Manual Active `2021–2022` (Stations / Density) | Telemetry 6-Hourly `2021–2025` (Stations / Span / 2021–22 Overlap) | Metro Context Box (`Stations` / `Density`) | Key Coverage & Data-Quality Limitations |
| --- | --- | --- | --- | --- | --- |
| **Delhi NCR SW Pilot** `[77.00, 28.48, 77.13, 28.62]` (`196.78 km^2`) | `10` / `10` (`5.08 / 100 km^2`, `DL`; `0` `HR`) | **`10`** (`5.08 / 100 km^2`, `60` obs `2021-01-10..2022-11-30`) | `9` (`4.57 / 100 km^2`, `DL`; `31,706` obs `2022-11-24..2025-12-11`; `6` in Nov–Dec 2022) | `[76.84, 28.40, 77.35, 28.88]` (`2,644.59 km^2`): Manual `DL+HR` `127` / `124` coords (`4.80`); Telemetry `DL` `91` (`3.44`) | DL manual ends Nov 2022 (`2026–2030` CSV 243 B header-only) and transitions to 6-hourly telemetry in late 2022/2023. Telemetry series require spike/outlier screening before differencing (e.g. `Bakoli Deep Pz` step jumps). |
| **Ahmedabad Audit** `[72.50, 22.95, 72.65, 23.10]` (`254.89 km^2`) | `4` / `4` (`1.57 / 100 km^2`, `GJ`) | **`3`** (`1.18 / 100 km^2`, `12` obs `2021-01-10..2022-11-30`) | `2` (`0.78 / 100 km^2`, `GJ`; `5,240` obs `2023-04-07..2025-11-13`; **`0` in 2021–2022**) | `[72.45, 22.90, 72.70, 23.15]` (`708.03 km^2`): Manual `7` / `5` coords (`0.99`); Telemetry `7` / `6` coords (`0.99`) | Sparser CGWB coverage inside compact box: `Vatwa Pz-I` and `Pz-III` are ~80 m apart, leaving only 2 distinct spatial clusters in 2021–2022 (`Vastrapur` starts 2023-05-30). `Bopal_Pz_I/II/III` + `Sanathal`/`Ode_3` lie just outside in metro box; Gujarat SW/GW Dept (`NWDP` 6-hourly telemetry) is an optional supplement if `2023+` wells are needed in `PH-08`/`PH-09`. |
| **Kolkata Audit** `[88.30, 22.47, 88.45, 22.63]` (`272.83 km^2`) | `39` / `39` (`14.29 / 100 km^2`, `WB`) | **`17`** (`6.23 / 100 km^2`, `44` obs `2021-01-10..2022-11-30`) | `2` (`0.73 / 100 km^2`, `WB`; `3,903` obs `2023-01-03..2025-12-31`; **`0` in 2021–2022**) | `[88.25, 22.42, 88.50, 22.68]` (`738.92 km^2`): Manual `59` / `57` coords (`7.98`); Telemetry `3` (`0.41`) | District rename `"Calcutta"` → `"KOLKATA"` in 2023 introduced renamed/`*_1` station IDs near existing piezometers (e.g. `Command Hospital` & `Dum Dum_1` share `22.5303, 88.3286`). Manual WB stops May 2023 in the 2021–2025 file. |

- **Scientific disposition for `MOD-08` / `MOD-09` (`X2`):** Delhi NCR and Kolkata meet `check_cgwb_correlation()` spatial minimums natively on `2021–2022` manual quarterly data (`10` and `17` wells); Ahmedabad hits the strict `N = 3` station minimum (`1.18 / 100 km^2`, 2 spatial clusters) on manual quarterly data, motivating wider metro-box bounds (`[72.45, 22.90, 72.70, 23.15]`, `N = 6` stations) or Gujarat SW/GW state-agency cross-check if `PH-09` `X2` is executed. Per `DEC-14`, `CGWB` remains optional post-core attribution (`PH-09`) and non-blocking for `PH-02` `M2` closure.

