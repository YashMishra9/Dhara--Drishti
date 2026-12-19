# Ask Dhara and selection reports

## What a user can verify

Open **Deformation → Measure**. Enter latitude 28.52309929 and longitude 77.07316832. Ask “Explain this selected area” or “चयनित क्षेत्र समझाएँ”. The answer reads the measurement already displayed by the map. Pin a measurement to include it in a comparison. Export CSV, JSON, GeoJSON, HTML, Markdown or PDF. Use **Block history CSV** when a neighbouring time series exists. Export an attributed PNG from the export grid. The cluster boundary is a GeoJSON MultiLineString, separate from a measured selection polygon.

| Check | Verified Delhi B0 result |
| --- | --- |
| Product | `ph04-b0-delhi-v1`, run `delhi_ncr_B0_stage3`, Sentinel-1 InSAR / MintPy |
| Dates | 61 acquisitions from 2021-01-03 through 2022-12-24 |
| Coordinates | Input GeoJSON uses longitude, latitude in WGS84. Native grid EPSG:32643 at 38.7115 m |
| Point | −83.9215087890625 mm/yr relative LOS, formal 1σ 1.666239 mm/yr, temporal coherence 0.522364 |
| Triangle | 217 of 969 centres valid, 22.394221% coverage, mean −43.242419 and median −58.737656 mm/yr |
| Triangle ancillary bands | Median 1σ 1.275941 mm/yr, median temporal coherence 0.738555 |
| Equal-width histogram | 4, 44, 66, 17, 8, 5, 5, 9, 34, 25 |

Triangle vertices in longitude, latitude order are (77.061, 28.515), (77.081, 28.526), (77.064, 28.53). Close the ring with the first vertex. Each valid native centre contributes equally. The denominator includes masked centres. Invalid observations have no velocity. An archived locality or block without a known denominator has no coverage percentage. Formal fit uncertainty, spatial scatter and temporal coherence describe different properties. Coherence alone cannot reconstruct the archived mask.

For a measured point the closest archived block within approximately 500 m can supply a separate ~700 m block mean history. The distance uses a local longitude cosine correction. Displacement uses mm. Rates use mm/year. Single-track positive LOS motion is toward the satellite. No vertical decomposition or forecast is implied.

## Scientific sources

- [Delhi raster metadata](../frontend/src/data/verified/delhi_b0_raster_meta.json) includes reference, hashes and Grade B multi-proxy context. The original release predates B2. The [locked gates](../configs/gates/quality_gate.yaml) and [verdict snapshot](../frontend/src/data/verified/ph07_gate_verdict_snapshot.json) show zero of nine D3 configurations passing.
- [City evidence](../frontend/src/data/verified/ph08_city_evidence.json) separates Ahmedabad three-epoch screening and Kolkata independent LiCSAR B2 from the complete Delhi baseline.
- [X1](evidence/ph09/x1_nisar_delhi_crosscheck.json) compares one 12-day NISAR pair in late 2026 with the earlier Sentinel-1 spatial pattern. It cannot confirm a multi-year trend.
- [X2](evidence/ph09/x2_infra_hydromet_summary.json) describes 16 reference wells. The Delhi correlation sample in the raster metadata used 15. Rainfall, transit proximity and groundwater correlations establish no causal mechanism. The regression test verifies the original CRLF rainfall hash and the normalized LF distribution separately.

## Reproduction and limits

Run from a checkout with the existing API and test extras and frontend dependencies. Keep optional model keys unset for standalone browser tests. The frontend build prepares verified processed tiles. It needs no raw SAR data.

```sh
cd frontend
npm run lint
npm run typecheck
npm run format:check
npm run build
npm test
cd ..
python -m pytest -q
ruff check src/dhara_drishti/api tests/test_assistance_reports.py
ruff format --check src/dhara_drishti/api tests/test_assistance_reports.py
```

- [Scientific Q&A and selection tests](../frontend/tests/assistance.spec.mjs) check required answers and prohibited claims, download contents, keyboard interactions and mobile layouts. [Controlled provider tests](../frontend/tests/provider-safety.spec.mjs) use mocked Gemini and OpenAI responses, timeouts, rate limits and untrusted text. Providers can only rank existing citations. The verified engine supplies the answer.
- [Python regression tests](../tests/test_assistance_reports.py) cover provenance, archive bytes, invalid requests, native or fallback support, HTML escaping, Markdown, CSV and PDF pagination. The native branch requires the prepared tile index. [ARM staging](../frontend/scripts/check-staging.mjs) checks the same browser against the isolated FastAPI service.
- Local checks recorded 187 Python passes and 22 skips, plus 44 standalone browser and provider tests. Visual inspection covered the point PDF, an extended two-page polygon, and Hindi HTML. The built-in Type 1 PDF uses English labels. Use Hindi HTML with the browser’s Print to PDF for Devanagari. HTML and Markdown accept `language="hi"` through the report endpoint.
- No live provider, permanent API, or production release is implied by isolated tests.
