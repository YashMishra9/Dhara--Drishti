# Data and Research Registry

**Project:** Dhara-Drishti (`EYICPS#50`)  
**Document Version:** 0.1 | **Status:** `UNDER EVALUATION` (Initial Source Verification Complete; City Inventories `TO VERIFY`) | **Last Updated:** 2026-12-06

---

## 1. Epistemic Classification Legend

Every technical claim, source, and dataset property in this document is categorized strictly so the team never confuses hypotheses with verified facts:

| Label | Meaning |
|---|---|
| `VERIFIED` | Directly corroborated during this documentation session (`2026-12-06`) via primary documentation or peer-reviewed publication summaries |
| `RESEARCH FINDING` | Specific finding documented in cited literature or official mission communications |
| `TEAM ASSUMPTION` | Working premise adopted for planning (requires explicit monitoring) |
| `UNVERIFIED HYPOTHESIS / TO VERIFY` | Plausible idea or sub-claim from ideation/literature that still requires direct verification during `PH-02` / `PH-03` |

---

## 2. Satellite Data Requirements

To support multi-temporal urban interferometric deformation mapping (`PROPOSED` technical direction), candidate satellite data must provide:

1. **Complex Phase Preservation (`SLC`):** Single Look Complex (`SLC`) products retaining amplitude and phase (never `GRD`, which discards phase).
2. **Consistent Acquisition Geometry:** Repeated acquisitions from the same relative orbit track, beam mode (e.g., Sentinel-1 Interferometric Wide `IW`), and polarization (`VV` or `HH` co-pol) over a multi-year span.
3. **Orbital Control & Auxiliary Geometry:** Precise orbit state vectors (`POEORB`/`RESORB` or mission equivalents) and a Digital Elevation Model (`DEM`, e.g., Copernicus GLO-30 or SRTM) for topographic phase removal and co-registration.
4. **Spatial Subset / Burst Metadata:** Sub-swath/burst boundaries enabling AOI-scoped staging rather than full-frame processing overhead where supported.
5. **Temporal Continuity:** Sufficient repeat density without catastrophic multi-month outages that alias seasonal groundwater cycles or break network connectivity.

---

## 3. Candidate Satellite Missions

| Mission | Band / Wavelength | Nominal Repeat | Primary Role in Dhara-Drishti | Why Relevant | Status |
|---|---|---|---|---|---|
| **Copernicus Sentinel-1** (ESA) | C-band (~5.6 cm) | **12-day single-satellite nominal cadence over India (with gaps)** | Primary candidate SAR input for multi-year baseline `B0` and `D3` sweeps | Free/open multi-year archive (2014–present), proven in published Delhi NCR, Kolkata, and Ahmedabad studies | `UNDER EVALUATION` (not an official mandate) |
| **NISAR** (NASA-ISRO) | L-band (~24 cm) & S-band (~9–10 cm) | 12-day nominal global | **Optional** spatial cross-check (`X1`) only | Named in `EYICPS#50` brief; L-band penetrates vegetation better than C-band, but validated record starts Oct 2026 | `UNDER EVALUATION` (Optional `DEC-05`) |

*(Other SAR missions such as ALOS-2/TerraSAR-X/COSMO-SkyMed are commercial or quota-restricted and out of scope for a free, scalable laptop-first pipeline unless open access is verified.)*

---

## 4. Sentinel-1 Research Direction (India-Specific Realities)

