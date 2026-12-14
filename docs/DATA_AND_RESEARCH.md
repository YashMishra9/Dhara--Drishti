# Data and Research Registry

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.4 | **Status:** `VERIFIED` (`PH-02` Catalog, GNSS, CGWB, LiCSAR & NISAR Audits Complete; `PH-07`/`PH-08` Execution Active) | **Last Updated:** 2026-12-12

---

## 1. Epistemic Classification Legend

Every technical claim, source, and dataset property in this document is categorized strictly so the team never confuses hypotheses or proposals with verified facts:

| Label | Meaning |
|---|---|
| `VERIFIED` | Directly corroborated via primary documentation, official repositories, or peer-reviewed publication summaries |
| `RESEARCH FINDING` | Specific finding documented in cited literature or official mission communications |
| `PROPOSED` | Evidence-backed engineering recommendation awaiting team approval and/or local hardware verification |
| `TEAM ASSUMPTION` | Working premise adopted for planning (requires explicit monitoring) |
| `TO VERIFY` | Requires live catalog query, portal inspection, or local installation/execution during `PH-01`–`PH-03` |

---

## 2. Satellite Data Requirements

To support multi-temporal urban interferometric deformation mapping (`PROPOSED` technical direction), candidate satellite data must provide:

1. **Complex Phase Preservation (`SLC`):** Single Look Complex (`SLC`) products retaining amplitude and phase (never `GRD`, which discards phase).
2. **Consistent Acquisition Geometry:** Repeated acquisitions from the same relative orbit track, beam mode (e.g., Sentinel-1 Interferometric Wide `IW`), and polarization (`VV` or `HH` co-pol) over a multi-year span.
3. **Orbital Control & Auxiliary Geometry:** Precise orbit state vectors (`POEORB`/`RESORB` or mission equivalents) and a Digital Elevation Model (`DEM`, e.g., Copernicus GLO-30 or SRTM) for topographic phase removal and co-registration.
4. **Spatial Subset / Burst Metadata:** Sub-swath/burst boundaries enabling AOI-scoped staging (`asf_search` `SLC-BURST` + `burst2safe`, ~4% of a full SAFE archive per burst) rather than downloading full multi-GB frames.
5. **Temporal Continuity:** Sufficient repeat density without catastrophic multi-month outages that alias seasonal groundwater cycles or break pair-network connectivity.

---

## 3. Candidate Satellite Missions

| Mission | Band / Wavelength | Nominal Repeat | Primary Role in Dhara-Drishti | Why Relevant | Status |
|---|---|---|---|---|---|
| **Copernicus Sentinel-1** (ESA) | C-band (~5.6 cm) | **12-day in 2021–2022 archival window; 6-day nominal restored 24 June 2026 via S1C/1D** | Primary candidate SAR input for `B0` and `D3` sweeps | Free/open multi-year archive (2014–present), proven in published Delhi NCR, Kolkata, and Ahmedabad studies | `UNDER EVALUATION` (not an official mandate) |
| **NISAR** (NASA-ISRO) | L-band (~24 cm) & S-band (~9–10 cm) | 12-day nominal global | **Optional** spatial cross-check (`X1`) only | Named in `EYICPS#50` brief; L-band penetrates vegetation better than C-band, but validated record starts Oct 2026 | `UNDER EVALUATION` (Optional `DEC-05`) |

*(Commercial SAR missions such as ALOS-2, TerraSAR-X, and COSMO-SkyMed are excluded from core scope because Dhara-Drishti targets a free, repeatable workflow.)*

---

## 4. Sentinel-1 Research Direction (India-Specific Realities)

