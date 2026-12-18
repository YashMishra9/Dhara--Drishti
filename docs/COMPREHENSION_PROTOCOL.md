# REC-6.3 Evaluation Protocol: Plain-Language Brief Comprehension & Multi-Year Comparison

**Document ID:** `REC-6.3` · **Status:** `READY_FOR_FIELD_TEST` (Participant Scoring Sheets Unfilled — Zero Synthetic Scores) · **Last Updated:** 2026-12-18

---

## 1. Purpose

This document implements both components of **Recommendation `REC-6.3`** from the *Instinct Research and Strategy Report (14 December 2026, §2.2 & §3.1 C)* without inventing human evaluation results or re-running multi-year imagery:

1. **Five-Question Plain-Language Brief Comprehension Protocol:** An objective evaluation kit testing whether a non-specialist reader (municipal planner, student evaluator, or resident without remote-sensing training) accurately interprets the downloaded [Delhi NCR Regional Brief (PDF)](../frontend/public/downloads/dhara_drishti_delhi_ncr_brief.pdf) and Basic-mode dashboard.
2. **Verified Multi-Year Empirical Comparison (`2014–2020` vs `2021–2022`):** A grounded scientific comparison between published `Garg et al. (2022)` multi-year findings (including the Dwarka reversal and Kapashera–Bijwasan trough) and Dhara-Drishti's `2021–2022` `B0` baseline (`Grade B` multi-proxy).

---

## 2. Part A — Five-Question Brief Comprehension Study Protocol (`REC-6.3`)

- **Target Cohort:** $n \ge 5$ reviewers with no formal InSAR/synthetic-aperture radar background (e.g., municipal engineering students, urban planners, or project evaluators).
- **Test Materials:**
  1. Printed or PDF copy of `frontend/public/downloads/dhara_drishti_delhi_ncr_brief.pdf` (2-page A4 brief).
  2. Live `/` and `/deformation` views in default **Basic Mode** (or local build `http://127.0.0.1:3000/deformation` if team Vercel SSO access is restricted).
- **Pass Criterion (Pre-Registered):** A participant achieves $\ge 4/5$ exact conceptual answers **without external lookup or oral hints** within 5 minutes.

| Q# | Question Read to Participant | Correct Concept / Required Elements | Disqualifying Misinterpretation (Mark Fail) |
|---|---|---|---|
| **Q1** | *"What does a negative number like `-35 mm/yr` mean on this map, and is it guaranteed to be pure vertical sinking?"* | Ground moved **away from the satellite** along the slanted radar beam (**Line-of-Sight / LOS**). It indicates likely sinking, **not** proven pure vertical motion because east-west horizontal drift also projects onto single-track LOS. | Answers *"exact vertical drop of 35 mm/yr"* without mentioning LOS slant or horizontal projection ambiguity. |
| **Q2** | *"If an area reads `+2.1 mm/yr`, has Dhara-Drishti detected real uplift there?"* | **No — it lies inside the stable-ground noise floor (`±3.82 mm/yr`).** Measurements smaller than roughly `±4 mm/yr` cannot be reliably distinguished from background scatter. | Treats `+2.1 mm/yr` as confirmed land uplift or recommends infrastructure intervention. |
| **Q3** | *"Why are large agricultural parts of Southwest Delhi grey / blank on the map?"* | **Low signal consistency (`temporal coherence < 0.70`)** caused by growing crops, seasonal plowing, or water. Those pixels were intentionally masked out rather than interpolated (`24.32%` valid urban coverage). | Claims blank areas mean *"zero ground movement"* or *"missing satellite flyover."* |
| **Q4** | *"Does Dhara-Drishti prove our optimisation experiments (`D3-001`–`D3-009`) speed up processing cleanly without hurting quality?"* | **No.** All **9 evaluated `D3` settings (`0/9`) failed** the locked `quality_gate.yaml` rules (covering missing urban pixels or degraded hotspot accuracy); only the un-optimised `B0` baseline is accepted (`7.69 h` measured local CPU compute). | Cites the single-pair `30.3×` `tophu` timing as proven full-stack speedup without noting the `0/9 FAIL` full-stack verdict. |
| **Q5** | *"What do independent sources confirm in this release, and what is still missing?"* | Confirmed against independent `COMET-LiCSAR 027A` processing (`r = 0.9748`, `RMSE = 2.551 mm/yr`) and `Garg et al. (2022)` hotspot signs/magnitudes (**Validation Grade B**). **Missing:** continuous GNSS (`DELH` only starts Sept `2023`, zero `2021–2022` overlap) and descending-track decomposition. | Claims `Grade A` field-surveyed geodetic verification or treats `B0` as ground-truth accuracy. |

### Participant Scoring Ledger (`STATUS: PENDING_HUMAN_TRIALS`)