- **Critical Cadence Correction (`VERIFIED` via ESA STEP Forum & Mission Updates):** Do **not** assume a 6-day Sentinel-1 repeat over India. In an ESA STEP Forum thread (*"S1A Loss of Data & Incomplete S1C/S1D Coverage"*), ESA representatives clarified that aging Sentinel-1A operations were scheduled to conclude on **29 June 2026**, transitioning coverage to Sentinel-1C/1D, and explicitly noted that Sentinel-1C and Sentinel-1D were **not** intended to increase sensing capacity or alter baseline observation plans over regions like India and Australia compared to the legacy baseline—meaning single-satellite **12-day nominal cadence with unrecovered acquisition gaps** remains the realistic planning baseline over India.
- **Why Sentinel-1 Remains Primary Candidate:** Despite 12-day cadence and C-band vegetation decorrelation risks, Sentinel-1 IW SLCs offer the only free, open, multi-year dense SAR archive spanning all three initial Indian study cities from 2016 onward via **ASF DAAC** and **Copernicus Data Space Ecosystem (CDSE)**.
- **Open Research Questions (`TO VERIFY` in `PH-02`):** Exact number of usable ascending vs. descending tracks, seasonal gap counts, and burst footprints covering Delhi NCR, Kolkata, and Ahmedabad.

---

## 5. NISAR as an Optional Opportunity

- **Data Maturity Timeline (`VERIFIED` via ASF NISAR User Guide):**
  - **January 2026:** Sample products released.
  - **February 2026:** Pre-calibration `BETA` subset (17 Oct 2025 – 20 Jan 2026).
  - **July 2026:** Global `PROVISIONAL` L-band products (17 Jun 2026 – 23 Oct 2026).
  - **6 November 2026:** Fully calibrated and `VALIDATED` Level 0–2 L-band products released for acquisitions starting **21 October 2026**.
  - **2027 (Planned):** Reprocessing of the historical science-phase backlog prior to 21 October 2026 into validated products.
- **Product Characteristics (`VERIFIED`):** Level-2 **GUNW** (Geocoded Unwrapped Interferogram) provides unwrapped phase, coherence, connected components, and ionospheric phase screen layers on a **80 m** geographic grid (plus 20 m geocoded wrapped phase), focusing routinely on Frequency A co-pol (`HH`/`VV`) nearest-neighbor pairs.
- **Distribution Split (`VERIFIED`):** NASA/JPL L-band science products are hosted openly via **ASF DAAC / Earthdata Cloud**, while ISRO's **Bhoonidhi** portal (`https://bhoonidhi.nrsc.gov.in`) hosts ISRO S-band products (and discovery/access for ISRO-interest datasets).
- **Architectural Consequence:** As of December 2026, NISAR's validated L-band record is only ~6 weeks long (`21 Oct 2026` onward), which **cannot** yield a multi-year `mm/yr` subsidence trend. Therefore, per `DEC-05`, NISAR is strictly **optional**, best scoped as differentiator `X1` (spatial deformation-pattern cross-check on one city) after core Sentinel-1 D3 deliverables succeed. Exact Indian revisit/frame coverage over Delhi NCR, Kolkata, and Ahmedabad remains `TO VERIFY`.

---

## 6. Existing Processed Deformation Products Worth Investigating

| Product / Service | Coverage & Resolution | Relevance to Dhara-Drishti | Key Caveats / Limitations | Status |
|---|---|---|---|---|
| **NASA OPERA `DISP-S1`** | North America only (30 m posting, mid-2016 onward) | **Reference & algorithm benchmark only** (cannot supply Indian cities!). `arXiv:2511.12051` documents `6–8 h` mean wall-clock per 15-date mini-stack dominated by **phase unwrapping**. | Excludes India (`VERIFIED`). Unwrapping dominance on continental 30 m is a **hypothesis** for laptop city runs until profiled. | `VERIFIED` (Out-of-region benchmark) |
| **COMET `LiCSAR` & `LiCSBAS`** | Tectonic/volcanic belts (e.g., Alpine-Himalayan); request-driven frames | Candidate **`B2` independent processor check** or `D1` fallback if frame exists over a target Indian city. | Capacity-limited frames; Alpine-Himalayan velocity product at 1 km (`TO VERIFY` 0.001° ~111 m frame resolution & whether Delhi/Kolkata/Ahmedabad sit inside active frames). Inherits upstream unwrapping. | `UNDER EVALUATION` |
| **ASF `HyP3` (Burst InSAR / ARIA S1 GUNW)** | On-demand global Sentinel-1 pairs (`80 m`/`40 m` burst; `90 m` ARIA GUNW) | Candidate **`B2` independent processor sanity check** or `D1` fallback. Free tier provides **8,000 credits/month** (`1 credit/job` for low-pair Burst InSAR; `60 credits/job` for 90 m ARIA GUNW). | Outsourcing compute to HyP3 does not prove a cheap local model (`P7`). Paid HyP3+ pricing (`$0.05/credit` in ideation doc) `TO VERIFY`. | `UNDER EVALUATION` |
| **ESA CDSE `openEO`** | Global Copernicus archive | Free tier provides **10,000 credits/month** (`VERIFIED`) for cloud prototyping/subsetting if needed. | Cloud execution optional only (`DEC-03`). Exact InSAR support in CDSE openEO `TO VERIFY`. | `UNDER EVALUATION` |