- **Historical vs. Updated Cadence Reality (`VERIFIED` via Copernicus Data Space Notice, 24 June 2026):** During our **2021–2022 pilot study window**, Indian cities were imaged on a **12-day nominal single-satellite cadence** (following Sentinel-1B's loss in Dec 2021), with periodic missing passes documented cleanly in `catalog_epochs`. Subsequently, on **24 June 2026**, ESA/Copernicus confirmed that Sentinel-1C and Sentinel-1D reached final orbital configuration and **re-established the nominal 6-day interferometric repeat cycle** (with legacy Sentinel-1A retiring on 29 June 2026). Accordingly, Dhara-Drishti no longer treats 12-day cadence as a permanent ongoing gap relative to Europe—though regional Indian pass continuity should always be verified empirically per city and time window via `audit_sar_catalog.py`.
- **Burst-Level Staging Advantage (`VERIFIED`):** ASF DAAC catalogs atomic Sentinel-1 bursts (`dataset='SLC-BURST'` via `asf_search`) representing ~4% of a full SAFE scene. Combined with `burst2safe` (`BSD-2-Clause`), burst subsets repackage cleanly into ESA SAFE directories accepted by `ISCE2`, `ISCE3`, `GMTSAR`, and `SNAP`.
- **Open Queries (`TO VERIFY` in `PH-02`):** Exact ascending/descending track numbers, burst IDs, and missed-acquisition gap timelines (e.g., 2021–2026) over Delhi NCR, Kolkata, and Ahmedabad.

---

## 5. NISAR as an Optional Opportunity

- **Data Maturity Timeline (`VERIFIED` via ASF NISAR Data User Guide):**
  - **January 2026:** Sample products released.
  - **February 2026:** Pre-calibration `BETA` subset (17 Oct 2025 – 20 Jan 2026).
  - **July 2026:** Global `PROVISIONAL` L-band products (17 Jun 2026 – 23 Oct 2026).
  - **6 November 2026:** Fully calibrated and `VALIDATED` Level 0–2 L-band products released for acquisitions from **21 October 2026** onward.
  - **2027 (Planned):** Reprocessing of the historical science-phase backlog prior to 21 October 2026 into validated products.
- **Product Characteristics (`VERIFIED`):** Level-2 **GUNW** provides unwrapped phase, coherence, connected components, and ionospheric phase screen layers on an **80 m** UTM/polar grid (plus 20 m geocoded wrapped phase), generated for Frequency A co-pol (`HH`/`VV`) primarily on nearest-neighbor 12-day pairs.
- **Distribution Split (`VERIFIED`):** NASA/JPL L-band products are openly served via **ASF DAAC / Earthdata Cloud**; ISRO's **Bhoonidhi** portal (`https://bhoonidhi.nrsc.gov.in`) distributes ISRO S-band products and India-interest EO catalogs.
- **Architectural Consequence:** Because validated L-band data covers only ~6 weeks as of December 2026, NISAR **cannot** produce multi-year `mm/yr` subsidence trends yet. Per `DEC-05`, NISAR remains optional and best scoped as differentiator `X1` (single-city spatial pattern cross-check) after core Sentinel-1 D3 deliverables succeed. Indian city revisit completeness remains `TO VERIFY`.

---

## 6. Existing Processed Deformation Products Worth Investigating

| Product / Service | Coverage & Resolution | Relevance to Dhara-Drishti | Key Caveats / Limitations | Status |
|---|---|---|---|---|
| **NASA OPERA `DISP-S1`** | North America only (`30 m` posting, mid-2016 onward) | **Benchmark reference only** (cannot supply Indian cities). `arXiv:2511.12051` documents `6–8 h` mean wall-clock per 15-date mini-stack dominated by **phase unwrapping**. | Excludes India (`VERIFIED`). Continental 30 m unwrapping dominance is a **hypothesis** for laptop city runs until profiled locally. | `VERIFIED` (Out-of-region benchmark) |
| **COMET `LiCSAR` & `LiCSBAS`** | Global tectonic/volcanic/subsidence frames (`5x20` looks ≈ `100 m × 100 m` / `~0.001°` grid; Alpine-Himalayan 1 km velocity layer) | Candidate **`B2` independent processor sanity check** or `D1` fallback. `LiCSBAS` (`GPL-3.0`) runs SBAS time series on LiCSAR products. | Request-driven and capacity-limited frames. While `COMET-LiCS-portal` covers major global urban hubs, exact active frame IDs (`OOOP_AAAAA_BBBBBB`) and recent pair completeness over Delhi NCR, Kolkata, and Ahmedabad remain `TO VERIFY`. | `UNDER EVALUATION` |
| **ASF `HyP3` (Burst InSAR / ARIA S1 GUNW)** | On-demand global Sentinel-1 pairs (`INSAR_ISCE_MULTI_BURST` at `80 m` / `40 m`; `ARIA S1 GUNW` at `90 m`) | Candidate **`B2` independent processor sanity check** or `D1` fallback feeding `MintPy` directly. Free tier: **8,000 credits/month** (`1 credit` for 1–4 pairs at 80 m or 1–3 pairs at 40 m; `5 credits` for 5–12 pairs at 80 m; `10 credits` for 13–15 pairs at 80 m; `60 credits/job` for ARIA GUNW). Paid `HyP3+` = `$0.05/credit`. | Runs `ISCE2` in ASF's cloud—outsourcing compute does not demonstrate a locally cheap model (`P7`). Monthly quotas cap large multi-city SBAS networks. | `VERIFIED` (Specs) / `UNDER EVALUATION` (Role) |
| **ESA CDSE `openEO`** | Global Copernicus archive | Free tier provides **10,000 credits/month** (`VERIFIED`). | Cloud execution optional (`DEC-03`). Native multi-temporal InSAR workflow maturity in `openEO` `TO VERIFY`. | `UNDER EVALUATION` |

---

## 7. Ground-Truth and Validation Data Requirements

- **Why `B0` Is Not Ground Truth:** Comparing budgeted `EXP-*` runs against `B0` only measures internal approximation error (`Delta_B0`), **not** absolute physical accuracy.
- **Independent Evidence Hierarchy (`VERIFIED` & `TO VERIFY`):**
  1. **Continuous Geodetic GNSS (`Grade A`):** UNR Nevada Geodetic Laboratory (`geodesy.unr.edu`) hosts stations **`DELH`** (`28.581° N, 77.091° E`, near SW Delhi / IGI / Dwarka) and **`DELI`** in the Indian Plate (`IN`) reference frame (`VERIFIED` in NGL station pages; exact active temporal overlap with 2021–2026 Sentinel-1 `TO VERIFY`). Equivalent UNR station IDs matching `KOLK` or `AHMD` were **not** found in NGL's station pages (`TO VERIFY` alternative CORS/IGS monument codes).
  2. **Published Peer-Reviewed City Maps (`B1` Sanity Check):** Independent Sentinel-1 studies exist for all three target cities (`Garg et al., 2022` for Delhi NCR; `Pandit et al., 2025` for Ahmedabad; `Thakur et al., 2026` for Kolkata; `URI, 2026` coastal study). Confirms hotspot location, sign, and order of magnitude, though same-sensor InSAR studies share radar limitations.
  3. **Ascending vs. Descending Cross-Geometry Consistency (`Grade B`):** Independent viewing tracks over the same period check spatial pattern invariance after geometric projection.
  4. **Presumed-Stable Zone Noise Floor:** Residual velocity scatter over non-subsiding bedrock/stable urban cores quantifies empirical precision floor.

---

## 8. Supplementary Sources (Groundwater and Context)

- **CGWB Groundwater Levels via NWIC NWDP / India-WRIS (`VERIFIED`):** Central Ground Water Board manual quarterly and 6-hourly telemetry groundwater depth levels (`m bgl`) are publicly served via **India-WRIS** (`https://indiawris.gov.in/wris/`) and programmatically over complete TLS via the **NWIC National Water Data Portal CKAN API & CSV exports** (`https://nwdp.nwic.gov.in`, `license_id: other-open`; resolves `indiawris.gov.in`'s missing Sectigo intermediate CA in strict `certifi`/OpenSSL verification and `404` on `/swagger-ui/index.html`). Verified PH-02 audit-box station counts ([PH02_ACCEPTANCE.md](PH02_ACCEPTANCE.md#reference-and-cgwb-well-density-audit)): **Delhi NCR SW pilot** (`196.78 km^2`): `10` manual quarterly wells (`5.08 / 100 km^2`, all `10` active `2021–2022`) + `9` telemetry wells (`4.57 / 100 km^2`, Nov `2022–2025`, `127` manual across wider NCR metro); **Kolkata** (`272.83 km^2`): `39` manual quarterly wells (`14.29 / 100 km^2`, `17` active `2021–2022`) + `2` telemetry wells (`2023–2025`); **Ahmedabad** (`254.89 km^2`): `4` manual quarterly wells (`1.57 / 100 km^2`, `3` active `2021–2022` across 2 spatial neighborhoods due to co-located `Vatwa Pz-I/Pz-III`, plus `3` co-located `Bopal` wells in wider metro box) + `2` telemetry wells (`2023–2025`). Used strictly for post-core physical attribution (`X2`), not standalone deformation mapping.
- **Land-Cover / Built-Up Masks (`TO VERIFY`):** Sentinel-2 or WorldCover masks help stratify urban vs. vegetated/cropland pixels when diagnosing C-band coherence drops.

---

## 9. Technology Stack Evaluation and Provisional Recommendation (`PART 3`)

Candidate tools perform **distinct roles** across the pipeline (`Input Packaging`, `Co-registration & IFG`, `Phase Linking`, `Phase Unwrapping`, `Time-Series Inversion`, or `Managed Cloud Products`) and are **not** interchangeable 1-to-1 substitutes.

### 9.1 Structured Comparison of Candidate InSAR Technologies

| Tool / Platform | Pipeline Role (`Purpose`) | CPU Compatibility | Practical Memory (`RAM`) & Disk | Installation & OS (`Windows` / `Linux` / `WSL2`) | Licensing & Restrictions | Inputs / Outputs | Integration Ecosystem | Maintenance Status | Suitability for Student Laptop Team |
|---|---|---|---|---|---|---|---|---|---|
| **`asf_search` + `burst2safe`** | Atomic Sentinel-1 burst query, download (~4% scene size), & SAFE repackaging | Pure Python / CPU (`VERIFIED`) | Low RAM; cuts raw SLC disk by ~95% vs full frames (`RESEARCH FINDING`) | Clean `pip` / `conda-forge` cross-platform (`VERIFIED`) | `BSD-2-Clause` (`VERIFIED`) | ASF `SLC-BURST` -> standard ESA `SAFE` | Feeds `ISCE2`, `ISCE3`, `GMTSAR`, `SNAP` directly | Active (ASF DAAC / HyP3 team) | **Essential enabler** for laptop disk/bandwidth feasibility (`PROPOSED`) |
| **`ISCE2` (`topsStack`)** | Sentinel-1 TOPS co-registration (with ESD), IFG generation, & unwrapping orchestration | CPU-bound multi-process Python/C++ (`VERIFIED`) | **16–32 GB RAM** rec. (8 GB tight; burst subsetting helps); **NVMe SSD** essential | `conda-forge` on **Linux / macOS / WSL2** (no native Windows); requires `isce.rc`/env setup & GCC/GDAL pins | **`Apache-2.0`** (`EAR99` note) (`VERIFIED`) | ESA `SAFE` + orbits + DEM -> IFGs, coherence, unwrapped stacks | **Native first-class input** to `MintPy` (`load_data.py -H isce`); compatible with `burst2safe` | **Maintenance mode** (JPL shifted R&D to `ISCE3`, community PRs active) | **High (`PROPOSED` Primary):** Most battle-tested open CPU stack for Sentinel-1 SBAS + `MintPy` |
| **`ISCE3` (`COMPASS` / `s1-reader`)** | Geocoded burst CSLC production (`CSLC-S1`) & general SAR library | CPU (`isce3-cpu`) & optional CUDA (`isce3-cuda`) (`VERIFIED`) | Moderate–high; designed for streaming bursts (`TO VERIFY` exact laptop RAM) | Clean modern `conda-forge` on **Linux / WSL2** (no native Windows) (`VERIFIED`) | **`Apache-2.0`** (`VERIFIED`) | Sentinel-1 SAFE/bursts -> Geocoded `CSLC` HDF5 | Designed primarily to feed **`Dolphin`** (`D2`), not classic SBAS IFGs | **Active** (NASA/JPL NISAR & OPERA) | **Medium:** Best reserved for `D2` switch-over; newer & heavier than needed for initial `B0` SBAS |
| **`Dolphin`** (`isce-framework`) | PS/DS phase linking & covariance estimation (`D2` path); wraps `tophu`/`spurt`/`snaphu-py` | Supports CPU; uses **JAX** (optional CUDA acceleration) (`VERIFIED`) | Memory-streaming (`few GB` RAM claimed in OPERA; laptop CPU timing `TO VERIFY`) | `pip` / `conda-forge` (`Linux` / `WSL2` rec.) (`VERIFIED`) | Dual **`BSD-3-Clause OR Apache-2.0`** (`VERIFIED`) | Co-registered/geocoded SLC stack -> wrapped phase series + unwrapped IFGs | Needs external co-registered SLCs (`COMPASS`/`ISCE2`) + `Dolphin2MintPy` bridge for `MintPy` | **Active** (NASA/JPL OPERA) | **Medium (`D2` Switch-over):** Adds integration complexity; reserve unless `PH-05` profiling shows phase linking dominates |
| **`MintPy`** | Time-series SBAS inversion, phase-closure & bridging unwrapping checks, DEM/tropo corr., LOS velocity + fit std error | Pure Python/Cython CPU (`VERIFIED`) | Lightweight on burst-cropped stacks (`TO VERIFY` exact RAM per city) | Very easy **`conda-forge`** install (`Linux`, `WSL2`, `macOS`, pure Python deps on Windows) (`VERIFIED`) | **`GPL-3.0-or-later`** (copyleft if modified & redistributed) (`VERIFIED`) | Native loaders for `ISCE2`, `HyP3`, `GMTSAR`, `SNAP`, `ARIA` -> HDF5/GeoTIFF velocity & std error | Universal convergence point across stacks (`ISCE2`, `GMTSAR`, `HyP3`, `Dolphin2MintPy`) | **Highly active** (`insarlab/MintPy`) | **Essential (`PROPOSED` Primary):** Cleanest, best-documented Python time-series engine |
| **`SNAPHU` / `snaphu-py`** | 2D statistical-cost network-flow phase unwrapping | CPU (largely single-threaded per tile/pair; tiling cuts RAM) (`VERIFIED`) | Heavy CPU/RAM bottleneck candidate on large frames; tiling manages RAM | `conda-forge` / Linux / WSL2 (`snaphu-py` + `isce2` bundled binary) (`VERIFIED`) | **`snaphu-py` Apache/BSD, BUT Stanford `SNAPHU` C code has non-commercial restrictions** (`VERIFIED`) | Wrapped phase + coherence -> unwrapped phase + connected components | Default unwrapper in `ISCE2` (`-u snaphu`), `GMTSAR`, `SNAP` | Stable legacy C core; active `snaphu-py` wrapper | **High accuracy, license caveat:** Viable for non-commercial student research; audit/benchmark permissive `tophu` in parallel |
| **`tophu` & `spurt`** (`isce-framework`) | `tophu`: multi-scale tiled 2D unwrapping; `spurt`: 3D ECMF spatiotemporal unwrapping | CPU multi-core tiling (`tophu`) (`VERIFIED`) | Lower peak memory via multi-scale tiling (`RESEARCH FINDING`; laptop timing `TO VERIFY`) | `pip` / `conda-forge` Python packages (`VERIFIED`) | Dual **`Apache-2.0 OR BSD-3-Clause`** (fully permissive!) (`VERIFIED`) | Wrapped IFG stacks -> unwrapped phase | Native inside **`Dolphin`**; standalone integration with `ISCE2 topsStack` + `MintPy` `TO VERIFY` | **Active** (`isce-framework`) | **High potential for `D3`/licensing**, pending `ISCE2` integration check |
| **`GMTSAR` / `PyGMTSAR`** | End-to-end Sentinel-1 TOPS alignment, IFGs, & `SNAPHU` SBAS | Linear CPU core scaling; CPU-only (`VERIFIED`) | Very lightweight (**2–4 GB min RAM** tiled; 8–16 GB rec.) (`VERIFIED`) | Compiled from source (`autoconf`/`make` + `GMT` + `netCDF` on Linux/WSL2); `PyGMTSAR` via pip/docker | **`GPL-3.0`** (`VERIFIED`) | ESA SAFE + orbits + DEM -> IFGs & unwrapped grids | Integrates natively with `MintPy` (`smallbaselineApp.py`) | **Active** | **Strong Local Fallback (`PROPOSED`):** Best backup if `ISCE2` RAM or `conda` pins fail on student laptops |
| **`ESA SNAP` (`S1TBX` / `gpt`)** | GUI & CLI (`gpt`) Sentinel-1 TOPS co-registration, IFGs, & `SNAPHU` export | CPU multi-threaded Java (`VERIFIED`) | **Heavyweight (`16–32+ GB` RAM rec.)**; notorious `Java heap space` crashes without strict cache tuning (`VERIFIED`) | Cross-platform native installers (**Windows**, Linux, macOS) (`VERIFIED`) | **`GPL-3.0`** (`VERIFIED`) | ESA SAFE -> `BEAM-DIMAP` / GeoTIFF | Feeds `MintPy` (`prep_snap.py`) or `StaMPS` (`SNAP2STAMPS`) | Active (ESA) | **Low for multi-year `D3`:** Too RAM-heavy and crash-prone for automated multi-city laptop sweeps; small spot-checks only |
| **`ASF HyP3` (Multi-Burst InSAR)** | Cloud-hosted `ISCE2` burst IFG generation (`80 m` / `40 m`) | Cloud (zero local compute; hides upstream CPU) (`VERIFIED`) | Negligible local RAM/disk; **8,000 free credits/month** (`VERIFIED`) | Python `hyp3_sdk` (any OS) (`VERIFIED`) | Open Apache SDK; `HyP3+` `$0.05/credit` (`VERIFIED`) | ASF Burst IDs -> MintPy-ready GeoTIFFs | Official `HyP3 + MintPy` tutorials (`asf.alaska.edu`) | Active (NASA ASF) | **Ideal `B2` sanity check & `D1` fallback** (cannot prove local `P7` compute savings alone) |
| **`COMET LiCSAR` + `LiCSBAS`** | Pre-processed Sentinel-1 frames (~100 m / `~0.001°`) + SBAS | `LiCSBAS`: lightweight Python CPU (`VERIFIED`) | Light local RAM/disk; capacity-limited request frames (`VERIFIED`) | `LiCSBAS` via Python/Bash (`Linux`/`WSL2`) (`VERIFIED`) | **`GPL-3.0`** (`VERIFIED`); Copernicus open outputs | Frame tarballs -> SBAS velocity & std error | End-to-end `LiCSAR -> LiCSBAS` ecosystem | Active (COMET/NERC) | **Secondary `B2` sanity check / `D1` reference**; exact Delhi/Kolkata/Ahmedabad frame completeness `TO VERIFY` |
| **`PyRate`** | Python MPI SBAS time-series inversion | CPU (MPI) (`VERIFIED`) | Moderate | Archive repo | **`Apache-2.0`** (`VERIFIED`) | GAMMA / ROI_PAC -> velocities | Superseded in community by `MintPy` | **Archived** (Geoscience Australia public archive) (`VERIFIED`) | **Excluded:** Archived; use active `MintPy` instead |

### 9.2 Recommended Provisional Processing Stack (`PROPOSED` — Research-Based)

**Status:** **`PROPOSED`** (`DEC-09`) — Based on primary documentation and ecosystem compatibility; **NOT yet experimentally verified on team laptop hardware** (`PH-01`/`PH-02` smoke test required before locking).

1. **Data Discovery & Burst Staging (`MOD-03`):** **`asf_search` + `burst2safe`** (`BSD-2-Clause`) — Fetches only bursts covering the study city (~4% of full SAFE size), cutting bandwidth and disk footprint prior to local compute.
2. **Co-registration, Interferogram Generation & Unwrapping (`MOD-04`, `MOD-05`):** **`ISCE2` (`topsStack`, `Apache-2.0`)** installed via `conda-forge` inside **Linux or Windows WSL2 (Ubuntu)**, running on CPU with `SNAPHU` (`-u snaphu`) for baseline accuracy in urban/vegetated transitions while benchmarking permissive **`tophu`** (`Apache-2.0/BSD-3-Clause`) as a parallel licensing/speed candidate.
3. **Time-Series Inversion, Error Screening & Velocity (`MOD-06`):** **`MintPy` (`GPL-3.0-or-later`)** via `conda-forge` — Native `ISCE2` ingestion, phase-closure triplet checks, MST bridging, DEM residual handling, optional tropospheric screening, and formal `LOS` velocity + standard-error export.
4. **Pipeline Glue, Telemetry & Cartography (`MOD-01`, `MOD-02`, `MOD-07`–`MOD-09`):** Pure Python (`numpy`, `scipy`, `rasterio`, `pyproj`, `psutil`, `matplotlib`, `pyyaml`/`pydantic`).

### 9.3 Rationale for Provisional Stack
- **Minimum Friction Integration:** `burst2safe -> ISCE2 topsStack -> MintPy` is the most thoroughly documented open-source Sentinel-1 SBAS chain (`ASF`, `ISCE`, and `MintPy` reference workflows) without forcing custom metadata adapters.
- **CPU-Only & Laptop-Aware:** Runs without CUDA; combining atomic burst cropping (`burst2safe`) with `ISCE2` burst-subsetting avoids full-swath memory blowups while keeping `MintPy` lightweight.
- **Small Dependency Surface:** Avoids heavy JVM heap crashes (`ESA SNAP`), avoids archived software (`PyRate`), and avoids forcing complex `COMPASS` + `Dolphin` + `Dolphin2MintPy` bridges before profiling proves phase linking is even the bottleneck.

### 9.4 Fallback Options & Unresolved Compatibility Checks
- **Local CPU Fallback:** **`GMTSAR` (or `PyGMTSAR`) + `MintPy`** (`GPL-3.0`) if `ISCE2` `conda-forge` dependency pinning or 16 GB RAM limits block team laptops during `PH-01`/`PH-02`.
- **Cloud / Pre-Processed Fallback (`D1` / `B2`):** **`ASF HyP3` Multi-Burst InSAR (`8,000` free credits/month) + `MintPy`** if raw SLC co-registration/unwrapping proves infeasible on laptop hardware (recording all credit/queue costs transparently).
- **`D2` Switch-Over (`PH-06` Triggered Only):** **`ISCE3` (`COMPASS` `isce3-cpu`) + `Dolphin` (`tophu`/`spurt`) + `Dolphin2MintPy`** if `PH-05` profiling shows phase linking dominates runtime instead of unwrapping.
- **Unresolved Compatibility Checks (`TO VERIFY` in `PH-01`–`PH-02`):**
  1. Team laptop OS/RAM/NVMe SSD inventory and `WSL2` Ubuntu `conda-forge` installation stability for `isce2` + `mintpy` + `burst2safe`.
  2. Whether `burst2safe` reconstructed SAFE directories execute cleanly inside `ISCE2` `stackSentinel.py` over Indian city burst footprints (`--all-anns` / orbit matching).
  3. Whether permissive `tophu` (`Apache-2.0/BSD-3-Clause`) can wrap `ISCE2` interferograms cleanly without depending on `SNAPHU`'s non-commercial Stanford C license (and checking whether `e-Yantra` academic use complies with SNAPHU terms).
  4. Whether `MintPy` (`GPL-3.0-or-later`) copyleft aligns with the team's planned repository license.

---

## 10. Licensing and Usage Considerations

- **Copernicus Sentinel-1 Data (`VERIFIED`):** EU free, full, and open policy permits academic and commercial reuse with standard attribution (*"Copernicus Sentinel data [Year]"*).
- **NASA Earthdata / NISAR / ASF Products (`VERIFIED`):** Open NASA Earth Science data policy.
- **Software Licenses (`VERIFIED`):** Core stack blends `BSD-2-Clause` (`burst2safe`), `Apache-2.0` (`ISCE2`), `GPL-3.0-or-later` (`MintPy`), and Stanford `SNAPHU`'s historical non-commercial clause. Permissive unwrappers (`tophu`, `spurt`: `Apache-2.0 OR BSD-3-Clause`) mitigate any downstream commercial constraint if needed.
- **NWIC NWDP / CGWB Terms (`VERIFIED`):** CKAN dataset metadata marks CGWB groundwater exports `Other (Open)` (`license_id: other-open`, `isopen: true`), and NWDP's [Copyright Policy](https://nwdp.nwic.gov.in/footer/copyrightPolicy) permits free reproduction in any format/media with source attribution (subject to non-misleading reproduction and third-party copyright exclusions). ISRO Bhoonidhi S-band API/student terms remain deferred to optional `PH-09` (`X1`).

---

## 11. Known Technical Limitations

1. **Historical 12-Day Cadence & Archival Gaps (2021–2025):** Following Sentinel-1B's end of mission, archival stacks in 2021–2025 experienced 12-day single-satellite acquisition with periodic gaps that can weaken network connectivity and alias monsoon cycles; Copernicus restored the nominal 6-day repeat with Sentinel-1C/1D on 24 June 2026.
2. **C-Band Vegetation Decorrelation:** Agricultural/deltaic fringes (notably Kolkata's periphery) lose phase stability quickly at ~5.6 cm wavelength.
3. **LOS vs. Vertical Ambiguity:** Single-track InSAR yields 1D line-of-sight deformation, mixing vertical and horizontal vectors.
4. **Spatial Autocorrelation:** Spatial filtering, multilooking, and atmospheric screens correlate adjacent pixels, requiring block-sampled statistics.
5. **Short NISAR Validated Record:** Post-21 Oct 2026 validated span precludes standalone multi-year rate estimation in late 2026.

---

## 12. Research References and Sources

| Name | Provider / Publication | Exact URL | Relevance | Evidence Supported | Access | Limitations | Status | Access date |
|---|---|---|---|---|---|---|---|---|
| ASF DAAC Sentinel-1 & Burst Extractor | NASA / ASF DAAC | https://search.asf.alaska.edu/ | Primary Sentinel-1 IW SLC & atomic burst catalog | Free open access to Sentinel-1 SLC and `SLC-BURST` granules (~4% of full scene) via Earthdata Login & `asf_search` | Free NASA Earthdata Login | Exact city track/gap counts require live `asf_search` query | `VERIFIED` | 2026-12-07 |
| `burst2safe` Repository | NASA ASF HyP3 (`ASFHyP3`) | https://github.com/ASFHyP3/burst2safe | Repackages ASF burst SLCs into ESA SAFE for local tools | `BSD-2-Clause` license; `conda-forge` available; compatible with `ISCE2` `TopsStack`, `ISCE3`, `GAMMA` | Open GitHub / conda-forge | Two-epoch Indian burst reconstruction and CPU co-registration verified in [PH-02](PH02_ACCEPTANCE.md) | `VERIFIED` | 2026-12-07 |
| Sentinel-1 India Coverage Thread | ESA STEP Forum (Nuno Miranda / ESA) | https://forum.step.esa.int/t/s1a-loss-of-data-incomplete-s1c-s1d-coverage/45830 | Explains realistic Indian Sentinel-1 cadence | S1A end planned 29 Jun 2026; S1C/S1D not meant to boost Indian baseline capacity; gaps occur | Public web forum | Community thread; city-specific gap dates require ASF query | `VERIFIED` | 2026-12-06 |
| Copernicus Data Space & `openEO` | ESA / European Commission | https://dataspace.copernicus.eu/ | Open license & optional CDSE cloud credits | Free/open EU data license with attribution; CDSE openEO provides 10,000 free credits/month | Free CDSE registration | Credit depletion on heavy runs; native InSAR openEO workflows `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| `ISCE2` Repository | NASA JPL / `isce-framework` | https://github.com/isce-framework/isce2 | Provisional primary CPU co-registration & IFG processor | `Apache-2.0`; `topsStack` with ESD & `snaphu`/`icu`; `conda-forge`; CPU-bound; maintenance mode | Open GitHub / conda-forge | Linux/WSL2 only (no native Windows); 16–32 GB RAM & NVMe rec. | `VERIFIED` | 2026-12-07 |
| `ISCE3` & `COMPASS` | NASA JPL / OPERA-ADT | https://github.com/opera-adt/COMPASS | Alternative modern burst CSLC co-registration engine | `Apache-2.0`; active JPL R&D; `isce3-cpu` & `isce3-cuda` on `conda-forge` | Open GitHub / conda-forge | Linux/WSL2 only; outputs CSLCs aimed at `Dolphin`, not classic SBAS | `VERIFIED` | 2026-12-07 |
| `Dolphin` (`isce-framework`) | NASA JPL / `isce-framework` | https://github.com/isce-framework/dolphin | `D2` phase-linking switch-over option + unwrappers | Dual `BSD-3-Clause OR Apache-2.0`; memory-streaming PS/DS; wraps `snaphu-py`, `tophu`, `spurt`; optional JAX GPU | Open GitHub / conda-forge | Requires co-registered stack + `Dolphin2MintPy` bridge; CPU speed `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| `tophu` & `spurt` | NASA JPL / `isce-framework` | https://github.com/isce-framework/tophu | Permissive tiled 2D (`tophu`) / 3D (`spurt`) unwrappers | Both dual **`Apache-2.0 OR BSD-3-Clause`**; `tophu` cuts peak unwrapping memory via multi-scale parallel tiles | Open GitHub / PyPI | Direct integration inside `ISCE2 topsStack` + `MintPy` `TO VERIFY` | `VERIFIED` | 2026-12-07 |
| `MintPy` Repository | `insarlab` (Univ. Miami / JPL) | https://github.com/insarlab/MintPy | Provisional primary time-series inversion & velocity engine | `GPL-3.0-or-later`; active; `conda-forge`; ingests `ISCE2`, `HyP3`, `GMTSAR`, `SNAP`, `ARIA`; closure + bridging | Open GitHub / conda-forge | Copyleft if modified & redistributed | `VERIFIED` | 2026-12-07 |
| `GMTSAR` Repository | Scripps / `gmtsar` | https://github.com/gmtsar/gmtsar | Lightweight local CPU fallback processor | `GPL-3.0`; linear CPU scaling; low RAM via tiling/patching (2–4 GB min in optimized setups); feeds `MintPy` | Open GitHub (source build) | Requires compiling GMT/netCDF on Linux/WSL2 | `VERIFIED` | 2026-12-07 |
| `ESA SNAP` & `SNAP2STAMPS` | ESA | https://step.esa.int/main/toolboxes/snap/ | Cross-platform SAR toolbox (evaluated & deferred) | `GPL-3.0`; native Windows/Linux/macOS; heavy `16–32+ GB` RAM / JVM heap space bottleneck | Free ESA installer | Unreliable on multi-year laptop stacks without strict heap/cache tuning | `VERIFIED` | 2026-12-07 |
| `PyRate` Repository | Geoscience Australia | https://github.com/GeoscienceAustralia/PyRate | Evaluated historical SBAS Python tool | `Apache-2.0`; **officially public-archived** on GitHub | Open GitHub archive | Unmaintained/archived; superseded by `MintPy` | `VERIFIED` | 2026-12-07 |
| ASF `HyP3` Credit & Burst Docs | NASA / ASF DAAC | https://hyp3-docs.asf.alaska.edu/ | `B2` sanity check & `D1` cloud fallback | 8,000 free credits/mo; Burst InSAR 1 cr (1–4 pairs 80 m / 1–3 pairs 40 m), 5 cr (5–12 pairs 80 m), 10 cr (13–15 pairs 80 m); `HyP3+` $0.05/cr | Free Earthdata Login | Outsourcing compute does not demonstrate local `P7` efficiency | `VERIFIED` | 2026-12-07 |
| COMET `LiCSAR` & `LiCSBAS` | COMET / NERC | https://comet.nerc.ac.uk/COMET-LiCS-portal/ | `B2` / `D1` ready-made frames & SBAS wrapper | `LiCSBAS` is `GPL-3.0`; default LiCSAR `5x20` looks ≈ `100 m × 100 m` / `~0.001°` | Public portal & GitHub | Request-driven frames; exact Indian city frame IDs & gaps `TO VERIFY` | `VERIFIED` | 2026-12-07 |
| OPERA `DISP-S1` & `arXiv:2511.12051` | NASA JPL / OPERA | https://arxiv.org/abs/2511.12051 | Motivates unwrapping bottleneck hypothesis | North America only; `6–8 h` mean mini-stack runtime dominated by phase unwrapping | Open arXiv preprint | Out of region (North America); city laptop CPU profile unmeasured | `VERIFIED` | 2026-12-06 |
| NISAR Data Availability & GUNW | NASA / ASF DAAC | https://nisar-docs.asf.alaska.edu/ | Optional `X1` spatial cross-check feasibility | Validated L0–L2 released 6 Nov 2026 (from 21 Oct 2026); provisional 17 Jun–23 Oct 2026; backlog 2027; GUNW `80 m` | Open via Earthdata Cloud / ASF | ~6-week validated record in Dec 2026; Indian revisit `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| ISRO Bhoonidhi Portal | ISRO / NRSC | https://bhoonidhi.nrsc.gov.in | Indian hub for NISAR S-band & EO data | Hosts ISRO S-band SAR products & Indian EO catalogs | Portal registration | Programmatic API & student access terms `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| UNR Nevada Geodetic Lab (`DELH` / `DELI`) | Univ. of Nevada, Reno | https://geodesy.unr.edu/NGLStationPages/stations/DELH.sta | Candidate independent GNSS check for Delhi NCR | Station `DELH` located at `28.581° N, 77.091° E` (near SW Delhi) + `DELI` in `IN` plate frame; `KOLK`/`AHMD` not found under those codes | Open NGL portal | Exact operational overlap with 2021–2026 Sentinel-1 `TO VERIFY` | `VERIFIED` | 2026-12-07 |
| Delhi NCR Study (Garg et al., 2022) | *Nature Scientific Reports* | https://doi.org/10.1038/s41598-021-04193-9 | `B1` sanity check for Delhi NCR | Sentinel-1 IW ascending & descending (2014–2020): Kapashera >11–17 cm/yr LOS; Faridabad ~3 cm/yr; Dwarka reversal | Open access journal | Same-sensor InSAR (not independent ground truth); exact track numbers in supp. `TO VERIFY` | `VERIFIED` | 2026-12-07 |
| Ahmedabad Study (Pandit et al., 2025) | *ISPRS Annals* (`X-G-2025`) | https://isprs-annals.copernicus.org/articles/X-G-2025/613/2025/ | `B1` sanity check for Ahmedabad | Descending Sentinel-1A IW SBAS + SNAPHU (Apr 2020–Dec 2023): SW/SE LOS `-1.5` to `-3.5 cm/yr` correlated with CGWB | Open access ISPRS | Single geometry descending; same-sensor InSAR | `VERIFIED` | 2026-12-07 |
| Kolkata Study (Thakur et al., 2026) | *ISPRS Annals* (`XI-3-2026`) | https://isprs-annals.copernicus.org/articles/XI-3-2026/943/2026/ | `B1` sanity check for Kolkata | PS-InSAR Sentinel-1 (2017–2023): 122 SLCs / 121 pairs / ~196 sq km; mean `-2.8` to `-5.5 mm/yr` with localized hotspots | Open access ISPRS | PS-only coverage; exact track numbers & delta margin sparsity `TO VERIFY` | `VERIFIED` | 2026-12-07 |
| URI Indian Coastal Study (2026) | Univ. of Rhode Island | https://web.uri.edu/gso/news/uri-led-study-reveals-widespread-coastal-subsidence-across-india/ | National context & exposure evidence | 2016–2024 Sentinel-1 along ~7,500 km coast; flags Kolkata/Ahmedabad hotspots & groundwater link | Public release | Underlying VT thesis (`vtechworks`) full track metadata `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Global 48 Coastal Cities (Nguyen et al., 2022) | *Nature Sustainability* | https://www3.ntu.edu.sg/CorpComms2/Releases/NR2022/NR_220920_sinkingcities/ | Confirms compute barrier in multi-city InSAR | Global 48-city Sentinel-1 analysis (2014–2020) highlights high compute barriers | Press release | Journal full-text compute specs `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Long-Baseline Slow Deformation (Higgins & Wdowinski, 2025) | *Remote Sensing* (MDPI) | https://doi.org/10.3390/rs17142420 | Supports `D3` sparse long-baseline network lever | Long-temporal, short-perp-baseline (`<5 m`) pairs lower threshold to 2–3 mm/yr for coherent targets | Open access MDPI | Validated outside India; monsoon seasonality in India `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Deep Learning Deformation Detection (Anantrasirichai et al., 2020) | *arXiv* (`2005.03221`) | https://arxiv.org/abs/2005.03221 | Supports parking detect-first ML | Sparse velocity fields & lack of real labeled deformation datasets require synthetic training | Open arXiv | No Indian labeled urban subsidence set exists | `VERIFIED` | 2026-12-06 |
| CGWB Groundwater via NWIC NWDP & India-WRIS | CGWB / NWIC (Ministry of Jal Shakti) | https://nwdp.nwic.gov.in/ | `X2` groundwater attribution & indirect checks | Manual quarterly & 6-hourly telemetry (`m bgl`) CSVs/API over complete TLS (`Other (Open)`); `2021–2022` active wells: `10` Delhi SW, `17` Kolkata, `3` Ahmedabad (`9`/`2`/`2` 2023–2025 telemetry) | Open CKAN CSV & API w/ attribution | `indiawris.gov.in` omits Sectigo intermediate CA under `certifi`; Ahmedabad compact box sparse (`N=3`, 2 clusters); Kolkata 2023 district-rename duplicates; telemetry spikes require QC | `VERIFIED` | 2026-12-10 |

---

## 13. Comparative City Feasibility Assessment & Pilot Recommendation (`PART 4`)

### 13.1 City Comparison Matrix

The [PH-02 catalog snapshot](PH02_ACCEPTANCE.md#catalog-results) verifies 2021–2026 Sentinel-1 IW VV burst IDs, tracks and observed gaps for the three compact audit boxes. Delhi and Kolkata each have full-box ascending and descending series. Ahmedabad has full-box descending coverage on track 34 and no intersecting ascending records in either query. The tables below retain the original literature and broader-city feasibility context.

| Feasibility Criterion | Delhi NCR | Kolkata | Ahmedabad |
|---|---|---|---|
| **Sentinel-1 acquisition history & orbits** | Literature proves 2014–2020 Sentinel-1 IW **ascending & descending** tracks (`Garg et al., 2022`, `VERIFIED`); 2021–2026 track/gap inventory `TO VERIFY`. | Literature proves 2017–2023 Sentinel-1 IW coverage (122 SLCs / 121 pairs, `Thakur et al., 2026`, `VERIFIED`); asc/desc tracks & 2021–2026 gaps `TO VERIFY`. | Literature proves Apr 2020–Dec 2023 Sentinel-1A IW **descending** 12-day coverage (`Pandit et al., 2025`, `VERIFIED`); ascending & 2024–2026 gaps `TO VERIFY`. |
| **Temporal cadence & India gap risk** | 12-day single-satellite cadence in 2021–2025 archival window (6-day nominal restored 24 June 2026 via S1C/1D); exact missed dates `TO VERIFY`. | Same 2021–2025 12-day archival cadence + high monsoon/tropical decorrelation risk (`RESEARCH FINDING`); gaps `TO VERIFY`. | Same 2021–2025 12-day archival cadence; semi-arid climate reduces seasonal vegetation decorrelation (`TEAM ASSUMPTION`); gaps `TO VERIFY`. |
| **SLC burst availability (`burst2safe`)** | Full ASF Sentinel-1 SLC/burst archive free (`VERIFIED`); exact burst IDs over SW Delhi–Faridabad `TO VERIFY`. | Full ASF archive free (`VERIFIED`); exact bursts over 196 sq km city core `TO VERIFY`. | Full ASF archive free (`VERIFIED`); exact bursts over Bopal/Vatva–Ahmedabad `TO VERIFY`. |
| **Study-area extent & CPU burden** | Full NCR is very large (`HIGH` if uncropped), **but** burst-cropping (`burst2safe`) isolates SW Delhi–Faridabad efficiently (`HYPOTHESIS`). | Small city proper (~196 sq km in `Thakur et al.`), **but** deltaic periphery requires careful PS+DS / unwrapping handling (`HIGH` algorithmic risk). | Moderate compact urban footprint (`LOW–MODERATE` expected compute burden, unmeasured on laptop). |
| **Published deformation studies (`B1`)** | **Strong (`VERIFIED`):** `Garg et al. (2022)` maps Kapashera (`>11–17 cm/yr` LOS), Faridabad (`~3 cm/yr`), Dwarka. | **Strong (`VERIFIED`):** `Thakur et al. (2026)` maps `-2.8` to `-5.5 mm/yr` mean + hotspots; `URI (2026)`; `Chatterjee et al. (2006/2007)`. | **Strong (`VERIFIED`):** `Pandit et al. (2025)` maps SW/SE hotspots `-1.5` to `-3.5 cm/yr` LOS; `URI (2026)`. |
| **Independent ground truth (`GNSS` / `CGWB`)** | **Best candidate:** UNR NGL lists `DELH` (`28.581° N, 77.091° E`, near SW Delhi) & `DELI` (`VERIFIED` station pages; 2021–2026 overlap `TO VERIFY`). CGWB via India-WRIS `TO VERIFY`. | `KOLK` **not** confirmed on UNR NGL station pages; dense public GNSS `TO VERIFY`. CGWB `TO VERIFY`. | `AHMD` **not** confirmed on UNR NGL station pages; public GNSS `TO VERIFY`. CGWB correlation cited in `Pandit et al. (2025)` (raw export `TO VERIFY`). |
| **C-band coherence & debugging SNR** | **High urban coherence & highest SNR (`cm/yr`)** — ideal for catching pipeline bugs early (`B0` debugging). | **Low deltaic fringe coherence & subtle `mm/yr` rates** — high risk of unwrapping collapse on first baseline, essential later test of true `mm/yr` claim. | **Good semi-arid urban coherence & moderate `cm/yr` rates** — strong candidate backup if Delhi NCR has gaps/too many bursts. |
| **Current Feasibility Status** | **`PROPOSED` Pilot Recommendation** | `UNDER EVALUATION` (Mandatory `PH-08` multi-city test) | `UNDER EVALUATION` (Designated Backup Pilot & `PH-08` test) |

### 13.2 Pilot City Recommendation (`PROPOSED` — Subject to Verification Gate & Team Approval)

- **Recommended First Pilot City (`PROPOSED`, `DEC-10`):** **Delhi NCR — scoped via `burst2safe` to the Southwest Delhi / Kapashera–Dwarka–Faridabad urban corridor** (with **Ahmedabad** designated as immediate backup).
- **Why Delhi NCR Is Preferable Over Kolkata and Ahmedabad for `B0`:**
  1. **Unambiguous Signal-to-Noise Ratio for Baseline Verification:** Reported `3–17 cm/yr` LOS subsidence cleanly separates real ground motion from initial InSAR noise/ramp errors while validating a brand-new pipeline (`B0`).
  2. **Strongest Independent Reference Potential:** Only city among the three with a directly confirmed UNR NGL GNSS station record (`DELH` at `28.581° N, 77.091° E` + `DELI`), alongside `Garg et al. (2022)` ascending+descending published results.
  3. **Avoids Early Deltaic Failure Trap:** Starting on humid deltaic Kolkata (`mm/yr` signal + heavy vegetation decorrelation) risks conflating software/co-registration errors with physical unwrapping decorrelation. Once `B0` and levers stabilize on Delhi NCR, transferring to **Ahmedabad** and **Kolkata** in `PH-08` rigorously tests `mm/yr` sensitivity and coherence limits!
- **Significant Limitations That Must Not Be Ignored:**
  1. **Published Studies ≠ Ground Truth:** `Garg et al. (2022)` is Sentinel-1 InSAR, not geodetic levelling/GNSS; `DELH`/`DELI` active data overlap with 2021–2026 is `TO VERIFY`.
  2. **Large Metropolitan Footprint:** Processing full Delhi NCR without burst cropping would violate laptop RAM/disk constraints; burst-cropped AOI limits must be verified first.
  3. **Strong-Signal Bias:** Passing the gate on `10+ cm/yr` hotspots does **not** demonstrate slow `mm/yr` detection—making `PH-08` evaluation on **Ahmedabad** and **Kolkata** non-negotiable.
- **Verification Gate Required Before Final Team Approval (`PH-03`):**
  1. Run `asf_search` across 2021–2026 for all three cities to verify exact track completeness and missed 12-day acquisition counts.
  2. Inspect `DELH.sta` / `DELI.sta` date ranges on `geodesy.unr.edu` and CGWB India-WRIS station density inside SW Delhi.
  3. Confirm burst count (`burst2safe`) and estimated raw disk size fit team laptop capacities; if Delhi NCR fails gap or size checks, pivot formally to **Ahmedabad** before starting `PH-04`.

---

## 14. Dataset Selection Status

| Dataset / Resource Category | Candidate Option(s) | Selection Status | Locking Phase |
|---|---|---|---|
| Primary Multi-Year SAR Imagery | Sentinel-1 IW `SLC-BURST` + `burst2safe` (ASF DAAC) | `CONFIRMED` (`DEC-09`; 61 Delhi epochs staged & processed) | `PH-02`–`PH-03` |
| DEM for Co-registration & Topo Removal | Copernicus GLO-30 (`30 m`) / EGM2008 (`prepare_dem.py`) | `VERIFIED` (Delhi/Ahmedabad/Kolkata fullburst DEM bundles prepared) | `PH-02`–`PH-08` |
| Precise Orbit Ephemerides | ESA Sentinel-1 `POEORB` / `RESORB` (`sentineleof`) | `CONFIRMED` (`DEC-09`; matched EOFs staged per city) | `PH-02`–`PH-08` |
| Independent Processor Check (`B2`) | COMET `LiCSAR` (Delhi/Kolkata frames) / ASF `HyP3` | `VERIFIED` (Preflight; `B2` velocity cross-check optional post-`PH-08`) | `PH-02`–`PH-08` |
| Published Literature Sanity Maps (`B1`) | Garg et al. 2022; Pandit et al. 2025; Thakur et al. 2026 | `VERIFIED` (`configs/evaluation/b1_hotspots.yaml`; Delhi `B0` `PASS`) | `PH-03`–`PH-05` |
| Independent Geodetic Check | UNR NGL `DELH`/`DELI` (`0` overlap in `2021–2022` -> `Grade B/C`) | `VERIFIED` (`PH-02` audit; zero temporal overlap documented) | `PH-02` |
| Groundwater Attribution (`X2`) | CGWB levels via NWIC NWDP (`https://nwdp.nwic.gov.in`) | `VERIFIED` (`n=15` Delhi matches; `X2` overlay integrated) | `PH-02` / `PH-09` |
| Cross-Sensor Pattern Check (`X1`) | NISAR L2 `GUNW` (post-21 Oct 2026) | `VERIFIED` (ASF `GUNW` catalog queried; `X1` CLI optional post-core) | `PH-02` / `PH-09` |

*(For the centralized register of all open technical, research, team, and experimental `TBD`/`TO VERIFY` items, see [PROJECT_STATUS.md](PROJECT_STATUS.md#8-central-unresolved-items-register-part-8).)*

## ASF catalog smoke check (2026-12-07)

The `MOD-03` audit CLI retrieved 16 burst features on the track and footprint of the [ASF documentation example](https://docs.asf.alaska.edu/asf_search/BestPractices/) for 2023-04-17 through 2023-04-20. This exercised the public metadata request and burst grouping. Target-city gap counts, authenticated downloads and real SAR processing remain open.

An opt-in burst2safe and ISCE2 topsStack adapter was exercised with mocked external processes. The local real-input preflight found no Earthdata credentials, Linux/WSL2 runtime, burst2safe, topsStack, Bash, SNAPHU or MintPy on PATH. No pilot acquisition or deformation result was produced.

On 2026-12-07, MOD-03 fetched the public ASF POEORB documentation example (4,409,614 bytes) and verified the downloaded bytes against a digest from an independent fetch of that same public object. Ubuntu WSL2 ran the ASF burst preflight with burst2safe 2.0.3 installed; Earthdata credentials were unavailable in that environment. No pilot data was staged. [ASF public Sentinel-1 orbit archive](https://s1-orbits.s3.us-west-2.amazonaws.com/README.html)

In a WSL2 follow-up on 2026-12-07, the Earthdata credential file was present with mode 600. OAuth redirected back to the ASF Sentinel-1 service with `access_denied` and HTTP 401. No ASF session cookie or SAFE product was obtained for the documentation burst. The isolated environment passed its dependency check with burst2safe 2.0.3, asf_search 14.1.1, sentineleof 0.13.1 and GDAL 3.13.3. The public sentineleof smoke retrieved a 4,654,446-byte precise orbit. No pilot inputs were approved or staged.

Sohan subsequently verified the authenticated ASF documentation-burst smoke on Ubuntu WSL2 with a 300-second timeout. The validated SAFE was `S1A_IW_SLC__1SSV_20230418T162849_20230418T162849_048153_05CA1A_DB80.SAFE` with 128,913,631 on-disk SAFE bytes. This supersedes the earlier OAuth failure for this account and endpoint. The pilot inventory and pilot staging remain open.

An independent WSL2 run then staged the same burst through the production epoch checkpoint code. It verified 18 files and 128,913,631 SAFE bytes, then reused the same epoch by checksum with no downloader supplied.

The [PH-03 Delhi proposal](PH03_DELHI_PILOT_PROPOSAL.md) records live ASF coverage and observed intervals, shortlisted backup coverage, DELH time-series availability, and checksummed DEM/orbit/calibration inputs. DEC-10 was approved and the full local dataset verified for M3. [Acceptance evidence](PH03_ACCEPTANCE.md).
