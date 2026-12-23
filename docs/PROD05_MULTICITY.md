# PROD-05 · Registering reviewed city products

The viewer and FastAPI use the same [release registry](../frontend/src/data/verified/city_releases.json). An empty registry leaves the pinned Delhi release unchanged. Screening, external LiCSAR evidence and staged input counts do not enable native measurements. Only the published product is eligible for registration. No pipeline rerun is part of this procedure.

## Handoff from WS-B and WS-C

Yash supplies the existing MOD-09 output directory and release metadata. Saksham supplies the scientific validation record, reference justification and limitations. Check [release targets](../frontend/src/data/verified/release_targets.json) against the final reviewed city config before registering. DEC-24 and DEC-25 record sole-maintainer sign-off for the published releases. If the reviewed AOI, CRS or orbit changes, reconcile that file first. The target record alone grants no approval.

| City ID | Configuration | Expected native CRS | Pass |
| --- | --- | --- | --- |
| ahmedabad | configs/cities/ahmedabad.yaml | EPSG:32643 | 34 descending |
| kolkata | configs/cities/kolkata.yaml | EPSG:32645 | 12 ascending |

Supply the following files for each city.

| File | Contract |
| --- | --- |
| `map_manifest.json` | Original [MOD-09 manifest](../src/dhara_drishti/mapping/geotiff.py). Keep private filesystem paths out of Git. The importer ignores artifact paths, cross-checks identifiers, config hash format, dates, shape, affine, reference and mask count and records the manifest SHA-256. |
| `velocity_los_mmyr.tif` | Float32 relative LOS mm/yr. Positive toward satellite. NaN outside valid mask. |
| `velocity_std_mmyr.tif` | Float32 non-negative 1σ mm/yr on valid cells. |
| `temporal_coherence.tif` | Float32 in [0,1] on valid cells. This measures phase consistency. |
| `quality_mask.tif` | UInt8, 1 valid, 0 excluded, 255 NoData. A measured zero velocity remains valid. |
| `release.json` | Review metadata below. Preserve exact source identifiers and actual usable acquisitions. |
| Optional `grid.json` | City-specific cumulative LOS block history in mm. |
| Optional `hotspots.geojson` | Reviewed WGS84 native cluster footprints with statistics. |

Use single-band, north-up, aligned, square pixel-is-area UTM grids, with GDAL NaN NoData on floats if tagged. This viewer supports at most 4096 per side, 12 million cells, 120 m posting and 128 MiB per release asset. A larger product needs separate resource verification. Do not crop or resample to pass these checks.

## Release JSON version 1

Use the [validator](../frontend/scripts/city-release.mjs) as the executable schema. Do not copy pilot observations or labels into a new release.

- Top level requires `version` 1, immutable `dataset` (lowercase GitHub release tag containing city ID), `track` (integer), `direction`, `pair_count`, `valid_pixels`, `dates` (strictly increasing ISO YYYY-MM-DD array, including actual gaps), `meta` and optional `supplements` array.
- Copy `city_id`, `run_id`, `experiment_id` (B0), `units` (mm/yr), `phase_sign_convention` (positive_los_toward_satellite_negative_subsidence), `epoch_start`, `epoch_end`, `epoch_count`, `reference_latlon` ([latitude, longitude]), `validation_grade` and `validation_disclaimer` from the manifest into `meta`. Use `source_crs_epsg` from crs_epsg, `source_shape` from shape ([rows, columns]), `posting_m` from transform[0], and descriptive `geometry` containing LOS and pass direction. The source manifest must declare LOS. Include measured `sigma_stable_mmyr` and reviewed `hotspot_rule` fields `threshold_mmyr` (1–100), `threshold_basis`, `connectivity` (8-connected) and `min_cluster_pixels` (at least 25). No vertical inference.
- Supply `velocity_bins` (7) and `uncertainty_bins` (5) with contiguous min/max, id, label, plainLabel and hex colour. Use null outer limits except the uncertainty lower bound of zero. Use [the pilot schema](../frontend/src/data/verified/delhi_b0_raster_meta.json) for field layout. Review thresholds against this release. The build calculates counts, valid-pixel summaries, corner bounds, native and display hashes.
- List the four TIFFs in table order in `meta.release_assets`. Each needs id, filename, label, crs (EPSG string), nodata, units, size_bytes, sha256 (lowercase hex), license and url. URLs must exactly match `https://github.com/YashMishra9/Dhara--Drishti/releases/download/<dataset>/<filename>`. Each supplement needs filename, size_bytes, sha256, license and url. Use only approved public processed assets. Review the input digests independently against the producer's receipts.
- Both supplements carry top-level `city_id` and `run_id`. Grid history needs identical `dates`, positive `cell_size_approx_m`, `radius_hint_m`, `series_scale` 0.1 and `cells`. Each cell is [lon, lat, valid_px, median, mean, p10, p90, min, max, median_sigma, median_coherence, trend_class, series_tenths_mm]. Rates and sigma use mm/yr. The series has one integer or null per date. No interpolation. Hotspots use a FeatureCollection of Polygon features with hotspot_id, class (subsidence_los or uplift_los), pixel_count, area_km2, median_vel_mmyr, peak_vel_mmyr, mean_vel_mmyr, median_std_mmyr and median_tcoh. No archived polygons means only on-demand native clustering is available.