---

## 7. Ground-Truth and Validation Data Requirements

- **Why `B0` Is Not Ground Truth:** Comparing budgeted `EXP-*` runs against `B0` only measures internal approximation error (`Delta_B0`), **not** true physical accuracy.
- **Required Independent Evidence Hierarchy:**
  1. **Geodetic GNSS / Spirit Levelling (Gold Standard):** Continuous GNSS stations projected into Sentinel-1 LOS. *Status over Delhi NCR, Kolkata, and Ahmedabad:* **Dense public urban vertical GNSS networks not yet located — `TO VERIFY`** (check Survey of India / IGS / UNAVCO/NGL stations in `PH-02`).
  2. **Published Peer-Reviewed Maps (`B1` Sanity Check):** Independent published Sentinel-1 subsidence studies exist for all three initial cities (Garg et al. 2022 for Delhi NCR; Thakur et al. 2026 for Kolkata; Pandit et al. 2025 for Ahmedabad; URI 2026 coastal study). Confirms hotspot location, sign, and approximate magnitude, though same-sensor InSAR studies share sensor limitations.
  3. **Ascending vs. Descending Cross-Geometry Consistency:** Independent viewing geometries over the same city and period must exhibit spatially consistent subsidence bowls (after accounting for LOS projection angle).
  4. **Presumed-Stable Zone Noise Floor:** Velocity dispersion in geologically stable/uncompacted bedrock or non-subsiding urban cores quantifies empirical precision floor.

---

## 8. Supplementary Sources (Groundwater and Context)

- **CGWB Groundwater Levels via India-WRIS (`VERIFIED`):** Central Ground Water Board (CGWB) manual quarterly/seasonal and automated telemetry groundwater depth records (`mbgl`) are publicly served via **India-WRIS** (`https://indiawris.gov.in/`, National Water Data Portal / NWIC, and Swagger API `https://indiawris.gov.in/swagger-ui/`). Ideation notes cite ~25,000 stations nationwide (`TO VERIFY` exact active station counts and multi-year overlap inside Delhi NCR, Kolkata, and Ahmedabad city boundaries).
  - **Role:** Physical attribution & indirect temporal/spatial validation (`X2`), **not** a standalone deformation mapper.
- **Optical / Land-Cover Masks:** Sentinel-2 or WorldCover land-cover masks (`TO VERIFY`) can stratify urban built-up vs. vegetated/cropland/water zones to diagnose where C-band coherence drops.

---

## 9. Data Formats, Access Methods, and Candidate Software Stack

### Formats and Storage
- **Input SAR:** Sentinel-1 IW `SLC` `.zip`/`.SAFE` (multi-GB per full frame; burst-level cropping drastically reduces disk footprint — exact burst download savings `TO VERIFY`).
- **Pre-processed Products:** HDF5/NetCDF (`NISAR GUNW`, `OPERA`, `MintPy` `timeseries.h5`), GeoTIFF (`HyP3`, `LiCSAR`, final outputs).
- **Auxiliary Tabular:** CSV/JSON/Excel (`India-WRIS` groundwater exports).

