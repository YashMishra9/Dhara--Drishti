import type { ChatCitation, ChatPageContext } from "./types";

export interface KnowledgeChunk {
  id: string;
  title: string;
  source: string;
  routes: string[];
  keywords: string[];
  content: string;
}

export const KNOWLEDGE_CHUNKS: readonly KnowledgeChunk[] = [
  {
    id: "project-overview",
    title: "Dhara-Drishti Purpose & Identity",
    source: "README.md · Overview",
    routes: ["/dashboard", "/about"],
    keywords: [
      "dhara",
      "drishti",
      "what",
      "about",
      "project",
      "purpose",
      "eyicps",
      "eyantra",
      "overview",
      "d3",
      "cpu",
      "laptop",
      "nisar",
      "who",
      "team",
      "workstream",
    ],
    content: [
      "Dhara-Drishti is an open, research-grade satellite land deformation monitoring and benchmarking project under e-Yantra Innovation Challenge (EYICPS#50).",
      "Core positioning (Direction D3): an India-specific study measuring computational cost (wall time, CPU time, peak RAM, peak scratch disk), deformation-map quality, and cross-city transferability using one shared configurable CPU-first pipeline on standard laptops (no dedicated GPU required).",
      "Confirmed decisions: Delhi NCR is the primary completed baseline pilot; Kolkata and Ahmedabad are mandatory transfer test targets; NISAR is optional (validated L0-L2 products started Oct 2026); baseline B0 must precede any optimisation; team workstreams are WS-A (Sohan: data & image alignment), WS-B (Yash Mishra: interferometry, MintPy & pipeline), WS-C (Saksham: evaluation & quality gates), and WS-D (Shivani: mapping & exports).",
      "Strict non-claims: Dhara-Drishti does NOT claim real-time monitoring, AI risk scoring, proven optimisation speedups, or the 'first InSAR map' of Indian cities (peer-reviewed studies exist for 2017-2026).",
    ].join(" "),
  },
  {
    id: "insar-sbas-concepts",
    title: "Sentinel-1, InSAR, SBAS & Interferometry Concepts",
    source: "PROJECT_INFO · INTERFEROMETRY",
    routes: ["/interferometry", "/about", "/dashboard"],
    keywords: [
      "insar",
      "sar",
      "sbas",
      "sentinel",
      "interferogram",
      "wrapped",
      "phase",
      "unwrapping",
      "snaphu",
      "coherence",
      "mintpy",
      "isce2",
      "tophu",
      "radar",
      "how",
      "work",
      "explain",
      "6-day",
      "12-day",
      "cadence",
    ],
    content: [
      "Sentinel-1 carries C-band Synthetic Aperture Radar (SAR, wavelength ~5.55 cm), allowing ground monitoring day/night and through clouds.",
      "InSAR (Interferometric SAR) compares phase between two aligned radar passes over the same swath. Wrapped Phase shows repeating wave cycles (-pi to +pi radians) whose fringes highlight relative surface phase change or elevation error.",
      "Coherence (0 to 1) measures radar signal consistency across two passes (5x5 window in our pipeline; temporal coherence >= 0.70 for final valid pixels). Urban concrete/rooftops stay high; vegetation/water scatter and lose coherence. High coherence means consistent phase, NOT automatically zero displacement error.",
      "Phase Unwrapping (via SNAPHU v2.0.7 in B0) stitches repeating wave cycles into continuous relative phase radians. Unwrapping took 13,178.27 s (47.58% of B0 runtime) across 230 pairs.",
      "SBAS (Small Baseline Subset, via MintPy) inverts a redundant network of 230 short-gap pairs (<= 48 days, perpendicular baseline -101.2 to +170.4 m, 330 closure triangles) to suppress random noise and estimate LOS velocity.",
      "Satellite cadence accuracy: Our 2021-2022 Delhi study window used 12-day single-satellite spacing after Sentinel-1B ended operations; later, ESA Sentinel-1C/1D achieved final orbital configuration on 24 June 2026, restoring nominal 6-day interferometric repeat globally.",
    ].join(" "),
  },
  {
    id: "los-vs-vertical",
    title: "LOS Velocity Definition & Sign Convention",
    source: "delhi_b0_raster_meta.json · GLOSSARY",
    routes: ["/deformation", "/dashboard", "/interferometry"],
    keywords: [
      "los",
      "line of sight",
      "velocity",
      "vertical",
      "subsidence",
      "uplift",
      "negative",
      "positive",
      "sign",
      "mm/yr",
      "meaning",
      "mean",
      "away",
      "toward",
      "rebound",
      "sinking",
    ],
    content: [
      "LOS (Line-of-Sight) velocity measures how fast the ground moves directly toward or away from the Sentinel-1 radar beam along Pass 27 Ascending (South-to-North, Swath IW2) in mm/yr.",
      "Verified sign convention in Delhi NCR B0 (phase_sign_convention = positive_los_toward_satellite_negative_subsidence): Negative mm/yr (red/orange) = ground moving AWAY from the satellite along the slanted radar beam (consistent with surface settling/subsidence or eastward horizontal motion). Positive mm/yr (teal/blue) = ground moving TOWARD the radar beam (consistent with uplift/rebound or westward motion).",
      "CRITICAL SCIENTIFIC RULE: A single-geometry (ascending-only) LOS measurement NEVER proves confirmed pure vertical subsidence by itself because LOS mixes vertical displacement and ~east-west horizontal motion. Separating vertical from horizontal requires dual-geometry (ascending + descending) decomposition, which is not yet run for Delhi.",
    ].join(" "),
  },
  {
    id: "map-reading-legend",
    title: "How to Read the Ground Movement Map & Noise Floor",
    source: "/deformation · Map Legend & Caveats",
    routes: ["/deformation", "/dashboard"],
    keywords: [
      "read",
      "map",
      "legend",
      "color",
      "colour",
      "red",
      "blue",
      "grey",
      "transparent",
      "mask",
      "noise",
      "floor",
      "3.82",
      "3.824",
      "threshold",
      "layer",
      "reference",
      "point",
      "transparent",
      "missing",
    ],
    content: [
      "The /deformation interactive map renders the verified 61-epoch Delhi NCR B0 LOS velocity raster (EPSG:32643 reprojected via nearest-neighbor onto WGS84 PNG without interpolating missing pixels).",
      "Legend guide: Red/dark red = negative LOS moving away from satellite (deep red < -30 mm/yr; orange-red -30.0 to -11.47 mm/yr exceeds 3x background noise; light coral -11.47 to -3.82 mm/yr). Near-neutral white-grey (-3.82 to +3.82 mm/yr) lies inside the measured quiet-area noise floor (sigma_stable = 3.824 mm/yr) — treat movement smaller than ~4 mm/yr as background noise, not reliable deformation. Pale blue/deep teal = positive LOS moving toward satellite (> +3.82 / > +11.47 mm/yr).",
      "Transparent gaps (75.68% of bounding box) are areas excluded by the quality mask (temporal coherence < 0.70, water, farms, vegetation) so noisy phase never pretends to be measured ground motion.",
      "White ring marker: Stable Reference Point [28.61864281 N, 77.03276062 E] (temporal coherence 0.986), anchored near Dwarka Sector 14/Uttam Nagar as zero-motion baseline — all map rates are relative to this point.",
      "Secondary layers: Uncertainty (1-sigma velocity_std_mmyr, dimming unreliable pixels when active), Hollow Hotspot Outlines (thin borders so underlying velocity pixels remain clear), District Boundaries (24 NCR districts, GeoBoundaries ODbL-1.0), Delhi Wards (270 wards, DataMeet CC-BY-SA-2.5-IN), and optional Published Studies markers (off by default).",
    ].join(" "),
  },
  {
    id: "delhi-b0-measurements",
    title: "Delhi NCR B0 Baseline Measurements & Hotspots",
    source: "delhi_b0_raster_meta.json · ph05_baseline_eval.json",
    routes: ["/deformation", "/dashboard", "/data"],
    keywords: [
      "delhi",
      "ncr",
      "b0",
      "baseline",
      "kapashera",
      "dwarka",
      "neg-01",
      "pos-01",
      "hotspot",
      "clusters",
      "peak",
      "934462",
      "87.26",
      "83.92",
      "31.41",
      "timeseries",
      "time series",
      "results",
      "observed",
      "h5",
      "polygon",
    ],
    content: [
      "Verified 61-epoch Delhi NCR B0 baseline covers 2021-01-03 to 2022-12-24 (230 interferograms, 122 Sentinel-1 IW2 bursts, Path 27 Ascending, 38.7115 m UTM EPSG:32643 grid).",
      "Summary statistics: 934,462 valid masked pixels (24.32% coverage of 3,842,796 total pixels); LOS velocity spans -87.26 mm/yr to +31.41 mm/yr (median +3.81 mm/yr); median formal fit uncertainty 1.625 mm/yr (P95 2.155 mm/yr); median temporal coherence 0.7976.",
      "Hotspot generation rule (using locked quality_gate.yaml 3x noise floor): |v| > 11.4707 mm/yr inside quality mask, 8-connected (3x3 pixel neighborhood) clusters with >= 25 valid pixels (>= 0.0375 km2). Produces 49 deterministic polygons: 24 negative-LOS clusters and 25 positive-LOS clusters.",
      "Notable zones (LOS only): NEG-01 (Kapashera / Dundahera / Bijwasan corridor) has 1,895 UTM pixels (~2.84 km2), median -35.5 mm/yr LOS, peak -83.92 mm/yr cluster / -87.26 mm/yr pixel, and 61-epoch H5 cumulative change reaching -76.7 mm (linear fit R2=0.963); Garg et al. (2022) documented Kapashera sinking >11-17 cm/yr in 2014-2020 (B1 sanity PASS). POS-01 (Dwarka Sector 9-12) shows +14.32 mm/yr median (+21.8 mm cumulative, persistent toward-satellite motion).",
      "Baseline B0 laptop CPU compute: 7.69 hours cold total (27,697.36 s), 4.52 hours warm post-coregistration (16,262.23 s), 4.64 GB peak RAM, 86.88 GB peak scratch disk.",
    ].join(" "),
  },
  {
    id: "accuracy-limitations-grade-c",
    title: "Accuracy, Uncertainty & Grade C Validation Limitations",
    source: "ph05_baseline_eval.json · DATA_AND_RESEARCH.md",
    routes: ["/dashboard", "/deformation", "/experiments", "/about"],
    keywords: [
      "accurate",
      "accuracy",
      "reliable",
      "uncertainty",
      "std",
      "error",
      "grade",
      "gnss",
      "gps",
      "delh",
      "cgwb",
      "groundwater",
      "well",
      "validation",
      "limitation",
      "caveat",
      "trust",
      "proof",
    ],
    content: [
      "Overall scientific validation grade is Validation Grade B (Multi-Proxy Cross-Check; still zero overlapping GNSS): zero continuous GNSS/levelling measurements overlap Delhi NCR during 2021-2022 (public station DELH only covers Sept 2023-Sept 2025).",
      "Two quantified uncertainty indicators are mapped: (1) formal 1-sigma velocity fit uncertainty (velocity_std_mmyr, median +/-1.625 mm/yr, P95 +/-2.155 mm/yr); (2) empirical quiet-area noise floor sigma_stable = 3.8236 mm/yr measured over northern stable urban ground. Movements within +/-3.82 mm/yr cannot be separated from atmospheric/noise residuals.",
      "Independent multi-proxy checks: Literature check B1 PASSES (Kapashera -83.92 mm/yr peak vs Garg et al. 2022; Dwarka positive LOS). Independent processor check B2 using COMET-LiCSAR frame 027A_06190_131313 (111 pairs <=24d) achieves Pearson r = 0.9748, Spearman rho = 0.921, RMSE = 2.551 mm/yr across 526 common 500m blocks (rules out systemic local ISCE2/SNAPHU pipeline bugs, though not geodetic truth). CGWB groundwater correlations are weak (r=0.276 / -0.150) because shallow dug wells and deeper piezometers are mixed without borehole screen metadata.",
    ].join(" "),
  },
  {
    id: "d3-experiments-fail",
    title: "PH-07 Optimisation Sweeps (D3-001..009) — All Failed Gate",
    source: "ph07_gate_verdict_snapshot.json · docs/evidence/ph07",
    routes: ["/experiments", "/dashboard"],
    keywords: [
      "optimisation",
      "optimization",
      "experiment",
      "experiments",
      "d3",
      "fail",
      "failed",
      "gate",
      "pass",
      "sweep",
      "multilook",
      "temporal",
      "network",
      "coherence",
      "masking",
      "speedup",
      "why",
      "f1",
      "rmse",
      "d3-004",
      "d3-007",
      "d3-008",
      "d3-009",
    ],
    content: [
      "ALL NINE tested D3 optimisation experiments (D3-001 through D3-009) FAILED the locked DEC-12 quality gate (requires >=85% valid pixel coverage vs B0, <=6.69 mm/yr RMSE, |bias|<=2.29 mm/yr, spatial r>=0.90, hotspot F1>=0.85, B1 sanity PASS). ZERO D3 shortcuts pass (0/9).",
      "Why each failed: D3-001 (max_temporal_days=24, 117 pairs, 8,042 s): noise inflated (stable_std=12.48 vs 3.82), F1=0.226 -> FAIL. D3-002 (36d, 174 pairs, 14,218 s): F1=0.509 -> FAIL. D3-003 (18x6 looks, 3,492 s): bias=-3.10 mm/yr, F1=0.437 -> FAIL. D3-004 (27x9 looks, 1,520 s = -90.7% post-coreg): fastest run, yet bias=-2.46 mm/yr and F1=0.495 vs 0.85 required -> FAIL. D3-005 (redundant_k, 176 pairs, 14,385 s): F1=0.518 -> FAIL. D3-006 (sparse_long_baseline): aborted at 55 s connectivity check -> FAIL.",
      "Masking & ICU unwrapping failures: D3-007 (coh>=0.25) ran +71.3% SLOWER (27,859.58 s) and crashed in MintPy reference_point after shattering SNAPHU into 3,546-7,671 islands -> FAIL. D3-008 (coh>=0.45) hit 0.0% connected-component intersection across just the first 10 pairs -> FAIL. D3-009 (tophu_icu + goldstein_alpha=0.5, 230 pairs) completed in 5,379.73 s (-66.9% compute) with RMSE 5.98 mm/yr and B1 PASS, yet dropped coverage to 34.02% (<85%), spatial r to 0.676 (<0.90), F1 to 0.151 (<0.85), and raised stable noise to 7.36 mm/yr -> FAIL.",
    ].join(" "),
  },
  {
    id: "tophu-and-scaling",
    title: "30.3x Single-Pair Benchmark, Full D3-009 tophu_icu & B0 Scaling",
    source: "verified-repository.ts · ph07_scaling_snapshot.json",
    routes: ["/experiments", "/interferometry", "/dashboard"],
    keywords: [
      "30.3",
      "tophu",
      "icu",
      "d3-009",
      "goldstein",
      "benchmark",
      "pair",
      "scaling",
      "b0-n15",
      "b0-n30",
      "b0-n45",
      "n45",
      "power law",
      "epochs",
      "runtime",
      "fast",
      "memory",
      "ram",
      "disk",
    ],
    content: [
      "30.3x Unwrapper Benchmark Scope: Comparing SNAPHU (86.09 s unwrap) vs tophu 0.2.1 ICU (2.84 s unwrap, 99.68% within pi) measured ONLY ONE winter interferogram pair (2021-01-03 vs 2021-01-15). When tested across all 230 seasonal pairs in D3-009 (with goldstein_alpha=0.5 needed to pass monsoon pairs), post-coreg compute fell 66.92% to 5,379.73 s, but conservative region-growing cut valid coverage to 34.02% and hotspot F1 to 0.151 (FAIL).",
      "4-Point Stack Scaling (B0-N15, N30, N45, N61): Subsets of 15 epochs (50 pairs, 5,581.29 s), 30 epochs (110 pairs, 7,183.34 s), 45 epochs (169 pairs, 11,835.96 s), and 61 epochs (230 pairs, 16,262.23 s post-coreg) fit power laws T_postcoreg ~ N^0.7654 and T ~ E^0.6965. B0-N45 is scaling evidence only, NOT an optimisation speedup.",
    ].join(" "),
  },
  {
    id: "downloads-reports-api",
    title: "Downloads, Delhi NCR PDF Brief, GeoTIFFs & Static API",
    source: "deliverables_manifest.json · Data Catalogue",
    routes: ["/data", "/deformation", "/experiments"],
    keywords: [
      "download",
      "report",
      "pdf",
      "brief",
      "csv",
      "geotiff",
      "tif",
      "tiff",
      "yaml",
      "config",
      "api",
      "json",
      "stac",
      "export",
      "where",
      "get",
      "file",
      "license",
      "sha256",
    ],
    content: [
      "All public downloads are available on the Data Catalogue page (/data -> Deliverables & Reports tab; PDF brief and GeoTIFFs are also linked in /deformation Advanced mode).",
      "1. Delhi NCR Regional PDF Brief: dhara_drishti_delhi_ncr_brief.pdf (/downloads/dhara_drishti_delhi_ncr_brief.pdf, 2-page A4 report covering map snapshot, period, key hotspots, uncertainty & 3.824 mm/yr noise floor, methodology, and fixed caveats).",
      "2. Tabular CSV Exports (/downloads/): delhi_b0_hotspot_clusters.csv (49 clusters), delhi_b0_grid_700m.csv (4,749 ~700m spatial summary cells), delhi_b0_timeseries_summary.csv (61-epoch key corridor trajectories), plus dynamic per-area 61-epoch CSV download inside the /deformation Inspector.",
      "3. Scientific EPSG:32643 GeoTIFFs (GitHub Release ph04-b0-delhi-v1): velocity_los_mmyr.tif, velocity_std_mmyr.tif, temporal_coherence.tif, quality_mask.tif with SHA-256 checksums, NaN/0 NoData metadata, and ESA Copernicus Sentinel-1 / CC-BY-4.0 attribution.",
      "4. Reproducible Configs & Static Catalog API: /downloads/configs/ (delhi_ncr.yaml, baseline_b0.yaml, quality_gate.yaml, delhi_ncr_d3.yaml, b1_hotspots.yaml) and read-only JSON endpoints /api/v1/catalog.json, /api/v1/collections/delhi-ncr-b0.json, and /api/v1/experiments.json.",
    ].join(" "),
  },
  {
    id: "roadmap-cities",
    title: "Geographic Expansion Roadmap & Unimplemented Scope",
    source: "REPORT_IMPLEMENTATION_TRACKER.md · City Profiles",
    routes: ["/about", "/deformation", "/data"],
    keywords: [
      "kolkata",
      "ahmedabad",
      "jharia",
      "sikkim",
      "landslide",
      "mining",
      "future",
      "roadmap",
      "next",
      "other cities",
      "transfer",
      "mumbai",
      "chennai",
      "guwahati",
      "plan",
      "pending",
    ],
    content: [
      "Only Delhi NCR has completed full 61-epoch B0 processing and mapped deformation data today. Cross-city portability and multi-proxy checks completed with clear network-rate boundaries:",
      "Step 1 (PH-07 Complete): All 9 D3 sweeps evaluated (D3-001..007 & D3-009 tophu_icu FAIL locked gate; D3-008 0.0% conncomp overlap), plus Delhi B2 COMET-LiCSAR 027A check achieving Pearson r = 0.9748 across 526 500m blocks (RMSE 2.551 mm/yr).",
      "Step 2 (Kolkata B2 Checked / Full Stack Deferred): COMET-LiCSAR 012A external B2 check processed 94 pairs <=24d across 61 epochs (20,039 valid 100m pixels, median temporal coherence 0.9986, p5=-0.96 mm/yr to mean=+2.72 mm/yr inside Thakur et al. 2026 box). Full local 61-epoch ASF SLC burst download stalled at ~5-20 KB/s.",
      "Step 3 (Ahmedabad 3-Epoch Screened / Jharia Planned): Zero-code-change config execution ran 3 staged Track 34 IW3 scenes through ISCE2+SNAPHU+MintPy (2,001,228 valid px, median coherence 0.9383, AMD-REF-01 [23.055, 72.585] PASS at tcoh 0.9941). Full 58-epoch ASF staging is deferred on external throttled link; Jharia coalfield mining SBAS stays planned.",
      "Step 4 (Sikkim Landslide Exploratory Module): Explicitly separated from urban subsidence — requires dual ascending+descending geometry, coherence as primary product, road-corridor restriction, and GSI Bhukosh inventory checks.",
    ].join(" "),
  },
  {
    id: "navigation-guide",
    title: "Platform Pages & Basic vs Advanced Reading Modes",
    source: "App Navigation & ModeContext",
    routes: ["/dashboard", "/interferometry", "/deformation", "/experiments", "/data", "/about"],
    keywords: [
      "page",
      "pages",
      "navigate",
      "mode",
      "basic",
      "advanced",
      "where",
      "how to use",
      "search",
      "locality",
      "click",
      "drawer",
      "ui",
      "toggle",
    ],
    content: [
      "Dhara-Drishti has 6 routes and a persistent Basic / Advanced reading mode toggle in the top header (?mode=basic|advanced). Both modes show identical verified scientific numbers; Basic uses plain English and clean defaults, while Advanced exposes full technical parameters, 61-date point charts, formal uncertainty toggles, failure diagnostics, and GeoTIFF export specs.",
      "Pages: Overview (/dashboard: B0 summary & 8-stage pipeline), Interferometry (/interferometry: Anchor pair 2021-01-03 vs 2021-01-15 wrapped/coherence/unwrapped viewer + 230-pair SBAS network + 236 alignment QC + 1-pair unwrapper benchmarks), Ground Movement (/deformation: main interactive MapLibre GIS map, locality search across 348 places/wards/hotspots, click-area & hotspot 61-epoch time-series inspector), Experiments (/experiments: B0 vs failed D3-001..007 & scaling analysis), Data Catalogue (/data: PDF/CSV/config/GeoTIFF downloads + 61-epoch scene inventory + static API), Project Info (/about: architecture, team workstreams, limitations).",
    ].join(" "),
  },
] as const;

