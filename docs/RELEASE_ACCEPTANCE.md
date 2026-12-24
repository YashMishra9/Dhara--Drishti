# Viewer release acceptance

Use the [configurable acceptance suite](HOSTED_ACCEPTANCE.md) for a new hosted candidate, worker persistence, bounded load measurements and the release evidence archive. The #65 checks below are the historical baseline.

## What the evidence establishes

| Boundary | Check | Evidence or action |
|---|---|---|
| Published data | Native releases, manifests, signs, masks, history and export parity | [Three-city evidence](PROD05_MULTICITY.md#published-product-acceptance). Delhi is Grade B. Ahmedabad and Kolkata are Grade C, failed B1 at the extreme peaks and lack independent WS-C review. |
| Local viewer | All ten routes, keyboard city switching, delayed responses, touch controls, light/dark layout at 360–1920 px | Run the checks below and retain the [candidate checks](https://github.com/YashMishra9/Dhara--Drishti/pull/65/checks). No external model keys required. |
| Isolated infrastructure | TLS, insert-only PostGIS, startup, restart, refusal of damaged backups, restoration, outage detection and previous-image rollback | [ARM64 drill](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991353) and [rollback](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991236) at `048d128`. Require fresh green checks on the reviewed head. |
| Processing Centre | Existing isolated CPU, cancel, resume and synthetic output receipts | [Processing evidence](PROCESSING_ACCEPTANCE.md). No satellite-mode or scientific accuracy sign-off. |
| Hosted service | Open | VM, DNS, backup destination and Preview authorization required. A successful Vercel build alone cannot establish live API connectivity. |

## Candidate verification

Use a clean checkout, Python 3.11 virtual environment, Node 22, GitHub CLI and sufficient free space. Use a Linux shell for SHA checks. Keep the production environment and research workspace separate. The build reuses the processed product cache or fetches published derivatives only.

```bash
set -euo pipefail
df -h .
unset NEXT_PUBLIC_DHARA_API_URL DHARA_DATABASE_URL DHARA_REDIS_URL DHARA_RUNNER_TOKEN
python -m pip install -r requirements-cpu.lock
python -m pip install -e '.[api]'
python -m pip check
python -m ruff check scripts src/dhara_drishti/api tests/test_api_service.py
python -m ruff format --check scripts src/dhara_drishti/api tests/test_api_service.py
(
  cd frontend
  npm ci
  npm audit --audit-level=high
  npx playwright install chromium --only-shell --with-deps
  npm run lint
  npm run typecheck
  npm run format:check
  npm run build
  (cd public/downloads && sha256sum -c SHA256SUMS_deliverables.txt)
  npm test
  node scripts/check-release-perf.mjs
)
python -m pytest -q -rs
python scripts/check_release_latency.py
gh pr checks 65 --watch
```

Review skips by toolchain. For the disposable infrastructure runs, require `arm-staging` and `recovery` on the PR. Never run the Actions cleanup against persistent volumes. Caddy and FastAPI limit incoming bodies to 1,000,000 bytes. Chat separately limits its stream to 128 KiB. Native requests use `city_id`. Unknown top-level fields fail validation. A configured viewer must clear failed selections and reject mismatched geometry, release, units, CRS, dates or statistics.

### Performance procedure

Run the same scripts on the base and candidate without competing work. Chromium uses a 1440 × 900 viewport with third-party tiles blocked. Layer time ends at the first native band response and visible legend, before guaranteed final paint. Measurement latency runs from Locate to the available comparison control. The network counters cover page resources under `native-b0` and `data`, excluding worker traffic. The heap sample follows forced GC and excludes GPU memory. The API probe starts a private loopback service, queries three reference pixels and repeats 36 warm point requests with four clients.

Against `a76495c` the repeat Delhi → Ahmedabad → Kolkata → Delhi sequence dropped from 22 to 12 network revalidations (6,600 to 3,600 bytes). All seven visits retained one map canvas. Measured JS heap ranged from 15 to 20 MiB in both runs. Only digest-addressed display assets are reused without revalidation. Hash verification still runs. Treat wall times as observations, not service guarantees.

Windows loopback samples on 23 December 2026 used the same published inputs. The standalone candidate sample used the `0a84d0f` rendering changes. The later remote validator runs only with a configured API.

| Metric | Base | Candidate |
|---|---:|---:|
| Initial Delhi layer, ms | 4,428 | 3,996 |
| Median of six city switches, ms | 1,615.5 | 1,174.5 |
| Median of seven point interactions, ms | 903 | 936 |
| Warm API p50 / p95, ms | 29.70 / 35.84 | 28.46 / 37.54 |
| Elapsed for 36 concurrent-client requests, ms | 278.76 | 266.44 |

Point interaction time and API p95 increased in these individual runs. There is no evidence of a general latency improvement. Browser resource counters confirmed fewer revalidations even during a second run alongside other tests.

## Demonstration

1. In Delhi NCR open Movement map → Measure. Locate `28.52309929,77.07316832` and compare the JSON value of −83.9215087890625 mm/yr with the rounded relative LOS readout. Try `28.78085697,76.61473405` to show masked coverage. Do not interpret missing observations as zero.
2. Draw a polygon, compare the valid count with the total, export the report and ask Dhara about coverage. Show how a native pixel differs from a historical block. Positive LOS points toward the satellite. A single viewing geometry cannot establish vertical movement.
3. Switch to Ahmedabad (58 dates) and Kolkata (61 dates). Check that the old polygon clears, inspect the local history, then open City comparison. Explain the separate reference points, differing tracks, B1 failures and Grade C limitations. Show the published assets in Data catalogue.
4. Open Processing. Explain public read-only operation and show the [isolated CPU receipts](PROCESSING_ACCEPTANCE.md) without launching a city job.

## Release gates

- **Infrastructure owner** — authorize the [ARM64 staging procedure](../ops/README.md#staging-installation), DNS, protected Vercel Preview settings and encrypted off-host storage. Verify Preview requests, restore off-host copies, test alerts and record the rollback revision. Keep production unchanged until owner approval. Recheck the [hosted probe](../ops/probe.sh) after cutover.
- **Yash / WS-B** — privately deliver the three approved Kolkata chips and matching radar stack, geometry, sidecars and source provenance. Follow the [POSIX handoff and commands](PROCESSING_ACCEPTANCE.md#kolkata-crop-handoff). Sohan verifies hashes, bounded execution, lifecycle and recovery before accepting satellite mode.
- **Scientific reviewers** — retain the published limitations. Any independent validation claim needs corresponding review evidence. Neither deployment nor the crop test changes the grades.
