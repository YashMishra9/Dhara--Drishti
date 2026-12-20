# PROD-03 · Advanced interactive mapping

[PROD-05 release registration](PROD05_MULTICITY.md) extends this renderer to independent northern UTM grids. The measurements, dates and figures below refer to the pinned Delhi pilot.

## Acceptance checklist

- [x] Source alignment, checksum validation and native measurements
- [x] Map controls, coverage, context overlays and link restoration
- [x] Date history, playback and aligned comparison
- [x] Editable geometry, region statistics and exports
- [x] Hotspots, attribution and limitations
- [x] Chromium workflows, local production build and release comparison
- [ ] Team-authenticated preview interaction check (Vercel SSO)

## Using the workspace

Open `/deformation` or `/dashboard`. Use Advanced for ward boundaries, coherence, mask and published reference context. Choose **Map** for the basemap, city search, rotation and dataset fit. The white dashed envelope is the image extent. Only valid pixels are measured. The locality search opens published summaries. Current geometry and archived area summaries have distinct spatial supports.

- **Measure** accepts latitude then longitude in decimal degrees. GeoJSON uses longitude then latitude. Select one WGS84 Point or Polygon, including holes, directly or inside one Feature or single-feature collection. The importer rejects alternative CRS declarations, intersecting rings, oversized files and invalid coordinates. Finish polygons explicitly. Select a vertex and tap a replacement position or enter coordinates. Pin the first measurement to compare a second. Export CSV, JSON or GeoJSON from the result. Distance sums consecutive great-circle segments.
- **History** draws sampled means from [4,749 archived grid blocks](../frontend/public/data/delhi_b0_grid_stats.json). Each block has 61 actual Sentinel-1 dates, every 12 days from 2021-01-03 to 2022-12-24. The adapter checks this release's dates, scale and finite series. Incomplete grids are unavailable. Playback advances one observation per step. Choose a left date and move the divider to compare two aligned frames. The chart refers to the named archived area. Cumulative relative LOS displacement is in mm, stored as tenths of a millimetre. The colour ramp saturates at ±50 mm. A dot marks an approximate 700 m block centre. No per-pixel history or arbitrary polygon history is inferred.
- **Clusters** scans the full valid field on demand. The default reproduces the [published rule](../frontend/scripts/generate_b0_overlays.py) with a strict absolute rate above 11.4707 mm/yr, separate signs, eight neighbours and at least 25 pixels. This yields 24 negative and 25 positive connected components. The largest negative component has 1,895 pixels and a mean of −38.47 mm/yr. Published simplified polygons can include additional centres in their archived summaries. Interactive boundaries use native pixel edges and report native support. The peak is the most extreme signed value in the component. Threshold changes are exploratory. They do not change the quality gate.
- **Share** copies a camera and layer link or saves a browser-local bookmark. Coordinates and geometry are visible in links. Export large polygons separately when URLs would exceed 7,900 characters. Export a PNG from Grid with third-party tile overlays off. It captures the canvas and attribution, scale at map centre, bounds, run, units and legend. The JSON summary includes source digests and sampling assumptions.

## Measurement contract

[Release manifest](../frontend/src/data/verified/delhi_b0_raster_meta.json) · `delhi_ncr_B0_stage3` · modified Copernicus Sentinel-1 IW SLC · track 27 ascending · InSAR / MintPy · stable reference 28.61864281° N, 77.03276062° E. Positive relative line-of-sight velocity is toward the satellite. A single viewing geometry does not establish vertical displacement. Fit uncertainty is 1σ in mm/yr. Temporal coherence is unitless, with a display ramp clipped below 0.70. The native sample retains the measured value. Coherence does not establish accuracy.

- `npm ci`, then `npm run build` or `npm run dev` inside `frontend`. [Preparation](../frontend/scripts/prepare-native.mjs) caches the four small release rasters under ignored `.prod03/`. File size, SHA-256, CRS, pixel alignment, dimensions and valid count must match. No raw SAR, credentials or Python processing are needed. Direct `next build` skips the npm prebuild hook.
- Native pixel-is-area UTM zone 43N (EPSG:32643), 2,586 × 1,486, 38.71149 m spacing. The browser worker verifies the index digest and lazily fetches SHA-256-addressed sparse 256 × 256 tiles. Each record is a little-endian uint32 local cell index and three float32 values for velocity, uncertainty and coherence. A full scan reads roughly 15 MB. Cache entries last for the map session. A release change must explicitly update the manifest, index digest and fixtures together.
- A point samples its containing pixel. Projected polygon edges join transformed WGS84 vertices. Scan lines include pixel centres with half-open edges and exclude holes. The denominator includes masked and off-image centres. A region too small to contain a centre has undefined coverage. Outside locations have no measurement. The numerator counts finite velocities with mask exactly 1, including zero. Each valid centre has equal weight. Quantiles use linear interpolation at (n − 1)p. Standard deviation uses n. Histogram bins span the observed range in equal widths with the maximum included in the last bin. Ancillary summaries use finite medians. Selected area is spherical polygon area minus holes. Cluster area uses count times projected pixel area.
- Archived block means and rendered colour classes are separate from native velocity queries. Do not use a neighbouring block, sparse well context or published study pins as point observations. Ahmedabad and Kolkata have no comparable released B0 raster and history here.

