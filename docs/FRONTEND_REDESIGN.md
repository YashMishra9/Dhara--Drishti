# Frontend redesign

Branch `feat/frontend-production-redesign` builds on `116448b`. The scope is the Next.js frontend. The released scientific products, API contracts, research decisions and workstream assignments remain unchanged.

## Verification checklist

- [x] UI-01 · Design system
- [x] UI-02 · Navigation and reading modes
- [x] UI-03 · Public home
- [x] UI-04 · Dashboard and movement map
- [x] UI-05 · Interferometry
- [x] UI-06 · Experiment analysis
- [x] UI-07 · Data catalogue, methodology and assistant
- [x] UI-08 · Responsive and browser verification

## Verification record · 18 December 2026

- Node.js 24.20.0 on Windows. TypeScript, Next.js lint, test lint, Prettier and the Next.js production build passed.
- All 24 Playwright tests passed against the local production build. Chromium ran with software WebGL. The suite checks navigation, saved preferences, map controls, touch input, area and experiment downloads, radar comparison, data filters, file integrity, failure recovery and the built-in assistant.
- The width checks covered seven routes at 360, 390, 768, 1024, 1280, 1440 and 1920 CSS pixels in light and dark themes, in both reading modes. The public home shares the same content in both modes. There was no document-level horizontal overflow. Wide data tables scroll within their containers.
- The responsive route checks recorded no unexpected HTTP failures, non-aborted request failures, page exceptions or browser console errors. The recovery test deliberately returns one 503 response and tests retry.
- Automated axe checks on the seven Advanced views at 1280 × 850 in both themes reported no violations under the WCAG 2.0 A/AA and 2.1 AA tags. Manual screenshot review supplemented these checks. Other browser engines, physical touch devices and external model providers were outside this run.
- This verification covers presentation and data access. No new scientific run or validation was performed.

## Using the workspace

Open `/` for the public introduction or `/dashboard` for the study overview. The top bar switches location, reading mode and theme. On small screens, open the navigation drawer for the reading mode. Selecting a region from a non-map page opens its map. Basic and Advanced modes, the theme and the sidebar preference persist locally. Append `?mode=advanced` to open a technical view.

| Route | What to try | Evidence limits |
| --- | --- | --- |
| `/` | Open the dashboard or follow the wrapped-phase image into the radar viewer. | The image represents a pair of radar observations. |
| `/dashboard` | Inspect the map, select a locality, download a supported area's series and expand the processing ledger. | The full local B0 product covers the Delhi study area during 2021–2022. |
| `/deformation` | Search a ward, switch layers, change opacity, inspect a hotspot or tap near a valid grid cell. Use Escape to leave fullscreen. | Point lookup uses the nearest archived ~700 m grid summary within the dataset's 500 m search radius. A missing record never implies zero motion. Ahmedabad has three-epoch screening and Kolkata has an independent comparison. Both full local products remain deferred. |
| `/interferometry` | Choose two layers, drag the divider or use the slider and arrow keys. Pan either image, zoom with buttons or Ctrl + scroll and reset. Search by compact or ISO date. | Both layers show the 3–15 January 2021 pair. Other pairs expose metadata. Phase is measured in radians and coherence is unitless. |
| `/experiments` | Filter by scope, sort by time or memory, inspect a run and export the filtered records as JSON. | All nine D3 candidates failed the locked gate. Compare like processing scopes and cache states only. |
| `/data` | Search downloads, verify a local file, inspect the date and orbit inventory, filter archives by city and review acquisition gaps. | A browser check hashes served bytes against the published SHA-256. External release files have separate checksums. |
| `/about` | Review the method, references and limitations. Advanced mode exposes the decision register. | The decision log remains authoritative. |

**Ask Dhara** uses the existing `/api/chat` route. Select a location before asking about it. The verified knowledge base works without provider credentials. Clearing a conversation requires confirmation.

## Reading the results

- Report LOS velocity in mm/yr and displacement in mm. A negative value indicates motion away from the satellite. A single viewing geometry cannot isolate vertical motion.
- Delhi validation is Grade B using multiple proxies. There are no overlapping GNSS measurements for the study period. Coherence describes signal consistency.
- The [cold B0 scaling record](../frontend/src/data/verified/ph07_scaling_snapshot.json) provides sampled CPU hours. The [stage breakdown](../frontend/src/data/verified/ph04_consolidated_summary.json) reports wall time for filtering and deformation without separate CPU samples. Those CPU entries remain unavailable.
- The [published manifest](../frontend/public/downloads/deliverables_manifest.json) and `SHA256SUMS_deliverables.txt` have been regenerated with strict LF line endings enforced via `.gitattributes`, resolving the earlier cross-platform Windows CRLF vs Git LF byte mismatch across CSV and YAML deliverables.
- MapLibre requires WebGL. The remote cartographic basemap depends on network access. The study overlays and lookup files are local to the frontend. No new processing job runs in the browser.

## Repeat the checks

From `frontend/`, run the following with Node.js, npm and a free port 3160. The tests use the production build. Stop any previous server on that port before checking a new build.

```sh
npm ci
npx playwright install chromium --only-shell
npm run typecheck
npm run lint
npm run format:check
npm run build
npm test
```

Set `CAPTURE=1` for the responsive tests to refresh the after images. The [before screenshots](frontend/before-dashboard.jpg) came from the [deployed dashboard](https://dhara-drishti-taupe.vercel.app/dashboard) and its linked routes. The root previously redirected to the dashboard. Screenshots below use 1440 × 900 desktop and 390 × 844 mobile viewports.

| Page | Before | Dark | Light | Mobile |
| --- | --- | --- | --- | --- |
| home | [Redirect](frontend/before-dashboard.jpg) | [Dark](frontend/after-home.jpg) | [Light](frontend/light-home.jpg) | [Mobile](frontend/mobile-home.jpg) |
| dashboard | [Before](frontend/before-dashboard.jpg) | [Dark](frontend/after-dashboard.jpg) | [Light](frontend/light-dashboard.jpg) | [Mobile](frontend/mobile-dashboard.jpg) |
| deformation | [Before](frontend/before-deformation.jpg) | [Dark](frontend/after-deformation.jpg) | [Light](frontend/light-deformation.jpg) | [Mobile](frontend/mobile-deformation.jpg) |
| interferometry | [Before](frontend/before-interferometry.jpg) | [Dark](frontend/after-interferometry.jpg) | [Light](frontend/light-interferometry.jpg) | [Mobile](frontend/mobile-interferometry.jpg) |
| experiments | [Before](frontend/before-experiments.jpg) | [Dark](frontend/after-experiments.jpg) | [Light](frontend/light-experiments.jpg) | [Mobile](frontend/mobile-experiments.jpg) |
| data | [Before](frontend/before-data.jpg) | [Dark](frontend/after-data.jpg) | [Light](frontend/light-data.jpg) | [Mobile](frontend/mobile-data.jpg) |
| about | [Before](frontend/before-about.jpg) | [Dark](frontend/after-about.jpg) | [Light](frontend/light-about.jpg) | [Mobile](frontend/mobile-about.jpg) |
