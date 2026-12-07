# PH-02 dataset and CPU-toolchain evidence

**Snapshot** 2026-12-07. **PH-02 / M2** partial. **DEC-09** proposed.

| Acceptance item | Evidence or remaining dependency |
| --- | --- |
| ASF/CDSE three-city exact inventory | Complete for the audit boxes and 2021-01-01 through 2026-12-07 UTC snapshot. [Burst records](evidence/ph02/bursts.csv) and [gap records](evidence/ph02/gaps.csv) include provider, platform, track and date. |
| COMET-LiCSAR and HyP3 feasibility | COMET polygons and public epoch directories checked. HyP3 public quota and unit costs checked. The team's available balance and B2 job selection require the account owner. |
| Documented CPU stack and WS-A smoke | Prior WSL2 imports/tool checks covered ISCE2 2.6.5, asf_search 14.1.1, burst2safe 2.0.3, sentineleof 0.13.1 and GDAL 3.10.3. Authenticated one-burst SAFE staging passed earlier (128,913,631 bytes). The two-epoch smoke selected four catalog burst IDs and verified the DEM, its XML/VRT, two precise orbits and calibration archive by SHA-256 on Windows. The WSL2 MintPy/SNAPHU installation failed when C: reached zero free bytes and the distro filesystem became read-only. A subsequent `/bin/true` returned I/O error. Real topsStack execution and MintPy CLI verification remain pending. |
| Unwrapping and fallback | Yash owns the SNAPHU/tophu CPU comparison and the fallback check if needed. WS-A will hand off the smoke workspace's verified radar SLCs and geometries. |
| References | Saksham owns DELH/DELI span, alternate GNSS, CGWB coverage and the optional NISAR availability audit. |
| M1 and sign-off | Sohan and Yash posted verification. Shivani posted her hardware receipt and DEC-09 technical approval. Shivani's DEL-01/M1 acknowledgement and Saksham's laptop/DEL-01 receipt remain requested. Final DEC-09/M2 review follows the live smoke and shared evidence. [Issue #1](https://github.com/YashMishra9/Dhara--Drishti/issues/1) |

## Catalog results

Audit AOIs use WGS84 west/south/east/north. Counts below are full-box acquisition dates (ASF / CDSE). The longest interval is between successive full-box dates on a track, using all cataloged platforms. The gap CSV also lists within-platform intervals over 12 days and projects possible missing dates for exact 12-day multiples between observations. A gap may reflect coverage, catalog availability, collection scheduling or a change in platform operations. Catalog footprints establish spatial coverage. The co-registration smoke separately checks adjacent burst compatibility.

| Audit box | Ascending track, dates, max interval | Descending track, dates, max interval |
| --- | --- | --- |
| Delhi NCR [77.00, 28.48, 77.13, 28.62] | 27, 179 / 179, 24 d | 136, 147 / 148, 108 d |
| Kolkata [88.30, 22.47, 88.45, 22.63] | 12, 180 / 180, 24 d | 48, 162 / 163, 36 d |
| Ahmedabad [72.50, 22.95, 72.65, 23.10] | Zero intersecting VV acquisitions returned | 34, 176 / 176, 24 d |

The inventory contains 2,348 ASF and 2,350 CDSE burst records. Secondary partial tracks include descending 107 over Ahmedabad and 150 over Kolkata. ASF also reports one date each for Delhi track 36 and Kolkata track 50, both 2026-03-10. CDSE has no entries with those track labels for these boxes. Retain the source records and inspect these isolated track assignments before using them for processing. The product families, date limits and AOIs are visible in the [audit script](../scripts/audit_ph02_catalogs.py). The checked-in snapshot reused the previous ASF query responses and fetched CDSE live with paginated counts and distinct ID checks. [ASF search](https://docs.asf.alaska.edu/asf_search/searching/) · [CDSE burst API](https://documentation.dataspace.copernicus.eu/APIs/Sentinel-1%20SLC%20Burst.html)

COMET lists two full-box frames for Delhi (`027A_06190_131313`, `136D_06053_131313`) and one for Kolkata (`012A_06687_181919`). Kolkata `150D_06725_151616` intersects only part of the box. No mapped frame intersects the Ahmedabad box. The [frame table](evidence/ph02/licsar_frames.csv) captures portal counts and the [epoch table](evidence/ph02/licsar_epochs.csv) captures 945 dates across four public frame directories. Both the epoch and interferogram listings returned HTTP 200 for all four frames. Portal totals and visible directories can cover different archive partitions. [COMET portal](https://cometarchive.leeds.ac.uk/licsar/LiCSAR_portal.html)

HyP3 Basic publishes 8,000 free credits per user per month. A small B2 Burst InSAR product at 40 m uses one credit for 1–3 burst pairs and five credits for 4–9 pairs. Sign into Vertex and use `GET /user` in the HyP3 Basic API UI to confirm `remaining_credits` for the submitting account. The audit submitted zero jobs. [HyP3 credits and pricing](https://hyp3-docs.asf.alaska.edu/using/credits/) · [HyP3 API](https://hyp3-docs.asf.alaska.edu/using/api/)

## DEC-09 candidate and license review

Keep `asf_search → burst2safe → ISCE2 topsStack → SNAPHU or tophu → MintPy` provisional. Run the tools as external dependencies with their upstream licenses. The SNAPHU distribution README includes evaluation-only terms for the incorporated IG Systems code. Any commercial use or bundling needs review of the applicable component terms. MintPy is GPL-3.0-or-later, ISCE2 Apache-2.0, burst2safe BSD-2-Clause, and tophu BSD-3-Clause or Apache-2.0. The tophu candidate still needs the WS-B comparison. [ISCE2](https://github.com/isce-framework/isce2) · [burst2safe](https://github.com/ASFHyP3/burst2safe) · [SNAPHU distribution README](https://web.stanford.edu/group/radar/softwareandlinks/sw/snaphu/README) · [MintPy](https://github.com/insarlab/MintPy) · [tophu](https://github.com/isce-framework/tophu)

## Resume the WSL2 smoke

Free space on Windows C:, then run `wsl --terminate Ubuntu` and `wsl -d Ubuntu -e /bin/true` in PowerShell. If the command still reports I/O errors, repair or use another healthy WSL2/Linux host. Keep raw outputs on E: with at least 25 GiB free and use the existing Earthdata `~/.netrc` (mode 600).

In Ubuntu, use the existing Micromamba installation and a fresh environment if the failed transaction left the original environment inconsistent.

```bash
export MAMBA_ROOT_PREFIX="$HOME/.local/share/dhara-mamba"
eval "$("$HOME/.local/bin/micromamba" shell hook -s bash)"
micromamba create -y -n dhara-ph02 -c conda-forge python=3.11 isce2=2.6.5 mintpy snaphu gdal
micromamba activate dhara-ph02
cd /mnt/e/Dhara--Drishti-ph02
python -m pip install -e '.[catalog]' burst2safe==2.0.3 sentineleof==0.13.1 tophu
python -m pip check
command -v burst2safe stackSentinel.py smallbaselineApp.py snaphu
python -c 'import asf_search, isce, isceobj, mintpy, tophu'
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