const TOKEN_SPLIT_RE = /[^a-z0-9.+-]+/g;

function tokenize(text: string): string[] {
  return text
    .toLowerCase()
    .split(TOKEN_SPLIT_RE)
    .map((t) => t.trim())
    .filter((t) => t.length >= 2);
}

/**
 * Selects the top-k most relevant knowledge chunks for the current query and route
 * so prompts stay small, grounded, and focused.
 */
export function retrieveRelevantChunks(
  query: string,
  pageContext?: ChatPageContext,
  topK = 5
): KnowledgeChunk[] {
  const normalizedQuery = query.toLowerCase();
  const queryTokens = tokenize(query);
  const route = pageContext?.pathname ?? "";
  const extraTokens = pageContext
    ? tokenize(
        [
          pageContext.pageTitle,
          pageContext.activeCityName ?? "",
          pageContext.selectedArea?.name ?? "",
          pageContext.experimentScope ?? "",
          pageContext.catalogueTab ?? "",
        ].join(" ")
      )
    : [];

  const scored = KNOWLEDGE_CHUNKS.map((chunk) => {
    let score = 0;

    if (route && chunk.routes.includes(route)) {
      score += 2.5;
    }

    for (const kw of chunk.keywords) {
      const kwPattern = new RegExp(`(^|[^a-z0-9])${kw.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^a-z0-9]|$)`, "i");
      if (kwPattern.test(normalizedQuery)) {
        score += kw.includes(" ") ? 5 : 3.5;
      }
      for (const token of queryTokens) {
        if (kw === token) {
          score += 3;
        } else if (kw.length >= 4 && kw.includes(token) && token.length >= 4) {
          score += 1.5;
        }
      }
      for (const ctxTok of extraTokens) {
        if (kw === ctxTok || (ctxTok.length >= 5 && kw.includes(ctxTok))) {
          score += 0.8;
        }
      }
    }

    const haystack = `${chunk.title} ${chunk.content}`.toLowerCase();
    for (const token of queryTokens) {
      if (token.length >= 4 && haystack.includes(token)) {
        score += 1;
      }
    }

    return { chunk, score };
  });

  scored.sort((a, b) => b.score - a.score);

  const selected = scored.filter((item) => item.score > 0).slice(0, topK).map((i) => i.chunk);

  if (selected.length === 0) {
    // Fallback to core identity, accuracy, and navigation overview for broad greetings.
    return [KNOWLEDGE_CHUNKS[0], KNOWLEDGE_CHUNKS[2], KNOWLEDGE_CHUNKS[5], KNOWLEDGE_CHUNKS[10]].slice(0, topK);
  }

  // Always include accuracy/LOS caveats when asking about maps, velocity, or results if not already present.
  const needsLosOrAccuracy =
    normalizedQuery.includes("subside") ||
    normalizedQuery.includes("move") ||
    normalizedQuery.includes("sinking") ||
    normalizedQuery.includes("rate") ||
    normalizedQuery.includes("velocity");
  if (
    needsLosOrAccuracy &&
    !selected.some((c) => c.id === "los-vs-vertical") &&
    selected.length >= topK
  ) {
    selected[selected.length - 1] = KNOWLEDGE_CHUNKS[2];
  }

  return selected;
}

export function chunksToCitations(chunks: readonly KnowledgeChunk[]): ChatCitation[] {
  return chunks.map((c) => ({
    id: c.id,
    title: c.title,
    source: c.source,
    href: c.routes[0],
  }));
}