| Participant ID | Background | Brief Read Time (s) | Q1 | Q2 | Q3 | Q4 | Q5 | Score (`/5`) | Confusing Terms Noted |
|---|---|---|---|---|---|---|---|---|---|
| `P-01` | *TBD (Non-InSAR Student / Evaluator)* | — | — | — | — | — | — | `PENDING` | — |
| `P-02` | *TBD* | — | — | — | — | — | — | `PENDING` | — |
| `P-03` | *TBD* | — | — | — | — | — | — | `PENDING` | — |
| `P-04` | *TBD* | — | — | — | — | — | — | `PENDING` | — |
| `P-05` | *TBD* | — | — | — | — | — | — | `PENDING` | — |

---

## 3. Part B — Multi-Year Comparison: `Garg et al. (2022)` (`2014–2020`) vs. Dhara-Drishti `B0` (`2021–2022`)

This structured synthesis compares documented `2014–2020` Sentinel-1 deformation patterns from `Garg et al. (2022)` (*Sci. Rep.* [`10.1038/s41598-021-04193-9`](https://doi.org/10.1038/s41598-021-04193-9)) against Dhara-Drishti's `2021–2022` `B0` results (`frontend/public/data/delhi_b0_timeseries.json`, `docs/evidence/ph05/ph05_baseline_eval.json`, and `frontend/public/data/cgwb.geojson`):

| Phenomenon / Zone | `Garg et al. (2022)` (`2014–2020` Window) | Dhara-Drishti `B0` (`2021-01-03`..`2022-12-24` Track 27 Asc) | Scientific Interpretation & Limits |
|---|---|---|---|
| **Kapashera – Bijwasan Trough (`NEG-01`)** | Documented intense localized subsidence (`> 110–170 mm/yr` peak LOS in airport / Bijwasan / Kapashera corridor). | **`NEG-01` (`2,050` H5 px / `1,895` UTM px, tcoh `0.904`):** `-35.72 mm/yr` median LOS, **`-83.92 mm/yr` peak LOS**, `-76.7 mm` cumulative over 61 dates (`slope_2021 = -37.78`, `slope_2022 = -42.12 mm/yr`, classified `persistent_subsiding`). | Same spatial bowl and persistent downward trajectory; passes locked `B1` check (`[30.0, 175.0] mm/yr` expected band). Peak magnitude appears slightly lower than `2014–2020` extrema, possibly reflecting spatial averaging (`38.7 m`), different viewing epoch, or modest decadal rate change (single-track LOS caveats apply). |
| **Dwarka Sector Uplift / Reversal (`POS-01` & `cgwb.geojson`)** | Identified an unexpected **subsidence-to-uplift reversal** across Dwarka attributable to groundwater regulation / rainwater-harvesting recharge after prior depletion. | **`POS-01` (`2,680` H5 px, tcoh `0.932`):** **`+14.32 mm/yr` median LOS**, **`+27.83 mm/yr` peak LOS**, `+21.8 mm` cumulative by Dec `2022` (peaking `+30.6 mm` in Nov `2022` post-monsoon). **`12 of 16` CGWB well records** across SW Delhi show shallower/rising water-table trends (e.g., `Dwarka Sec-16 (Tp)` at `-3.49 m/yr` shallower trend). | Confirms continued **positive LOS signal persistence into `2021–2022`**, qualitatively aligned with post-monsoon rainfall (`590.6 mm` JJAS `2021`, `522.9 mm` JJAS `2022`) and local CGWB water-level recovery. **Caveat:** Reference check (`reference_screen = WARN`, `|v_ref - v_backup| = 11.67 mm/yr`) and absence of descending-track decomposition prevent splitting true vertical rebound from residual spatial reference ramp without dual-geometry inversion. |
| **Faridabad / Eastern Fringe Coverage** | Reported `~30 mm/yr` pockets along eastern Delhi / Faridabad fringe across full NCR swath. | Partially outside current Southwest Delhi burst-cropped `IW2` evaluation box (`24.32%` valid urban pixels; vegetated floodplains masked). | Full NCR extension requires multi-burst stitching beyond the single `IW2` pilot box. |

---

## 4. Live Vercel Deployment Check Note (`2026-12-18`)

- Automated check against `https://dhara-drishti-taupe.vercel.app` across `/`, `/dashboard`, `/compare`, `/settings` returned `HTTP 200` (`4,094`-byte Vercel Deployment Protection SSO gate HTML without rendered app markup).
- Per `AGENTS.md` safety rules, no SSO bypass was attempted. Production visual sign-off on the updated Vercel deployment remains an authenticated team preview check (`REC-0 / Task 1` browser step after pushing `main`), while full UI & route behavior is continuously verified in CI against `next build` + `next start` via Playwright.
