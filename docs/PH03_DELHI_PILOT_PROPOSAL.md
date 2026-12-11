# PH-03 Delhi NCR pilot proposal

**Accepted and staged under DEC-10.** This document preserves the 2026-12-07 proposal and historical staging commands. See [PH-03 acceptance](PH03_ACCEPTANCE.md) for the locked configuration, approvals and verified full-pilot receipt.

## Satellite inventory

- **AOI:** WGS84 west/south/east/north `[77.00, 28.48, 77.13, 28.62]`. Output comparison CRS is UTM 43N, EPSG:32643.
- **Acquisitions:** Sentinel-1A IW SLC bursts, VV, ascending relative orbit **27**. Use contiguous IW2 bursts **027_056011_IW2** and **027_056012_IW2** from the same absolute orbit per epoch. Their catalog polygons jointly cover the entire AOI in every selected acquisition.
- **Dates:** Inclusive search window 2021-01-01 through 2022-12-31. Complete observed catalog for the chosen footprint has **61 epochs**, **122 burst granules**, and **60 successive 12-day intervals**. First/last acquisitions are 2021-01-03 and 2022-12-24. The same AOI on descending path 136 has 48 complete epochs and a longest interval of 108 days in this window.
- **Window trade-off:** The same ascending footprint has 59 epochs in 2023?2024, two 24-day intervals and seven DELH solution rows. The 2021?2024 combination has 120 epochs and 36.71 GB of catalog burst bytes. The proposed 2021?2022 window gives uniform cadence and lower laptop staging cost, at the cost of DELH temporal overlap.
- **Secondary footprint probes:** In separately proposed boxes for 2021-01-01 through 2026-12-07, Ahmedabad (`[72.50, 22.95, 72.65, 23.10]`) had 176 complete descending VV epochs on path 34, with a longest interval of 24 days. Kolkata (`[88.30, 22.47, 88.45, 22.63]`) had 180 complete ascending VV epochs on path 12 (24-day max) and 162 descending epochs on path 48 (36-day max). Delhi in 2025?2026 had 59 complete ascending path-27 epochs (12-day max) and 56 descending path-136 epochs (24-day max). These representative-box queries measure geometric coverage and observed cadence. Their AOIs, date windows and same-platform burst sets require separate review before use.
- **Size:** ASF reports 18,659,086,992 bytes across selected bursts. Use a proposed acquisition free-space floor of 25 GiB. Actual SAFE, scratch and retained sizes require pilot measurement. The local workspace had about 54 GiB free at preparation time.
- **Baseline proposal:** Single-track LOS, conventional dense SBAS with standard posting and a stable reference outside the documented deformation zones. Exact coherence screening, posting, and baseline thresholds follow toolchain and reference review. Use the existing unlocked quality-gate template until PH-06.