## Context and attribution

The [source register](../frontend/public/data/attribution_licenses.json) covers geoBoundaries India ADM2 2021 (ODbL), DataMeet municipal wards (CC BY-SA 2.5 IN, vintage unspecified), Sentinel-1 and the existing basemap. The well layer preserves coordinates and observation spans from the [16 archived CGWB records](evidence/ph08/cgwb) via [NWIC NWDP](https://nwdp.nwic.gov.in/footer/copyrightPolicy). Well depth is in metres below ground level. These are selected records, not a census.

[OpenFreeMap](https://openfreemap.org/) serves OpenMapTiles using [OpenStreetMap contributors' data](https://www.openstreetmap.org/copyright) under ODbL. Vector features depend on zoom and provider availability. Dates are unspecified and exported tile fragments may be clipped or simplified. Satellite uses the [EOX Sentinel-2 cloudless mosaic](https://maps.eox.at) with modified Copernicus 2016–17 data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Terrain uses [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) in Terrarium encoding for hillshade with [source-specific attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). These contextual layers do not establish contemporaneous conditions, causal relationships or infrastructure risk.

## Native display and zoom

[Matched screenshots and verification](frontend/map-clarity/README.md) cover the map shared by the dashboard and deformation workspace.

The legacy PNGs remain available to older tools. They use a nearest-neighbour WGS84 resample and are unsuitable as a four-corner Mercator image for inspecting native boundaries. The [display layer](../frontend/src/components/deformation/native-display.ts) now uses the pixel-is-area grid from the four verified UTM rasters. The upper left is the outer edge. Columns increase east and rows south. Pixel centres add 0.5 to both indices. Each mesh vertex is transformed from UTM to WGS84, then to Web Mercator. Camera-relative coordinates avoid large world-coordinate rounding at high zoom. Coarse and fine meshes share vertices and one texture. MapLibre supplies the current projection matrix every frame.

The preparation script builds separate gzip-compressed, premultiplied RGBA bands. Each uses the native grid with transparent padding on the east and south edges. The viewer checks the display manifest and active decoded band by SHA-256. When releasing different inputs, verify the release and update the display digest alongside the measurement index. The scientific worker never consumes a colour texture.

At overview scale, subpixel coverage and class colours are aggregated together. A blended colour is a display composite, never a velocity estimate. NoData has zero alpha and contributes no colour. At inspection scale each native cell is constant up to screen-pixel edge antialiasing. Magnification does not resolve individual buildings or improve the 38.7 m posting. Hotspot vertices in the archived six-decimal GeoJSON are drawn on their original grid edges only within 0.002 pixels of an edge, with intermediate points along long segments. Exported geometries remain untouched. The historical block view has its own spatial support.

## Verification on 18 December 2026

- The release mask has 934,462 valid centres and 2,908,334 excluded centres. An exhaustive local comparison of decoded blocks against the four GeoTIFFs found exact agreement at every cell, with no duplicate indices. Valid velocities range from −87.2611 to +31.4075 mm/yr. The index SHA-256 is `c189d6cb6c2c4a0d48248376c1915c99c448b2a6ed3274002b4364539691b28c`.
- Run `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` and `npm test` in `frontend`. The source test checks each of 50 tiles against the releases plus cluster counts and deterministic synthetic geometry, coverage and distribution fixtures. The browser tests exercise URL restoration, date playback and swipe, touch input, missing grids, tile retry, comparison and downloads. Light and dark layouts were checked at 360, 390, 768, 1024, 1280, 1440 and 1920 px.
- [Region and histogram](prod03/region.jpg) · [Dated comparison](prod03/history.jpg) · [Cluster inspection](prod03/clusters.jpg) · [Satellite context](prod03/satellite.jpg) · [Mobile overlay controls](prod03/mobile.jpg). Recreate with `PROD03_CAPTURE=1 npm test -- map-lab` in a POSIX shell after building. See [PR #53](https://github.com/YashMishra9/Dhara--Drishti/pull/53) for suite results and deployment checks. Preview access redirected to the Vercel team sign-in.