### Access Methods
- **ASF DAAC:** `asf_search` Python SDK, Vertex GUI, Earthdata Search (requires free NASA Earthdata Login).
- **Copernicus CDSE:** STAC/OData APIs, `openEO` Python client (free CDSE registration).
- **ISRO Bhoonidhi:** Web portal (`https://bhoonidhi.nrsc.gov.in`) registration required (`TO VERIFY` programmatic API availability).
- **India-WRIS:** WebGIS portal, NWIC CSV downloads, or Swagger REST endpoints (`TO VERIFY` rate limits and auth).

### Candidate Open-Source Processing Software (`UNDER EVALUATION`)

| Tool | Candidate Role | Verified License | Key Technical / Licensing Caveats | Status |
|---|---|---|---|---|
| **ISCE2** | Sentinel-1 TOPS co-registration & interferogram generation | `Apache-2.0` (`VERIFIED`) | Mature, widely used for SBAS stacks; Linux/WSL2 native; `EAR99` note. CPU runtime on team laptops `TO VERIFY`. | `UNDER EVALUATION` |
| **Dolphin (`isce-framework`)** | PS/DS phase linking (`D2` switch-over option) + unwrapping wrappers (`snaphu-py`, `tophu`, `spurt`) | `BSD-3-Clause OR Apache-2.0` (`VERIFIED`) | Supports memory-streaming & `tophu`/`spurt`; JAX GPU acceleration is optional (CPU supported — laptop CPU speed `TO VERIFY`). Requires external co-registered stack (`ISCE3`/`compass` over India `TO VERIFY`). | `UNDER EVALUATION` |
| **MintPy** | SBAS network inversion, phase-closure screening, DEM/tropo corrections, velocity estimation | `GPL-3.0-or-later` (`VERIFIED`) | Copyleft if modified/redistributed; standard Python workflows integrate cleanly with ISCE2/HyP3/ARIA. | `UNDER EVALUATION` |
| **SNAPHU / `snaphu-py`** | 2D statistical-cost network-flow phase unwrapping | **Custom Stanford License (`VERIFIED` restriction warning)** | **Critical Finding:** While `snaphu-py` wrapper is Apache/BSD, underlying Stanford SNAPHU C code has historical non-commercial restrictions. Must audit before locking or test permissive unwrappers (`tophu`, `spurt`, etc.). | `UNDER EVALUATION` |
| **GMTSAR / ESA SNAP / PyRate** | Alternative SAR/InSAR/time-series processors | `GPL` / `GPL` / `GPL-3.0` (`TO VERIFY` exact versions) | Candidate fallback toolchains if ISCE2 laptop install proves fragile (`TO VERIFY`). | `UNDER EVALUATION` |

---

## 10. Licensing and Usage Considerations

- **Copernicus Sentinel-1 Data (`VERIFIED`):** EU full, free, and open data policy permits academic and commercial reuse with standard attribution (*"Copernicus Sentinel data [Year]"*).
- **NASA Earthdata / NISAR / ASF Products (`VERIFIED`):** Open NASA Earth Science data policy (attribution recommended).
- **India-WRIS / CGWB & ISRO Bhoonidhi Data:** Terms of reuse, API redistribution limits, and student competition permissions `TO VERIFY` during `PH-02`.
- **Software Copyleft/Non-Commercial Audit:** Because `MintPy` (`GPL-3.0-or-later`) and `SNAPHU` (historical non-commercial clause) differ sharply from permissive `Apache-2.0`/`BSD-3-Clause` tools, `PH-02` must log explicit license compatibility before finalizing the toolchain.

---

## 11. Known Technical Limitations