## Commands for the release integrator

Run in a clean checkout with the repository's Node and Python API environments. Set BUNDLE to the absolute reviewed directory outside the checkout. Run once per city. The four TIFFs and any declared supplements must be available at their immutable release URLs before clean CI builds. No private inputs are uploaded by these commands.

```bash
cd "$BUNDLE"
sha256sum map_manifest.json *.tif
wc -c *.tif
for f in grid.json hotspots.geojson; do
  if test -f "$f"; then sha256sum "$f"; wc -c "$f"; fi
done
cd -
cd frontend
npm ci
node scripts/prepare-native.mjs --register "$BUNDLE/release.json" "$BUNDLE/map_manifest.json"
npm run build
npm test
git diff -- src/data/verified/city_releases.json
cd ..
python -m pytest tests/test_city_releases.py tests/test_api_service.py
python scripts/run_api_server.py --host 127.0.0.1 --port 8000
```

Optional offline staging uses exact verified bytes in `frontend/.prod03/<city_id>/<dataset>/` under the names above. Registration requires no raw archives. Each release has a separate `public/native-b0/<city_id>/<dataset>/` prefix. Repeat registration with identical inputs is idempotent. Change the tag when products change. Commit the reviewed registry only. Publish the matching frontend and API builds together after review. Roll back both to the previous registry revision and rebuild.

For each city compare a known point, mask, partially covered polygon, reference, histograms and dates against the source. Check `GET /api/v1/cities/{city_id}/summary`, `GET /api/v1/deformation?city_id=...`, `POST /api/v1/area-analysis` and `POST /api/v1/reports` with the same city_id and WGS84 geometry. A new history uses `GET /api/v1/timeseries?city_id=...&area_id=block-0` for its first archived block. Missing archives yield 422. Keep Delhi-only locality reports and X1/X2 evidence separate. Compare regions within one release. Across cities compare provenance, coverage and validation, without ranking local reference frames.

## Software verification

The [CI workflow](../.github/workflows/python-tests.yml) first tests the normal viewer and then builds a temporary viewer. From frontend after a normal build, use:

```bash
root=$(node scripts/test-city-release.mjs --viewer)
cd "$root/frontend"
npm run build
node node_modules/@playwright/test/cli.js test --config scripts/cities.config.mjs
```

The 2×2 fixtures have 30 m and 60 m postings, distinct timelines, one masked cell, a valid zero and an optional block history with a missing epoch. The isolated viewer exercises switching, fullscreen, fit, JSON download, bilingual evidence, catalogue and history at 390 and 1440 CSS pixels. These tests establish software behaviour only. Never publish the temporary directory. The real release checks follow.

## Published product acceptance

On 2026-12-23 the local viewer and FastAPI matched the three published B0 releases. All 19 entries in SHA256SUMS files verified, including 12 GeoTIFFs and two PH-08 history grids. Ahmedabad and Kolkata retain Grade C, [B1 extreme-peak failures](evidence/ph08/DEL06_3CITY_TRANSFER_REPORT.md) and no independent WS-C review.

Each point is the published reference. Each polygon extends 0.002° around it in all four directions. Count native centres inside, exclude masked cells from statistics and weight valid cells equally. All rates are relative LOS in mm/yr. Each city has its own reference frame.

| City and EPSG | Point | Polygon valid / total | Mean | Median | z22 mesh error upper bound in CSS px | Views |
|---|---:|---:|---:|---:|---:|---|
| Delhi NCR 32643 | −0.243335 | 107 / 112 | +1.254206 | +1.346541 | 0.2855 | [Desktop](frontend/prod05/delhi_ncr-1440.jpg) · [Mobile](frontend/prod05/delhi_ncr-390.jpg) |
| Ahmedabad 32643 | −0.046148 | 127 / 132 | +2.444045 | +2.101661 | 0.1965 | [Desktop](frontend/prod05/ahmedabad-1440.jpg) · [Mobile](frontend/prod05/ahmedabad-390.jpg) |
| Kolkata 32645 | −0.170186 | 114 / 121 | −1.981349 | −1.589903 | 0.2078 | [Desktop](frontend/prod05/kolkata-1440.jpg) · [Mobile](frontend/prod05/kolkata-390.jpg) |

Mesh midpoint errors measure display projection only. Desktop and mobile JSON and GeoJSON matched the source pixels, API reports, uncertainty, coherence and nearest-block history. Histogram counts agreed. Cross-city coordinate requests returned no LOS. Delhi has archived hotspot polygons. Ahmedabad and Kolkata support exploratory clustering with no published boundary files. Their hotspot endpoints return 422.

Reproduce from the repository root with API and geo extras installed, Playwright Chromium, Node and GitHub CLI. Use a fresh evidence directory.

```bash
root="$(mktemp -d)"
gh release download ph04-b0-delhi-v1 -p map_manifest.json -p SHA256SUMS.txt -D "$root/delhi_ncr"
for city in ahmedabad kolkata; do
  gh release download "ph08-b0-$city-v1" -p release.json -p map_manifest.json -p SHA256SUMS.txt -D "$root/$city"
done
(cd frontend && npm run build && DHARA_CITY_EVIDENCE="$root/shots" npx playwright test published-cities rendering)
python scripts/check_published_cities.py "$root"
```
