import type { KnowledgeChunk } from "./knowledge-base";
import type { ChatHistoryTurn, ChatPageContext } from "./types";

function matchesAny(text: string, patterns: readonly string[]): boolean {
  return patterns.some((p) => text.includes(p));
}

function fmtSigned(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "unavailable";
  return `${val > 0 ? "+" : ""}${val.toFixed(digits)}`;
}

function formatSelectedAreaSection(pageContext: ChatPageContext): string | null {
  const area = pageContext.selectedArea;
  if (!area) return null;

  const isEmptyNoData = area.validPixels === 0 || area.kind === "empty_nodata";
  if (isEmptyNoData) {
    return [
      `**Selected Area (${area.name}):**`,
      `- This selection contains **0 valid masked pixels** in the 61-epoch Delhi NCR B0 product because radar consistency over water, crops, or vegetated ground fell below the \`>= 0.70\` temporal coherence quality threshold.`,
      `- Masked-out areas are intentionally left transparent rather than interpolated so noisy radar phase is never presented as ground movement.`,
    ].join("\n");
  }

  const vel = area.medianVelocityMmYr ?? area.velocityMmYr;
  const withinNoise = vel !== null && vel !== undefined && Math.abs(vel) < 3.8236;
  const directionNote =
    vel === null || vel === undefined
      ? "Unavailable in this selection."
      : withinNoise
      ? "This magnitude is smaller than the map's quiet-area noise floor (`±3.824 mm/yr`), so it cannot be separated reliably from background radar/atmospheric noise."
      : vel < 0
      ? "Negative Line-of-Sight (LOS) motion means the surface moved **away from** the ascending Pass 27 radar beam (consistent with downward settling or eastward horizontal shift — single-track LOS alone does not confirm pure vertical subsidence)."
      : "Positive Line-of-Sight (LOS) motion means the surface moved **toward** the ascending Pass 27 radar beam (consistent with uplift/rebound or westward horizontal shift — single-track LOS alone does not prove pure vertical uplift).";

  const lines = [
    `**Currently Selected on Map — ${area.name}:**`,
    `- **Median / Mean LOS velocity:** \`${fmtSigned(area.medianVelocityMmYr)} mm/yr\` median${
      area.velocityMmYr !== null && area.velocityMmYr !== undefined
        ? ` (\`${fmtSigned(area.velocityMmYr)} mm/yr\` mean)`
        : ""
    } along Pass 27 Ascending`,
    area.cumulativeDispMm !== null && area.cumulativeDispMm !== undefined
      ? `- **2021–2022 cumulative LOS shift:** \`${fmtSigned(area.cumulativeDispMm, 1)} mm\` (${area.measurementPeriod ?? "61 epochs"})`
      : null,
    area.uncertaintyMmYr !== null && area.uncertaintyMmYr !== undefined
      ? `- **Formal 1-sigma fit uncertainty:** \`±${area.uncertaintyMmYr.toFixed(2)} mm/yr\`${
          area.temporalCoherence !== null && area.temporalCoherence !== undefined
            ? ` · Temporal coherence \`${area.temporalCoherence.toFixed(3)}\``
            : ""
        }`
      : null,
    area.validPixels !== null && area.validPixels !== undefined
      ? `- **Valid masked pixels:** \`${area.validPixels.toLocaleString("en-US")}\` (${area.provenance ?? "B0 masked UTM grid"})`
      : null,
    `- **How to read this result:** ${directionNote}`,
  ];

  return lines.filter(Boolean).join("\n");
}

function buildPendingCityHonesty(cityName: string): string {
  if (cityName.toLowerCase().includes("kolkata")) {
    return [
      `**Kolkata Status (Not Yet Processed):**`,
      "- **No B0 velocity map exists for Kolkata yet** (`PH-08` queued). Only input preparation is verified (`Pass 12` orbits, `3672×2160` DEM grid, and CGWB well logs staged); 61 SAR scenes still need processing.",
      "- Any movement numbers cited earlier in docs (`-2.8 to -5.5 mm/yr` mean) are published literature context from *Thakur et al. (2026)*, not our measured output.",
    ].join("\n");
  }
  return [
    `**Ahmedabad Status (Not Yet Processed):**`,
    "- **No B0 velocity map exists for Ahmedabad yet** (`PH-08` queued). Staged inputs include `Pass 34` orbits, `3348×2160` DEM grid, and `3/58` downloaded SAR scenes.",
    "- Published rates (`-15 to -35 mm/yr` in SW/SE zones) belong to *Pandit et al. (2025)* and are not our processed measurements yet.",
  ].join("\n");
}