1. **12-Day Cadence & Missing Acquisitions:** Unrecovered S1A/S1D gaps over India can disconnect short-temporal baseline networks or cause aliasing of monsoon groundwater recharge/drawdown cycles.
2. **C-Band Vegetation Decorrelation:** Agricultural/deltaic fringes (notably around Kolkata) exhibit rapid coherence loss at ~5.6 cm wavelength; PS-only methods risk sparse coverage in non-built-up pixels.
3. **LOS vs. Vertical Ambiguity:** Single-orbit InSAR measures 1D line-of-sight projection, not pure vertical subsidence.
4. **Spatial Autocorrelation:** Neighboring InSAR pixels share spatial smoothing, filtering, and atmospheric correlation length, inflating naive pixel-count statistics.
5. **Short NISAR Validated Record:** Post-21 Oct 2026 validated NISAR span precludes standalone multi-year rate estimation in late 2026.

---

## 12. Research References and Sources

| Name | Provider | URL | Relevance | Evidence | Access | Limitations | Status | Access date |
|---|---|---|---|---|---|---|---|---|
| ASF DAAC Sentinel-1 Archive | NASA / ASF DAAC | https://search.asf.alaska.edu/ | Primary candidate Sentinel-1 IW SLC & burst source | Free open access to Sentinel-1 SLC/GRD/RAW via Earthdata Login & `asf_search` | Free NASA Earthdata Login | Requires multi-GB bandwidth for full SLCs | `VERIFIED` | 2026-12-06 |
| Sentinel-1 India Coverage Thread | ESA STEP Forum (Nuno Miranda / ESA) | https://forum.step.esa.int/t/s1a-loss-of-data-incomplete-s1c-s1d-coverage/45830 | Explains realistic Indian Sentinel-1 cadence | S1A end planned 29 Jun 2026; S1C/S1D not meant to boost Indian baseline capacity; gaps can occur | Public web forum | Community thread summary; exact city gap counts require ASF catalog query | `VERIFIED` | 2026-12-06 |
| Copernicus Sentinel-1 Legal & CDSE openEO | ESA / European Commission | https://dataspace.copernicus.eu/ | Open data licensing & optional CDSE cloud credits | Free/open EU license with attribution; CDSE openEO gives 10,000 free credits/month | Free CDSE registration | Credit depletion on large batch runs; exact InSAR openEO recipes `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| NISAR Data Availability & GUNW Guide | NASA / ASF DAAC | https://nisar-docs.asf.alaska.edu/ | Optional `X1` L-band cross-check feasibility | Validated L0–L2 released 6 Nov 2026 (from 21 Oct 2026); provisional 17 Jun–23 Oct 2026; backlog 2027; GUNW at 80 m | Open via Earthdata Cloud / ASF | Validated record ~6 weeks long; Indian city revisit `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| ISRO Bhoonidhi Portal | ISRO / NRSC | https://bhoonidhi.nrsc.gov.in | Official Indian distribution hub for NISAR S-band & EO data | Hosts ISRO S-band SAR products and Indian EO datasets | Portal registration required | Programmatic bulk API & student access terms `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| ASF HyP3 On-Demand Credits | NASA / ASF DAAC | https://hyp3-docs.asf.alaska.edu/ | Candidate `B2` independent processor / `D1` fallback | 8,000 free credits/month; Burst InSAR 1 credit/job (low pair count); ARIA S1 GUNW 60 credits/job | Free Earthdata Login | Monthly quota caps large stacks; HyP3+ $0.05/credit figure `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| COMET LiCSAR & LiCSBAS Portal | COMET / NERC | https://comet.nerc.ac.uk/ | Candidate `B2` / `D1` ready-made interferograms | Free frame-based Sentinel-1 interferograms & coherence; integrates with LiCSBAS | Public portal | Request-driven/capacity-limited; Indian city frame coverage & exact 0.001°/1 km specs `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| OPERA DISP-S1 & `arXiv:2511.12051` | NASA JPL / OPERA | https://arxiv.org/abs/2511.12051 | Motivates phase-unwrapping bottleneck hypothesis | North America production; 6–8 h mean mini-stack runtime dominated by phase unwrapping | Open preprint / JPL portal | North America coverage only; laptop city bottleneck still unmeasured | `VERIFIED` | 2026-12-06 |
| Dolphin (`isce-framework`) | NASA JPL / ISCE | https://github.com/isce-framework/dolphin | Candidate `D2` phase-linking engine & unwrapper wrappers | Dual `BSD-3-Clause OR Apache-2.0`; supports `snaphu-py`, `tophu`, `spurt`, streaming RAM | Open GitHub / conda | Needs external co-registered SLCs over India; CPU-only laptop speed `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| ISCE2 & MintPy & SNAPHU Stack | NASA JPL / Univ. Miami / Stanford | https://github.com/isce-framework/isce2 | Candidate `B0` conventional SBAS toolchain | ISCE2 (`Apache-2.0`), MintPy (`GPL-3.0-or-later`), SNAPHU (custom non-commercial restrictions) | Open GitHub / conda-forge | SNAPHU commercial restriction needs legal review; OS/WSL2 setup `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Delhi NCR Study (Garg et al., 2022) | *Nature Scientific Reports* | https://doi.org/10.1038/s41598-021-04193-9 | `B1` sanity check for Delhi NCR | Sentinel-1 (2014–2020): Kapashera >11 cm/yr accelerating to ~17 cm/yr LOS; Faridabad ~3 cm/yr | Open access journal | Same-sensor InSAR (not independent GNSS ground truth) | `VERIFIED` | 2026-12-06 |
| Ahmedabad Study (Pandit et al., 2025) | *ISPRS Annals* (X-G-2025) | https://isprs-annals.copernicus.org/articles/X-G-2025/613/2025/ | `B1` sanity check for Ahmedabad | SBAS Sentinel-1 (2020–2023): SW/SE LOS velocities ~1.5 to ~3.5 cm/yr correlated with CGWB | Open access ISPRS | Same-sensor InSAR; exact spatial overlay polygon `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Kolkata Study (Thakur et al., 2026) | *ISPRS Annals* (XI-3-2026) | https://isprs-annals.copernicus.org/articles/XI-3-2026/943/2026/ | `B1` sanity check for Kolkata | PS-InSAR Sentinel-1 (2017–2023): 122 images / 121 pairs / ~196 sq km; mean -2.8 to -5.5 mm/yr with higher hotspots | Open access ISPRS | PS-only coverage in deltaic margins; exact hotspot coordinates `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| URI Indian Coastal Study (2026) | Univ. of Rhode Island / *et al.* | https://web.uri.edu/gso/news/uri-led-study-reveals-widespread-coastal-subsidence-across-india/ | National context & cropland/coastal exposure | 2016–2024 Sentinel-1 along ~7,500 km coast; flags Kolkata/Ahmedabad hotspots & groundwater link | News / Virginia Tech thesis `TO VERIFY` | Thesis PDF link (`vtechworks`) & exact methodology details `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Global 48 Coastal Cities (Nguyen et al., 2022) | *Nature Sustainability* | https://www3.ntu.edu.sg/CorpComms2/Releases/NR2022/NR_220920_sinkingcities/ | Confirms computational cost barrier across cities | Multi-city InSAR (2014–2020) highlights high compute cost & Asian urban subsidence spread | Press release / journal | Full-text exact compute figures `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Long-Baseline Slow Deformation (Higgins & Wdowinski, 2025) | *Remote Sensing* (MDPI) | https://doi.org/10.3390/rs17142420 | Supports `D3` sparse long-baseline network lever | Long-temporal, short-perp-baseline (<5 m) pairs lower threshold to 2–3 mm/yr for coherent targets | Open access MDPI | Validated outside India; monsoon/seasonal behavior in India `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| Deep Learning Deformation Detection (Anantrasirichai et al., 2020) | *arXiv* (`2005.03221`) | https://arxiv.org/abs/2005.03221 | Justification for parking detect-first ML | Highlights sparse urban velocity challenges and lack of real labeled training sets | Open arXiv preprint | UK-focused synthetic training; no Indian training labels found | `VERIFIED` | 2026-12-06 |
| CGWB Groundwater Data via India-WRIS | CGWB / NWIC / ISRO | https://indiawris.gov.in/ | `X2` groundwater attribution & indirect checks | Manual & telemetry groundwater levels (`mbgl`) downloadable via portal/NWIC/Swagger API | Public portal & Swagger API | Station density inside each city & continuous multi-year completeness `TO VERIFY` | `VERIFIED` | 2026-12-06 |
| GNSS / Levelling Benchmarks for Indian Cities | Survey of India / IGS / UNR | `TO VERIFY` | Ideal independent vertical validation reference | Needed for true `mm/yr` error vs. `Delta_B0` | `TO VERIFY` | Public dense urban vertical GNSS over Delhi NCR, Kolkata, Ahmedabad not yet found | `TO VERIFY` | Not accessed |