The [candidate city config](../configs/proposals/delhi_ncr/city.yaml), [exact staging plan](../configs/proposals/delhi_ncr/inputs.proposed.json), and [epoch table](../configs/proposals/delhi_ncr/catalog_epochs.csv) record the candidate inputs. [ASF Search documentation](https://docs.asf.alaska.edu/asf_search/searching/)

## Validation and auxiliaries

- Published Kapashera and Dwarka patterns supply B1 plausibility context. Their published observation periods differ from the proposed pilot. Faridabad is outside this laptop-sized AOI. [Garg et al.](https://doi.org/10.1038/s41598-021-04193-9)
- Downloaded and hashed the UNR DELH IGS20 series. The available 14 rows span 2023-09-10 through 2025-09-13, with zero rows in the proposed window. DELI is in California. The staging proposal left the reference unset. The runtime config now locks the approved reference. Grade A is unavailable from these GNSS records for this window. [DELH](https://geodesy.unr.edu/NGLStationPages/stations/DELH.sta) and [DELI](https://geodesy.unr.edu/NGLStationPages/stations/DELI.sta)
- Downloaded and hashed all 61 ASF POEORB EOFs (268,999,305 bytes). Resolved one parent SLC scene per absolute orbit and checked both the parent scene and both burst sensing intervals against the precise orbit filename. The epoch table ties each orbit to its pair of planned bursts. [ASF orbit service](https://s1-orbits.s3.us-west-2.amazonaws.com/README.html)
- Downloaded, CRC-checked, and hashed the ESA MPC S1A AUX_CAL archive with validity start 2019-02-28 and generation timestamp 2024-03-27. Catalog IPF versions are 003.31, 003.40, 003.51 and 003.52. ISCE2 2.6.5 applies the legacy external antenna-pattern correction only to IPF 002.36. Confirm calibration handling with WS-B before real co-registration. [ESA MPC auxiliary data](https://sar-mpc.eu/) ? [ISCE2 Sentinel-1 reader](https://github.com/isce-framework/isce2/blob/main/components/isceobj/Sensor/TOPS/Sentinel1.py)
- Downloaded and checksummed both Copernicus GLO-30 tiles from Microsoft Planetary Computer and the PROJ EGM2008 grid. The prepared WGS84 ellipsoidal DEM and ISCE XML/VRT sidecars were checksummed. ISCE2 read the XML and GDAL read back the complete 3996 ? 2232 one-arcsecond raster with finite coverage. Applied EGM2008 undulations ranged from ?55.13 to ?50.21 m. The combined burst footprint spans approximately 76.5905?77.5762 E and 28.2808?28.7818 N. The two N28 E076/E077 tiles cover the proposed padded DEM window 76.53?77.64 E and 28.22?28.84 N. [Copernicus public DEM](https://registry.opendata.aws/copernicus-dem/) ? [Microsoft Planetary Computer collection](https://planetarycomputer.microsoft.com/dataset/cop-dem-glo-30) ? [Copernicus vertical datum](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM.html)

The [source and checksum register](../configs/proposals/delhi_ncr/sources.json) records the observed assets. Local DEM files live under the ignored `outputs/delhi_candidate_assets/` directory. EOFs and the AUX_CAL archive were downloaded into the MOD-03 verification workspace. The plan carries their public download URLs and digests. The ISCE XML records the local raster path. Regenerate and repin the sidecars if the workspace moves, using [the DEM preparation script](../configs/proposals/delhi_ncr/prepare_dem.py).

## Team decisions

WS-B and WS-D gave conditional technical approval for the 2021–2022 ascending track 27 inventory, single-track LOS, conventional SBAS and the unlocked gate. This records the initial proposal review. DEC-09 and M2 were formally closed on 2026-12-10. See [PH-02 acceptance](PH02_ACCEPTANCE.md). The proposal keeps the AOI, date window, track, polarization and exact burst groups fixed for B0 and later sweeps. The gate was unlocked during this review. The [current gate](../configs/gates/quality_gate.yaml) is locked under DEC-12. [WS-B technical review](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7488868421) · [WS-D technical review](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7489420819)

### Stable-reference candidates

The existing two-epoch amplitude-correlation QC supports screening the northern interior candidate at **28.58900669° N, 77.05948187° E** (correlation 0.4562) and a northern alternate at **28.61767377° N, 77.03389746° E** (0.4694). These coordinates come from accepted matched chips. Temporal stability remains unverified. Before locking the reference, WS-B and WS-C should confirm exclusion from the published deformation zones, persistent valid coherent coverage across the selected epochs, and agreement with nearby candidate references. The team subsequently approved the northern alternate for B0. The multi-epoch coherence and neighbor checks are due before PH-07. [Reference approval](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7513595685) [Existing chip observations](https://github.com/YashMishra9/Dhara--Drishti/blob/a6f7681/docs/evidence/ph02/residual_offsets.csv)

### Historical staging commands

The 61-epoch inventory has no observed gaps inside its acquisition span. The local plan builder verifies all auxiliary checksums and removes remote auxiliary URLs from the runtime plan. The two existing smoke epoch checkpoints can seed staging. The stage command rechecks their file hashes before reuse.

WSL reported 40,384,040,960 bytes free on the E: volume during PH-03 preparation. Extrapolating from the two verified SAFEs gives about 18.73 GB for all 61 epochs before scratch. The existing 25 GiB start/resume check could block a later resume at the current capacity. For a capacity plan that preserves the existing floor after projected growth, budget roughly 45.6 GB free before staging, plus transfer scratch. No co-registration storage claim is implied.

```bash
cd /mnt/e/Dhara--Drishti-ph03
export MAMBA_ROOT_PREFIX="$HOME/.local/share/dhara-mamba"
m="$HOME/.local/bin/micromamba"
envdir="$MAMBA_ROOT_PREFIX/envs/dhara-mod03"
export PYTHONPATH="$PWD/src"
export PROJ_DATA="$envdir/share/proj" GDAL_DATA="$envdir/share/gdal"
proposal=configs/proposals/delhi_ncr
work=outputs/ph03-delhi
cache=/mnt/e/Dhara--Drishti-mod03/outputs/delhi_candidate_assets
smoke=/mnt/e/Dhara--Drishti-ph02/outputs/ph02/safe
df -B1 /mnt/e /mnt/c
"$m" run -n dhara-mod03 python "$proposal/prepare_staging.py" "$cache" "$work/staging.local.json"
mkdir -p "$work/safe"
cp -an "$smoke/2021-01-03" "$smoke/2021-01-15" "$work/safe/"
"$m" run -n dhara-mod03 python scripts/stage_asf_inputs.py \
  "$proposal/city.yaml" "$work/staging.local.json" "$work"
```

Inspect the generated attempt summary, cost ledger and `$work/safe/acquisition_manifest.json` for all 61 epochs, validated file digests, and the observed gaps. Commit the manifest when staging and review pass.

1. **PH-02 / DEC-09:** Sign off the candidate CPU InSAR stack after the two-burst toolchain check, and disposition the remaining comparative city, CGWB reference, and license checks.
2. **PH-03 / DEC-10 and DEC-11:** Approve this compact Delhi AOI, fixed track, date window, complete burst inventory, single-track LOS and the proposed auxiliary sources. Explicitly accept the GNSS limitation or request a different study window.
3. **Baseline / DEC-15:** Approve the conventional SBAS design, reference screening rule and stable-area reference, posting, network parameters and laptop capacity plan. Confirm the existing quality-gate structure. Numerical gate tolerances remain a PH-06 decision under DEC-12.
4. After approval, stage the full plan in a clean workspace, verify each file and the acquisition manifest, and record the actual staging costs and PH-03 sign-off before advancing.
