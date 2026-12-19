# Delhi B0 map rendering checks

Matched Chromium screenshots of the map window in /deformation. Both builds use the same camera at 77.073168318° E, 28.523099295° N, north up, no pitch and default 85% opacity. The baseline is da2dd2d. The background and labels are Esri World Dark Gray Canvas (© Esri, HERE, Garmin, OpenStreetMap contributors). The overlay shows relative Sentinel-1 LOS velocity for 2021–2022.

| Zoom | Desktop · 1440 × 960 | Touch viewport · 390 × 844 |
| --- | --- | --- |
| 10 | [Before](before-1440-10.png) · [After](after-1440-10.png) | [Before](before-390-10.png) · [After](after-390-10.png) |
| 13 | [Before](before-1440-13.png) · [After](after-1440-13.png) | [Before](before-390-13.png) · [After](after-390-13.png) |
| 16 | [Before](before-1440-16.png) · [After](after-1440-16.png) | [Before](before-390-16.png) · [After](after-390-16.png) |
| 22 | [Before](before-1440-22.png) · [After](after-1440-22.png) | [Before](before-390-22.png) · [After](after-390-22.png) |

## Diagnosis

The old nearest-neighbour PNG resample changed the native grid from 2,586 × 1,486 UTM cells to 2,691 × 1,393 geographic pixels. Mapping that image linearly between four Mercator corners discarded the actual native footprints. Single-sample minification made sparse cells shimmer. The scientific tiles were never used as visual tiles, so their edges were not the cause. The default basemap also returned HTTP 200 placeholder images at tile levels 17 and 18 here. Requests now stop at level 16 and the map can still zoom to 22. A uniform colour at maximum zoom can be correct when a single 38.71 m cell covers the viewport.

## Reproduction and measured results

Build the standalone frontend per the [mapping guide](../../PROD03_MAPPING.md). Run `npx playwright test tests/rendering.spec.ts tests/spatial.spec.ts` in frontend. Compare the same map coordinates using the zoom levels above.

- EPSG:32643, north-up pixel-is-area. Outer origin (655661.9087466177, 3186731.2845972334) m. The marker coordinates above map to fractional column 1219.5 and row 770.5. The independent pyproj inverse check agreed to 0.000002 cell. The point result is −83.9215087890625 mm/yr.
- All four display bands matched the mask at every native cell. The seven velocity bin counts matched the release. All 2,908,334 excluded cells remained transparent. The measurement index digest remained unchanged.
- Maximum triangle diagonal midpoint discrepancies from analytic Web Mercator projection in CSS pixels were 0.072 at z14, 0.161 at z18 and 0.286 at z22 (rounded up). The browser sampled the two sides of a real mask boundary on column 1280 at z17 and z22, including fullscreen and mobile resizing. All 4,673 archived hotspot vertices were within 0.001454 native pixels per axis of an original grid corner.
- The standalone, API and JSON report fixtures agreed for the point and a polygon with 217 valid centres out of 969. Polygon mean −43.24241941865139 and median −58.73765563964844 mm/yr. No display pixels were used for the statistics.

## Performance sample

Local Chromium with software WebGL (SwiftShader), no external basemap requests during the sample. After loading, 48 sequential camera changes swept zoom 10–17 with small pans, 0–25° bearing and 0–20° pitch. One MapLibre render event was awaited per change. Heap samples used Chrome DevTools Runtime.getHeapUsage after garbage collection at each endpoint. Timings include the whole map. These results do not establish device GPU frame rates.

| Viewport | Median render interval | p95 | JS heap before → after |
| --- | ---: | ---: | ---: |
| 1440 × 960 | 59.4 ms | 83.1 ms | 17.7 → 24.4 MB |
| 390 × 844 | 23.6 ms | 28.0 ms | 16.9 → 20.7 MB |

No WebGL errors. Each sweep retained its target at the viewport centre within 0.000001 CSS pixels. The active velocity download was 550,137 bytes. The single padded RGBA8 texture including mip levels requires about 22.0 MB, plus 1.01 MB for mesh buffers by allocation size. These are allocation calculations, separate from JS heap and driver overhead.