*(Additional secondary citations from the team ideation document—such as `https://sentiwiki.copernicus.eu/web/s1-mission`, `https://fringe2023.esa.int/iframe-agenda/files/presentation-416.pdf`, `https://eo4society.esa.int/?p=31007`, `https://espace.curtin.edu.au/...`, `https://mdpi.com/2072-4292/15/9/2310/htm`, and `https://cgwb.gov.in/node/1858`—were noted in reference context and remain **`TO VERIFY`** directly in `PH-02`.)*

---

## 13. Dataset Selection Status

| Dataset / Resource Category | Candidate Option(s) | Selection Status | Locking Phase |
|---|---|---|---|
| Primary Multi-Year SAR Imagery | Sentinel-1 IW SLC (ASF DAAC / CDSE) | `UNDER EVALUATION` | `PH-02`–`PH-03` |
| DEM for Co-registration & Topo Removal | Copernicus GLO-30 / SRTM 1-arcsec | `TO VERIFY` | `PH-02` |
| Precise Orbit Ephemerides | ESA Sentinel-1 POEORB / RESORB | `UNDER EVALUATION` | `PH-02` |
| Independent Processor Check (`B2`) | ASF HyP3 Burst/GUNW or COMET LiCSAR | `UNDER EVALUATION` | `PH-02` |
| Published Literature Sanity Maps (`B1`) | Garg et al. 2022; Pandit et al. 2025; Thakur et al. 2026 | `UNDER EVALUATION` | `PH-03` |
| Groundwater Attribution (`X2`) | CGWB levels via India-WRIS | `UNDER EVALUATION` (Optional post-core) | `PH-02` / `PH-09` |
| Cross-Sensor Pattern Check (`X1`) | NISAR L2 GUNW (post-21 Oct 2026) | `UNDER EVALUATION` (Optional post-core) | `PH-09` |
| Geodetic Ground Truth (GNSS / Levelling) | UNR / IGS / Survey of India | `TO VERIFY` | `PH-02` |