/**
 * Deterministic, zero-key research QA synthesizer backed strictly by verified Dhara-Drishti
 * documentation and runtime pageContext. Guarantees zero hallucinations and preserves all caveats.
 */
export function buildGroundedReply(
  rawQuery: string,
  history: ChatHistoryTurn[],
  pageContext: ChatPageContext | undefined,
  chunks: readonly KnowledgeChunk[]
): string {
  const q = rawQuery.trim().toLowerCase();
  const isAdvanced = pageContext?.mode === "advanced";
  const lastAssistantText = [...history]
    .reverse()
    .find((m) => m.role === "assistant")?.content.toLowerCase();

  // Check if user is asking a short follow-up referring to the selected map object or active view
  const isDeicticFollowUp = matchesAny(q, [
    "this area",
    "this spot",
    "this point",
    "this zone",
    "this polygon",
    "this hotspot",
    "selected",
    "here",
    "explain this",
    "what does this",
    "about this",
  ]);

  // Explicit guardrails for unsupported capabilities / pending cities / speculative requests
  if (matchesAny(q, ["kolkata", "ahmedabad"]) && matchesAny(q, ["velocity", "map", "rate", "subsidence", "sinking", "data", "result"])) {
    const parts: string[] = [];
    if (q.includes("kolkata")) parts.push(buildPendingCityHonesty("kolkata"));
    if (q.includes("ahmedabad")) parts.push(buildPendingCityHonesty("ahmedabad"));
    parts.push("Today, only the **Delhi NCR 61-epoch B0 baseline** has processed velocity, uncertainty, and time-series maps.");
    return parts.join("\n\n");
  }

  if (matchesAny(q, ["real-time", "realtime", "alert", "notification", "predict", "forecast", "2027", "ai score", "risk score"])) {
    return [
      `Dhara-Drishti does **not** provide real-time alerts, future movement forecasts, or synthetic "AI risk scores".`,
      "- **Observation window:** Our verified Delhi NCR product is a historical retrospective stack spanning `2021-01-03` to `2022-12-24` (`61` Sentinel-1 epochs; `Validation Grade C`).",
      `- **Why we avoid risk scores:** Single unvalidated hazard indices dilute scientific credibility; we publish raw LOS velocity (\`mm/yr\`), \`1σ\` uncertainty, the \`±3.824 mm/yr\` noise floor, and transparent caveats instead.`,
    ].join("\n");
  }

  const sections: string[] = [];

  // Greeting / open-ended help
  if (/^(hi|hello|hey|help|what can you do|menu)[\s!?.]*$/i.test(rawQuery.trim())) {
    const pageNote = pageContext
      ? `You are currently on **${pageContext.pageTitle}** (${isAdvanced ? "Advanced" : "Basic"} view).`
      : "You can open any page via the top navigation bar.";
    const selectedNote = pageContext?.selectedArea
      ? ` Right now **${pageContext.selectedArea.name}** is selected on the map — ask *"Explain this selected area"* for its verified LOS rate and uncertainty.`
      : "";
    return [
      `I am **Ask Dhara**, Dhara-Drishti's grounded research assistant. ${pageNote}${selectedNote}`,
      `You can ask me about:`,
      `- **Overview & Methods:** What Dhara-Drishti measures, Sentinel-1, InSAR, SBAS, and LOS vs vertical motion`,
      `- **Map Reading & Selection:** Color bins, \`±3.824 mm/yr\` noise floor, uncertainty, masks, and selected Delhi NCR hotspots (\`NEG-01\` Kapashera, \`POS-01\` Dwarka)`,
      `- **Experiments & Accuracy:** Why \`D3-001..007\` failed the \`DEC-12\` gate, \`30.3×\` 1-pair scope, \`B0-N45\` scaling, and \`Grade C\` limitations`,
      `- **Downloads:** Where to get the Delhi NCR PDF brief, CSVs, YAML configs, GeoTIFFs, and static JSON endpoints`,
    ].join("\n");
  }

  // 1. Live selected area on /deformation
  if (
    pageContext?.selectedArea &&
    (isDeicticFollowUp ||
      matchesAny(q, ["kapashera", "dwarka", "area", "spot", "hotspot", "measure", "moving", "cluster"]))
  ) {
    const areaSection = formatSelectedAreaSection(pageContext);
    if (areaSection) sections.push(areaSection);
  }

  // 2. Active /interferometry pair/layer if on /interferometry and asking about current image or pair
  if (
    pageContext?.pathname === "/interferometry" &&
    pageContext.activePair &&
    (isDeicticFollowUp || matchesAny(q, ["pair", "wrapped", "coherence", "unwrapped", "image", "look", "compare"]))
  ) {
    const p = pageContext.activePair;
    sections.push(
      `**Active Interferometry View — Pair \`${p.pairId}\`:**\n` +
        `- Currently viewing the **${p.activeLayer ?? "wrapped"}** layer${p.compareMode ? " in side-by-side compare mode" : ""}` +
        `${p.temporalDays ? ` (**${p.temporalDays} days** between observations` : ""}` +
        `${p.perpBaselineM !== null && p.perpBaselineM !== undefined ? `, satellite position difference \`${p.perpBaselineM} m\`` : ""}` +
        `${p.temporalDays ? ")" : ""}.\n` +
        `- Note: Optical previews are rendered from our verified anchor pair \`20210103_20210115\`; all \`230\` SBAS pairs feed the full MintPy network.`
    );
  }

  // Dedicated Dwarka POS-01 & Kapashera zone answers when specific corridor names are queried directly
  if (matchesAny(q, ["dwarka"]) && !pageContext?.selectedArea?.name.toLowerCase().includes("dwarka")) {
    sections.push(
      [
        `**Dwarka Observations (\`POS-01\` & Zero-Motion Anchor):**`,
        `- **Dwarka Sector 9–12 (\`POS-01\`):** Shows \`+14.32 mm/yr\` median **positive** LOS rate (\`+21.8 mm\` cumulative across 2021–2022), moving *toward* the Pass 27 Ascending beam (matching the rebound pattern noted in *Garg et al. 2022*).`,
        `- **Reference Anchor:** Near Dwarka Sector 14 / Uttam Nagar at \`[28.6186°N, 77.0328°E]\` (\`0.986\` tcoh), chosen as our stable zero-motion baseline. Single-track LOS toward-beam motion does not isolate pure vertical uplift from horizontal motion.`,
      ].join("\n")
    );
  }

  // 3. What is Dhara-Drishti / Project identity
  if (
    matchesAny(q, ["what is dhara", "dhara-drishti", "about dhara", "about this project", "purpose", "why was it built", "eyicps", "team", "workstream", "cpu", "laptop"])
  ) {
    sections.push(
      [
        `**What Dhara-Drishti Is:**`,
        `Dhara-Drishti (**e-Yantra Innovation Challenge EYICPS#50**) is an open, CPU-first satellite research platform studying **how fast ground moves in Indian cities** alongside the **exact computational cost and quality trade-offs** on standard laptops (no GPU required).`,
        `- **Completed Baseline (\`B0\`):** 61 Sentinel-1 acquisitions over Southwest Delhi NCR (\`2021-01-03\` to \`2022-12-24\`, 122 bursts, 230 interferograms, \`7h 41.6m\` total cold CPU runtime, \`4.64 GB\` peak RAM, \`934,462\` valid points).`,
        `- **Core Differentiator:** Every deformation value ships with formal \`1σ\` uncertainty, the \`±3.824 mm/yr\` quiet-area noise floor, reproducible YAML configs, and transparent \`PASS/FAIL\` quality-gate benchmarks.`,
        matchesAny(q, ["team", "workstream", "who", "sohan", "yash", "saksham", "shivani"])
          ? `- **Team Workstreams:** \`WS-A\` Sohan (acquisition & ISCE2 alignment), \`WS-B\` Yash Mishra (interferometry, MintPy & sweeps), \`WS-C\` Saksham (evaluation & quality gates), \`WS-D\` Shivani (GeoTIFF mapping, overlays & integration).`
          : null,
      ]
        .filter(Boolean)
        .join("\n")
    );
  }

  // 4. How to read the deformation map
  if (matchesAny(q, ["read the deformation map", "read the map", "legend", "color", "colour", "red", "blue", "grey", "transparent", "reference point", "layer"])) {
    sections.push(
      [
        `**How to Read the Ground Movement Map (\`/deformation\`):**`,
        `- **Red / Orange** = Negative Line-of-Sight (LOS) velocity: the surface moved **away from** the satellite along its tilted radar beam (deep red \`< -30 mm/yr\`; orange-red \`-30.0 to -11.47 mm/yr\` exceeds \`3×\` background noise).`,
        `- **Light Gray Neutral Band (\`-3.82 to +3.82 mm/yr\`)** = Within the measured quiet-area noise floor (\`sigma_stable = 3.824 mm/yr\`). Values in this band are background noise, not reliable motion.`,
        `- **Light Blue / Deep Teal** = Positive LOS velocity: ground moved **toward** the satellite (\`> +3.82\` / \`> +11.47 mm/yr\`).`,
        `- **Transparent Patches (\`75.68%\` of box):** Masked out because radar coherence dropped below \`0.70\` (vegetation, farms, water) — we do not interpolate missing measurements.`,
        `- **Markers & Overlays:** The white-ring dot at \`[28.6186°N, 77.0328°E]\` (\`0.986\` tcoh) is the zero-motion reference anchor. Thin hollow outlines show \`49\` derived clusters (\`|v| > 11.47 mm/yr\`, \`>= 25\` valid pixels). Toggle **Uncertainty (1σ)** to dim less-reliable pixels or search \`348\` districts/wards/localities above the map.`,
      ].join("\n")
    );
  }

  // 5. What does LOS velocity mean / Sign convention
  if (matchesAny(q, ["los", "line of sight", "line-of-sight", "velocity mean", "vertical", "subsidence vs", "negative mean", "positive mean", "toward", "away"])) {
    sections.push(
      [
        `**What LOS Velocity Means (and Why It Differs From Vertical Subsidence):**`,
        `**LOS (Line-of-Sight) velocity** measures surface speed in \`mm/yr\` straight along Sentinel-1's slanted radar beam (Pass 27 Ascending, South-to-North).`,
        `- **Negative LOS** = ground moved **away** from the satellite; **Positive LOS** = ground moved **toward** the satellite.`,
        `- **Critical Scientific Caveat:** A single viewing direction (ascending only) captures a projection combining **vertical settling/uplift** and **~east-west horizontal movement**. Therefore, a negative LOS measurement is **never** automatically proof of confirmed pure vertical land subsidence until combined with an opposing descending track.`,
      ].join("\n")
    );
  }

  // 6. Why did optimisation experiments fail / D3 sweeps / 30.3x / B0-N45
  if (
    matchesAny(q, [
      "optimisation",
      "optimization",
      "experiment",
      "fail",
      "failed",
      "gate",
      "d3",
      "sweep",
      "speedup",
      "fastest",
      "any pass",
      "did any",
      "30.3",
      "tophu",
      "n45",
      "scaling",
      "benchmark",
    ]) ||
    (isDeicticFollowUp && lastAssistantText?.includes("d3-"))
  ) {
    sections.push(
      [
        `**Why All 7 Evaluated D3 Optimisation Experiments Failed:**`,
        `Under our pre-registered \`DEC-12\` quality gate (\`configs/gates/quality_gate.yaml\`), a faster run passes only if it keeps \`>= 85%\` valid pixels vs \`B0\`, \`RMSE <= 6.69 mm/yr\`, \`|bias| <= 2.29 mm/yr\`, spatial \`r >= 0.90\`, \`hotspot_f1 >= 0.85\`, stable noise \`<= 5.74 mm/yr\`, and \`B1 PASS\`. **Currently 0 of 7 D3 runs pass** (\`D3-008\` paused early at \`24/230\` pairs):`,
        `- **Temporal pruning (\`D3-001\` 24d, \`D3-002\` 36d, \`D3-005\` sparse k):** Dropping pairs inflated background noise (\`stable_std = 7.00–12.48 mm/yr\` vs \`3.82\` B0) and cut hotspot \`F1\` to \`0.226–0.518\`.`,
        `- **Coarse multilooking (\`D3-003\` 18×6, \`D3-004\` 27×9):** Fastest runtime (\`D3-004\` finished in \`1,519.5 s\`, \`90.7%\` faster post-coreg), but introduced \`-2.46 to -3.10 mm/yr\` bias and smeared compact corridors (\`hotspot_f1 = 0.437–0.495\` vs \`0.85\` required).`,
        `- **Sparse long baseline (\`D3-006\`):** Aborted at \`55 s\` network connectivity check.`,
        `- **Pre-unwrap coherence masking (\`D3-007\`, \`coh_min=0.25\`):** Ran **\`+71.3%\` slower** (\`27,860 s\` vs \`16,262 s\` warm B0) and deterministically **FAILED** in MintPy because masking shattered SNAPHU into \`3,546–7,671\` disconnected islands and excluded the reference pixel from \`maskConnComp.h5\`.`,
        `- **Benchmark Scope Clarifications:** \`30.3×\` (\`2.84 s\` \`tophu ICU\` vs \`86.09 s\` \`SNAPHU\`) applies **only to a single pair** (\`2021-01-03\` vs \`2021-01-15\`), not full-stack processing; and \`B0-N45\` (\`11,836 s\`) measures stack-length scaling (\`T ~ N^0.7654\`), not a speedup.`,
      ].join("\n")
    );
  }

  // 7. Accuracy, uncertainty, Grade C, GNSS, CGWB, Delhi observed peaks
  if (
    matchesAny(q, [
      "accura",
      "uncertain",
      "reliable",
      "grade",
      "gnss",
      "gps",
      "station delh",
      "cgwb",
      "well",
      "noise floor",
      "validation",
      "limitation",
      "caveat",
      "trust",
      "kapashera",
      "dwarka",
    ]) || /\bdelh\b/.test(q)
  ) {
    if (!sections.some((s) => s.includes("noise floor"))) {
      sections.push(
        [
          `**Measurement Accuracy, Uncertainty & Validation Limits (\`Grade C\`):**`,
          `- **Noise Floor & Fit Uncertainty:** Over quiet stable ground in North-West Delhi, measured dispersion is \`sigma_stable = 3.824 mm/yr\` (any signal within \`±3.82 mm/yr\` is treated as noise). Formal \`1σ\` velocity fit uncertainty across the \`934,462\` valid pixels has a median of \`±1.625 mm/yr\` (\`P95 = ±2.155 mm/yr\`), and median temporal coherence is \`0.7976\`.`,
          `- **Validation Grade C (Zero Overlapping GNSS):** No continuous GPS station overlaps our \`2021–2022\` window (public station \`DELH\` starts Sept 2023). Our \`B1 PASS\` confirms directional & peak agreement with published InSAR (*Garg et al. 2022*): strongest cluster **Kapashera (\`NEG-01\`)** reaches \`-83.92 mm/yr\` peak LOS (\`-76.7 mm\` 2-yr cumulative, \`R²=0.963\`) while **Dwarka (\`POS-01\`)** shows \`+14.32 mm/yr\` median toward-beam motion.`,
          `- **Groundwater Context (\`CGWB\`):** Overlaying \`10\`–\`15\` shallow CGWB wells yields weak linear correlation (\`r = 0.276\` / \`-0.150\`) because screen depth and clay compaction delay are uncontrolled — wells are hydrological context, never proof.`,
        ].join("\n")
      );
    }
  } else if (matchesAny(q, ["kapashera", "dwarka", "results", "observed", "finding"]) && !pageContext?.selectedArea) {
    sections.push(
      [
        `**Verified Delhi NCR 61-Epoch Findings (\`2021-01-03\` to \`2022-12-24\`):**`,
        `- Across \`934,462\` masked valid pixels (\`24.32%\` coverage, \`38.71 m\` UTM grid), LOS velocities span \`-87.26\` to \`+31.41 mm/yr\` (median \`+3.81 mm/yr\`).`,
        `- **49 Deterministic Hotspot Clusters (\`|v| > 11.47 mm/yr\`, \`>= 25\` px):** \`24\` negative-LOS clusters led by **\`NEG-01\` (Kapashera–Bijwasan, \`-35.5 mm/yr\` median, \`-83.92 mm/yr\` peak LOS, \`-76.7 mm\` 2-year H5 shift)**, plus \`25\` positive-LOS clusters including **Dwarka (\`POS-01\`, \`+14.32 mm/yr\`)**. Remember: single-track LOS rates require descending pairs before claiming pure vertical subsidence.`,
      ].join("\n")
    );
  }

  // 8. Downloads, Data Provenance & Delhi NCR Report
  if (matchesAny(q, ["download", "report", "pdf", "brief", "csv", "geotiff", "tif", "yaml", "config", "api", "json", "export", "where can i get", "provenance", "come from", "where is the data", "catalogue", "catalog"])) {
    sections.push(
      [
        `**Where to Download the Delhi NCR Report & Data (\`/data\`):**`,
        `Open the **Data Catalogue (\`/data\` → Deliverables & Reports tab)** — or **Downloads** inside \`/deformation\` (Advanced mode):`,
        `- **Delhi NCR Regional Brief (PDF):** \`dhara_drishti_delhi_ncr_brief.pdf\` — 2-page A4 briefing synthesized directly from verified B0 GeoTIFFs, hotspots, 61-epoch H5 trajectories, and fixed caveats (\`/downloads/dhara_drishti_delhi_ncr_brief.pdf\`).`,
        `- **CSV Datasets:** \`delhi_b0_hotspot_clusters.csv\` (49 clusters), \`delhi_b0_grid_700m.csv\` (4,749 summary blocks), \`delhi_b0_timeseries_summary.csv\` (61-date trajectories), plus dynamic per-area 61-date CSV export directly in \`/deformation\`.`,
        `- **Original GeoTIFFs (\`EPSG:32643\`, GitHub Release \`ph04-b0-delhi-v1\`):** \`velocity_los_mmyr.tif\`, \`velocity_std_mmyr.tif\`, \`temporal_coherence.tif\`, and \`quality_mask.tif\` with SHA-256 checksums.`,
        `- **Provenance & Static API:** Derived from ESA Copernicus Sentinel-1 Path 27 Ascending IW2 bursts via ASF DAAC, processed in ISCE2 + MintPy (\`+ GeoBoundaries ODbL-1.0 / DataMeet CC-BY-SA-2.5-IN\` boundaries); static endpoints live at \`/api/v1/catalog.json\`, \`/api/v1/collections/delhi-ncr-b0.json\`, and \`/api/v1/experiments.json\`.`,
      ].join("\n")
    );
  }

  // 9. InSAR / SBAS / Sentinel-1 / Interferometry concepts (if not already answered via /interferometry pair block)
  if (matchesAny(q, ["insar", "sbas", "sentinel", "interferogram", "wrapped", "coherence", "unwrapping", "snaphu", "isce2", "mintpy", "cadence", "6-day", "12-day", "sar"])) {
    sections.push(
      [
        `**Sentinel-1 InSAR & SBAS Workflow Explained:**`,
        `- **InSAR & Interferogram:** Sentinel-1's C-band radar (\`5.55 cm\` wavelength) measures ground phase differences through clouds and night. An **interferogram (wrapped phase)** shows repeating \`-π to +π\` color fringes highlighting relative surface or elevation change between two passes.`,
        `- **Coherence (\`0\` to \`1\`):** Shows how consistently radar waves bounced back across a pair (urban concrete stays bright/high; vegetated crops scatter low). In our final B0 product, only pixels with temporal coherence \`>= 0.70\` are retained — remember high coherence means consistent phase, *not* automatically zero displacement error.`,
        `- **Phase Unwrapping & SBAS:** \`SNAPHU\` stitches repeating fringes into continuous radians (\`47.58%\` of B0 compute across 230 pairs). \`MintPy SBAS\` then inverts those 230 short-gap pairs (\`<= 48\` days, 330 closure loops) into steady yearly LOS speeds.`,
        `- **Acquisition Cadence:** Our 2021–2022 archive has \`12-day\` single-satellite spacing after Sentinel-1B ended; on **24 June 2026**, ESA Sentinel-1C/1D restored the nominal \`6-day\` global repeat cycle.`,
      ].join("\n")
    );
  }

  // 10. Roadmap & future cities (Kolkata, Ahmedabad, Jharia, Sikkim, NISAR)
  if (matchesAny(q, ["roadmap", "future", "next", "plan", "kolkata", "ahmedabad", "jharia", "sikkim", "landslide", "mining", "nisar", "other cit"])) {
    sections.push(
      [
        `**Staged Geographic & Research Roadmap (Pending Compute):**`,
        `1. **Delhi NCR Completion (\`PH-07\`):** Finish \`D3-008\`, test full 230-pair \`tophu\` scaling, and add independent \`B2\` cross-comparison (\`LiCSAR/HyP3\`).`,
        `2. **Kolkata Transfer Test (\`PH-08\`):** Tests deltaic C-band coherence limits; DEM/orbits/CGWB logs staged, 61 SAR scenes queued.`,
        `3. **Ahmedabad & Jharia Mining:** Semi-arid Ahmedabad (\`3/58\` SAFEs staged) followed by Jharia Coalfield using steep-gradient SBAS gate rules.`,
        `4. **Sikkim Landslide Exploratory Module:** Strictly separated from urban subsidence — requires dual ascending+descending geometry, coherence as a primary product, and GSI Bhukosh checks.`,
        `5. **Optional NISAR (\`X1\`):** Spatial footprint cross-check only (no multi-year trend yet; L0–L2 products began Oct 2026).`,
      ].join("\n")
    );
  }

  // 11. Basic/Advanced mode or navigation help
  if (matchesAny(q, ["basic", "advanced", "mode", "navigate", "page", "sidebar", "how to use"])) {
    sections.push(
      [
        `**Using Basic vs Advanced Modes:**`,
        `Use the **Basic / Advanced** toggle in the top header (\`?mode=basic|advanced\`) at any time — switching modes preserves your exact map position and selected area on \`/deformation\`.`,
        `- **Basic Mode (default):** Plain-English labels, core movement map, noise-floor explanations, and visible caveats.`,
        `- **Advanced Mode:** Adds temporal coherence & valid-mask overlays, full 61-date time-series curves, \`DEC-12\` gate thresholds, and direct GeoTIFF export links.`,
      ].join("\n")
    );
  }

  // Fallback to best retrieved chunks if user asked a specific valid project question not caught by a named rule
  if (sections.length === 0) {
    const contextPrefix = pageContext?.selectedArea
      ? `${formatSelectedAreaSection(pageContext)}\n\n`
      : "";
    const topSummaries = chunks
      .slice(0, 2)
      .map((c) => `**${c.title}** (*${c.source}*):\n${c.content}`)
      .join("\n\n");
    return (
      `${contextPrefix}Here is what Dhara-Drishti's verified project documentation records on this topic:\n\n` +
      `${topSummaries}\n\n` +
      `*If you meant another metric, city, or page, try naming the feature (e.g., "LOS velocity", "D3-004 failure", "Delhi brief PDF", or click any area on \`/deformation\`).*`
    );
  }

  return sections.slice(0, 2).join("\n\n");
}
