import x1 from "@/../public/data/x1_nisar_delhi_crosscheck.json";
import x2 from "@/../public/data/x2_infra_hydromet_summary.json";
export const contextNotes = [
  "X1 NISAR · 2026-11-28 to 2026-12-10 · Pearson r = " +
    x1.pearson_r +
    ". One 12-day pair cannot confirm multi-year Sentinel-1 motion.",
  "X2 · CGWB wells, transit proximity and Open-Meteo rainfall (" +
    x2.hydromet_summary.total_precip_mm +
    " mm over 2021–2022 at the study location). Regional screening only. Overlap and correlation do not establish causation.",
];
export const contextSources = [
  "x1_nisar_delhi_crosscheck.json",
  "x2_infra_hydromet_summary.json",
];