---

## 14. City Feasibility Assessment Matrix (`UNDER EVALUATION` — Pre-Verification)

**Important Notice:** No city below has been verified for production data completeness or compute feasibility yet. Pilot selection occurs strictly in `PH-03` once `PH-02` queries finish.

| Assessment Dimension | Delhi NCR | Kolkata | Ahmedabad |
|---|---|---|---|
| **Satellite data coverage** | `TO VERIFY` exact Sentinel-1 asc/desc tracks & burst overlap over IGI/Kapashera–Faridabad–NCR | `TO VERIFY` exact Sentinel-1 tracks & burst overlap over Kolkata + Bengal delta periphery | `TO VERIFY` exact Sentinel-1 tracks & burst overlap over SW/SE Ahmedabad (`Bopal`, `Vatva`, etc.) |
| **Suitable acquisition history** | Literature confirms 2014–2020 Sentinel-1 feasibility (`RESEARCH FINDING`); recent 2021–2026 completeness `TO VERIFY` | Literature confirms 2017–2023 Sentinel-1 feasibility (122 scenes, `RESEARCH FINDING`); recent completeness `TO VERIFY` | Literature confirms 2020–2023 Sentinel-1 feasibility (`RESEARCH FINDING`); recent completeness `TO VERIFY` |
| **Temporal availability (12-day gaps)** | Subject to India single-satellite 12-day cadence + post-2026 S1A/S1D transition gaps (`TO VERIFY` exact gap dates) | Subject to India single-satellite 12-day cadence + potential tropical/monsoon decorrelation gaps (`TO VERIFY`) | Subject to India single-satellite 12-day cadence (`TO VERIFY` exact gap dates) |
| **Processing feasibility (CPU/Coherence)** | Dense built-up core likely offers good C-band coherence (`TEAM ASSUMPTION`); large NCR metro footprint increases compute unless burst-cropped (`TO VERIFY`) | Humid vegetated deltaic fringes risk severe C-band decorrelation & unwrapping islands (`RESEARCH RISK` / `TO VERIFY`) | Semi-arid setting likely favors higher coherence (`TEAM ASSUMPTION`); moderate urban footprint (`TO VERIFY`) |
| **Independent validation possibilities** | Published map `B1` (`Garg et al., 2022` `VERIFIED`); GNSS/levelling availability `TO VERIFY`; ascending+descending feasibility `TO VERIFY` | Published map `B1` (`Thakur et al., 2026` `VERIFIED`); GNSS/levelling `TO VERIFY`; asc/desc `TO VERIFY` | Published map `B1` (`Pandit et al., 2025` `VERIFIED`); GNSS/levelling `TO VERIFY`; asc/desc `TO VERIFY` |
| **Contextual information availability** | CGWB piezometric context via India-WRIS (`TO VERIFY` local station count & temporal match) | CGWB context via India-WRIS (`TO VERIFY` local station count) | CGWB correlation already cited in `Pandit et al., 2025` (`RESEARCH FINDING`; local raw export `TO VERIFY`) |
| **Expected computational burden** | Large NCR urban extent if uncropped; strong localized signal (cm/yr) tolerates early plumbing sanity tests (`HYPOTHESIS`) | Smaller city-proper area (~196 sq km in `Thakur et al.`), but lower `mm/yr` signal requires higher stack rigor & careful DS/PS handling (`HYPOTHESIS`) | Moderate footprint; intermediate cm/yr rates (`HYPOTHESIS`; unmeasured on laptop) |
| **Overall Feasibility Status** | **`UNDER EVALUATION`** | **`UNDER EVALUATION`** | **`UNDER EVALUATION`** |

---

## 15. `PH-02` / `PH-03` Structured Research Checklist (`TO VERIFY`)

- [ ] Query `asf_search` across 2021–2026 for Delhi NCR, Kolkata, and Ahmedabad (both ascending & descending) and log missed 12-day acquisitions.
- [ ] Verify whether COMET LiCSAR has active processed frames covering any of the three cities and inspect exact posting resolution.
- [ ] Verify exact HyP3+ pricing and CDSE openEO Sentinel-1 InSAR capabilities.
- [ ] Verify `ISCE2` / `Dolphin` / `MintPy` / `GMTSAR` installation on team laptop environments (Linux/WSL2 CPU-only).
- [ ] Resolve SNAPHU Stanford non-commercial license implications vs. `tophu` / `spurt` CPU benchmarks.
- [ ] Export sample CGWB station metadata from `indiawris.gov.in` inside bounding boxes for Delhi NCR, Kolkata, and Ahmedabad.
- [ ] Search UNR Nevada Geodetic Lab / IGS / published datasets for any public continuous GNSS coordinates within 50 km of the three target cities.
- [ ] Check ASF / Bhoonidhi for post-21 Oct 2026 NISAR L2 `GUNW` granules over any of the three cities.
