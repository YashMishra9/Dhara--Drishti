# Ask Dhara and selection reports

## Conversational assistance · PROD-07

The standalone Next.js route works without model keys or the hosted processing API. Its key-free engine is a domain retriever and composer. It cannot reason about arbitrary documents, run jobs or infer an unobserved displacement.

1. [Concepts](../frontend/src/lib/chat/concepts.ts) normalise English, Hindi and mixed-language terms. Unambiguous single edits and transpositions apply to scientific vocabulary. Named places and measurements use separate lookups.
2. [Retrieval](../frontend/src/lib/chat/retrieval.ts) scores aliases and phrases, then checks broad or unmatched questions against bilingual explanations using inverse-frequency cosine similarity over shared concept dimensions. Low overlap and close ties leave the existing result alone. [Conversation](../frontend/src/lib/chat/conversation.ts) resolves up to four clauses and recent user topics, chooses short or technical detail and retains city entities for comparisons. Assistant history and user-supplied statistics are never evidence.
3. The existing knowledge chunks supply navigation and citations. Current `releaseFor` records, release-specific reviews, pair network, locality and series records, gate snapshots and X1/X2 files take precedence for numerical tools. Ahmedabad and Kolkata remain Grade C with failed B1 checks and no independent WS-C review. Their LOS velocities cannot be directly ranked against another reference frame. See [city ingestion](PROD05_MULTICITY.md).
4. Enter latitude, longitude in the widget to use the checksum-checked native worker in the selected city. Coordinates and measurement answers stay out of subsequent chat requests. On Deformation, ask about a selected point or polygon, pin a comparison, ask “History here” or open the selection report. History uses the same nearby block selector as the report. A point typed into chat does not change the active map selection. The browser keeps up to 24 messages in session storage. Clear the conversation on shared devices.
5. `POST /api/chat` keeps the JSON response and accepts `Accept: application/x-ndjson` for status, validated text deltas and final metadata. The client discards incomplete replies. Stop aborts requests. Regenerate reuses the last question with the current selection. The key-free answer may be identical. Local measurement and report paths depend on available assets. A network error offers retry.

### Optional model settings

On a Vercel Preview or in an ignored local environment, set `DHARA_LLM_PROVIDER=gemini` with server-only `GEMINI_API_KEY` or `DHARA_LLM_PROVIDER=openai` with `OPENAI_API_KEY`. Model overrides are `DHARA_GEMINI_MODEL` and `DHARA_OPENAI_MODEL`. Restart Next or rebuild the Preview. Leave both keys unset for deterministic acceptance. Never use a public prefix. `GET /api/chat` reports configuration only.

The [compose tool](../frontend/src/lib/chat/composition.ts) receives public evidence, a follow-up flag and resolved topics. The model selects an opening, transitions and a source within a closed grammar. It cannot supply new scientific sentences, URLs or values. Selection and restricted paths bypass providers. The application streams only after validation. It never streams raw model tokens. The request window is 20 per minute per client per process, 600 characters per question, eight history items, 700 output tokens and a six-second shared provider deadline. Only transient 502/503/504 errors retry once. Timeout, rate limit or invalid output falls back to the verified engine.

### Reproduction and acceptance

From `frontend` after the standalone build, use `npm test -- tests/conversation.spec.mjs tests/chat-integration.spec.mjs tests/assistance.spec.mjs tests/provider-safety.spec.mjs`. Run `npm test` for the full suite. The [question sets](../frontend/tests/chat) are tab-separated with expected topic, conversation turns separated by ` >> ` and required answer patterns. The runner checks disallowed claims, topic selection, required text and local citation targets. The integration tests separately check numerical equality with release metadata, local worker values, structured provider mocks and interrupted streams.

| Deployed question before this change | Observed before | Verified engine after |
| --- | --- | --- |
| Is my house sinking? | No specific match | Explains footprint and structural limits, requests a location |
| radar ki images align kaise karte ho? | No specific match | Explains co-registration and common ground pixels in Hindi |
| what is coherance? | No specific match | Explains phase consistency and why it cannot guarantee accuracy |

The local regression run passed 134 development, 36 held-out and 32 later challenge cases including 172 answerable cases, 11 multi-turn checks and 188 citation-target checks. The held-out file was frozen before implementation. Initial intent matches were 133/134 and 34/36. Before corrections, a subsequent challenge set scored 30/32 overall, 25/27 answerable. A date question retrieved an inversion explanation and a typo had two equivalent spelling candidates. Date intent now takes precedence over weak text similarity. Tied spellings can resolve only when all candidates indicate one concept. Some failures informed fixes, so the recheck measures regression coverage and cannot establish independent generalisation. In one local run, engine-only p50/p95 were 0.52/2.65 ms for development, 0.35/0.87 ms for held-out prompts and 0.34/0.96 ms for the challenge set. No provider or network latency is included. Passing these checks does not establish independent scientific review, free-form answer accuracy or live model availability.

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

- [Scientific Q&A and selection tests](../frontend/tests/assistance.spec.mjs) check required answers and prohibited claims, download contents, keyboard interactions and mobile layouts. [Controlled provider tests](../frontend/tests/provider-safety.spec.mjs) use mocked Gemini and OpenAI responses, timeouts, rate limits and untrusted text. Providers may compose transitions and prioritise a citation through a constrained presentation tool. Scientific content remains deterministic.
- [Python regression tests](../tests/test_assistance_reports.py) cover provenance, archive bytes, invalid requests, native or fallback support, HTML escaping, Markdown, CSV and PDF pagination. The native branch requires the prepared tile index. [ARM staging](../frontend/scripts/check-staging.mjs) checks the same browser against the isolated FastAPI service.
- Local checks recorded 187 Python passes and 22 skips, plus 44 standalone browser and provider tests. Visual inspection covered the point PDF, an extended two-page polygon, and Hindi HTML. The built-in Type 1 PDF uses English labels. Use Hindi HTML with the browser’s Print to PDF for Devanagari. HTML and Markdown accept `language="hi"` through the report endpoint.
- No live provider, permanent API, or production release is implied by isolated tests.
