import localitiesRaw from "@/../public/data/delhi_ncr_localities.json";
import d3007Raw from "@/data/verified/ph07_d3_007_record.json";
import gateSnapshotRaw from "@/data/verified/ph07_gate_verdict_snapshot.json";
import scalingRaw from "@/data/verified/ph07_scaling_snapshot.json";
import type { KnowledgeChunk } from "./knowledge-base";
import type { ChatHistoryTurn, ChatPageContext } from "./types";

interface LocalityEntry {
  id: string;
  name: string;
  subtitle: string;
  kind: "district" | "ward" | "hotspot" | "landmark";
  valid_px: number;
  median_vel_mmyr: number | null;
  peak_neg_mmyr: number | null;
  median_std_mmyr: number | null;
  timeseries_key: string | null;
}

const LOCALITIES = localitiesRaw as LocalityEntry[];

const LOCALITY_ALIASES: Record<string, string> = {
  noida: "DIST_GAUTAM_BUDDHA_NAGAR",
  "greater noida": "DIST_GAUTAM_BUDDHA_NAGAR",
  gurugram: "DIST_GURGAON",
  "vasant kunj": "WARD_171",
  "rk puram": "WARD_167",
  "r k puram": "WARD_167",
  "igi airport": "LOC_IGI",
  airport: "LOC_IGI",
  "reference point": "LOC_REF_PT",
  "ref point": "LOC_REF_PT",
  kapashera: "NEG-01",
  "dwarka sector": "LOC_DWARKA_SEC",
};

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Word/phrase boundary matcher so short tokens like "sar", "plan", "well", "mode", "delh"
 * never false-trigger inside words like "Sarita Vihar", "explanation", "how well", or "Delhi".
 */
function hasPhrase(q: string, phrases: readonly string[]): boolean {
  return phrases.some((phrase) => {
    const clean = phrase.trim().toLowerCase();
    if (!clean) return false;
    const re = new RegExp(`(^|[^a-z0-9])${escapeRegExp(clean)}([^a-z0-9]|$)`, "i");
    return re.test(q);
  });
}

function fmtSigned(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "unavailable";
  return `${val > 0 ? "+" : ""}${val.toFixed(digits)}`;
}

function normalizePlaceName(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function findMatchingLocalities(q: string): LocalityEntry[] {
  const normQNoDash = ` ${q.toLowerCase().replace(/[^a-z0-9]+/g, " ")} `;
  const matches: Array<{ item: LocalityEntry; score: number }> = [];

  for (const [alias, id] of Object.entries(LOCALITY_ALIASES)) {
    if (normQNoDash.includes(` ${alias} `)) {
      const found = LOCALITIES.find((l) => l.id === id);
      if (found) matches.push({ item: found, score: alias.length + 10 });
    }
  }

  for (const loc of LOCALITIES) {
    // Explicit hotspot IDs like NEG-01, POS-01
    if (/^(neg|pos)-\d+$/i.test(loc.id)) {
      const idRe = new RegExp(`(^|[^a-z0-9])${escapeRegExp(loc.id)}([^a-z0-9]|$)`, "i");
      if (idRe.test(q)) {
        matches.push({ item: loc, score: 50 });
        continue;
      }
    }

    const cleanName = normalizePlaceName(loc.name)
      .replace(/\bsub los\b|\buplift los\b|\bhotspot\b|\buplift zone\b|\bsubsidence core\b/g, "")
      .trim();

    // Skip ultra-generic single district tokens unless mentioned explicitly with full phrasing
    if (!cleanName || cleanName.length < 4) continue;
    if (["east", "west", "north", "south", "central"].includes(cleanName)) {
      if (normQNoDash.includes(` ${cleanName} delhi `)) {
        matches.push({ item: loc, score: 20 + cleanName.length });
      }
      continue;
    }

    if (normQNoDash.includes(` ${cleanName} `)) {
      matches.push({ item: loc, score: cleanName.length + (loc.kind === "ward" ? 4 : 2) });
    }
  }

  // Deduplicate by id keeping best match
  const seen = new Set<string>();
  return matches
    .sort((a, b) => b.score - a.score)
    .map((m) => m.item)
    .filter((item) => {
      if (seen.has(item.id)) return false;
      seen.add(item.id);
      return true;
    })
    .slice(0, 2);
}

function formatLocalityReply(loc: LocalityEntry): string {
  if (loc.valid_px === 0 || loc.median_vel_mmyr === null) {
    return [
      `**${loc.name}** (*${loc.subtitle}*):`,
      `- **0 valid masked pixels** intersect this area in our 61-epoch Delhi NCR B0 radar coverage.`,
      `- Either it falls outside our Southwest-centered Pass 27 IW2 bounding corridor or dense vegetation/water lowered temporal coherence below \`0.70\`. No interpolated measurements are shown.`,
    ].join("\n");
  }

  const vel = loc.median_vel_mmyr;
  const withinNoise = Math.abs(vel) < 3.8236;
  const directionNote = withinNoise
    ? `Its median rate (\`${fmtSigned(vel)} mm/yr\`) sits inside the map's quiet-area noise floor (\`±3.824 mm/yr\`), meaning the overall area is indistinguishable from background radar/atmospheric noise.`
    : vel < 0
    ? `Overall median motion is **away from** the ascending Pass 27 satellite beam (\`${fmtSigned(vel)} mm/yr\`), consistent with downward settling or eastward horizontal motion.`
    : `Overall median motion is slow **toward** the ascending Pass 27 satellite beam (\`${fmtSigned(vel)} mm/yr\`).`;

  const localizedPocketNote =
    loc.peak_neg_mmyr !== null && loc.peak_neg_mmyr <= -11.4707 && Math.abs(vel) < 11.4707
      ? `- **Localized extreme pixel inside boundary:** Peak negative pixel reaches \`${loc.peak_neg_mmyr.toFixed(2)} mm/yr\` LOS; verify on \`/deformation\` whether that reflects a narrow localized hotspot or edge pixels rather than area-wide subsidence.`
      : loc.peak_neg_mmyr !== null
      ? `- **Strongest negative pixel inside boundary:** \`${loc.peak_neg_mmyr.toFixed(2)} mm/yr\` LOS.`
      : null;

  return [
    `**${loc.name}** (*${loc.subtitle}* — Verified 2021–2022 B0 Result):`,
    `- **Median LOS velocity:** \`${fmtSigned(vel)} mm/yr\` (${loc.valid_px.toLocaleString("en-US")} valid masked UTM pixels, formal 1σ fit uncertainty \`±${(loc.median_std_mmyr ?? 0).toFixed(2)} mm/yr\`)`,
    localizedPocketNote,
    `- **Interpretation & Caveat:** ${directionNote} Single-geometry LOS rates are never automatically confirmed vertical subsidence without descending-track decomposition.`,
  ]
    .filter(Boolean)
    .join("\n");
}

function formatSelectedAreaSection(pageContext: ChatPageContext): string | null {
  const area = pageContext.selectedArea;
  if (!area) return null;

  if (area.validPixels === 0 || area.kind === "empty_nodata") {
    return [
      `**Currently Selected Area — ${area.name}:**`,
      `- **0 valid masked pixels:** Surface coherence over this selection dropped below \`0.70\` (e.g., water, crops, or trees), so B0 intentionally masks it out rather than inventing values.`,
    ].join("\n");
  }

  const vel = area.medianVelocityMmYr ?? area.velocityMmYr;
  const withinNoise = vel !== null && vel !== undefined && Math.abs(vel) < 3.8236;
  const directionNote =
    vel === null || vel === undefined
      ? "Measurement unavailable."
      : withinNoise
      ? "Within the `±3.824 mm/yr` quiet-area noise floor — indistinguishable from background noise."
      : vel < 0
      ? "Negative LOS (moving **away** from ascending Pass 27 beam — consistent with subsidence or eastward horizontal motion, NOT confirmed vertical subsidence alone)."
      : "Positive LOS (moving **toward** ascending Pass 27 beam — consistent with uplift/rebound or westward horizontal motion).";

  return [
    `**Currently Selected on Map — ${area.name}:**`,
    `- **Median / Mean LOS velocity:** \`${fmtSigned(area.medianVelocityMmYr)} mm/yr\` median${
      area.velocityMmYr !== null && area.velocityMmYr !== undefined
        ? ` (\`${fmtSigned(area.velocityMmYr)} mm/yr\` mean)`
        : ""
    }`,
    area.cumulativeDispMm !== null && area.cumulativeDispMm !== undefined
      ? `- **2021–2022 cumulative LOS change:** \`${fmtSigned(area.cumulativeDispMm, 1)} mm\``
      : null,
    area.uncertaintyMmYr !== null && area.uncertaintyMmYr !== undefined
      ? `- **Formal 1-sigma uncertainty:** \`±${area.uncertaintyMmYr.toFixed(2)} mm/yr\`${
          area.temporalCoherence !== null && area.temporalCoherence !== undefined
            ? ` · Temporal coherence \`${area.temporalCoherence.toFixed(3)}\``
            : ""
        } · \`${(area.validPixels ?? 0).toLocaleString("en-US")}\` valid px`
      : null,
    `- **How to read it:** ${directionNote}`,
  ]
    .filter(Boolean)
    .join("\n");
}

function findSpecificExperimentReply(q: string): string | null {
  const d3Match = q.match(/\bd3[-\s]?0*([1-8])\b/i);
  if (d3Match) {
    const expId = `D3-00${d3Match[1]}`;
    if (expId === "D3-007") {
      const hours = (d3007Raw.compute_wall_sec / 3600).toFixed(2);
      return [
        `**Experiment D3-007 (\`pre_unwrap_coherence_min = 0.25\`) — Gate Verdict: \`FAIL\`**`,
        `- **Runtime:** \`${Math.round(d3007Raw.compute_wall_sec).toLocaleString("en-US")} s\` (\`${hours} h\`, \`+71.3%\` **slower** than warm B0's \`16,262 s\`!), \`${d3007Raw.peak_rss_gb.toFixed(2)} GB\` peak RAM.`,
        `- **Why it failed:** ${d3007Raw.error_summary}`,
      ].join("\n");
    }
    if (expId === "D3-008") {
      return [
        `**Experiment D3-008 (\`pre_unwrap_coherence_min = 0.45\`) — Status: \`QUEUED / PAUSED\`**`,
        `- Paused early at \`24/230\` pairs on WSL2. Expected to encounter even stronger SNAPHU connected-component fragmentation than \`D3-007\` (\`0.25\`).`,
      ].join("\n");
    }

    const run = gateSnapshotRaw.runs.find((r) => r.experiment_id === expId);
    if (run) {
      const qMetrics = run.output_quality_vs_b0;
      const cost = run.computational_cost;
      const failed = run.failed_rules.length > 0 ? run.failed_rules.join(", ") : "none";
      const deltaPct = cost.compute_time_delta_pct_vs_b0;
      const wallLabel =
        cost.compute_wall_sec !== null && cost.compute_wall_sec !== undefined
          ? `\`${Math.round(cost.compute_wall_sec).toLocaleString("en-US")} s\``
          : "unavailable";
      const deltaLabel =
        deltaPct !== null && deltaPct !== undefined
          ? ` (${deltaPct > 0 ? "+" : ""}${deltaPct.toFixed(1)}% vs warm B0)`
          : "";
      const rssLabel =
        cost.peak_rss_gb !== null && cost.peak_rss_gb !== undefined
          ? `, \`${cost.peak_rss_gb.toFixed(2)} GB\` peak RAM`
          : "";
      return [
        `**Experiment ${run.experiment_id} — Gate Verdict: \`${run.gate_verdict}\`**`,
        `- **Changed setting:** \`${JSON.stringify(run.varied_parameters)}\``,
        `- **Post-coreg compute time:** ${wallLabel}${deltaLabel}${rssLabel}.`,
        run.status === "COMPLETED" && qMetrics.rmse_mmyr !== null
          ? `- **Quality vs B0:** Coverage \`${qMetrics.valid_pixel_retention_pct?.toFixed(1)}%\`, RMSE \`${qMetrics.rmse_mmyr.toFixed(2)} mm/yr\` (limit \`<= 6.69\`), Bias \`${fmtSigned(qMetrics.bias_mmyr)} mm/yr\`, Spatial \`r = ${qMetrics.spatial_corr_block_pearson?.toFixed(3)}\`, Hotspot \`F1 = ${qMetrics.hotspot_f1?.toFixed(3)}\` (limit \`>= 0.85\`).`
          : `- **Execution stopped:** Status \`${run.status}\` before deformation map completion.`,
        `- **Failed DEC-12 gate rules:** \`${failed}\`.`,
      ].join("\n");
    }
  }

  const scalingMatch = q.match(/\bb0[-\s]?(n15|n30|n45|n61)\b/i);
  if (scalingMatch) {
    const label = `B0-${scalingMatch[1].toUpperCase()}`;
    const pt = scalingRaw.points.find((p) => p.label.toUpperCase().startsWith(label));
    if (pt) {
      return [
        `**${pt.label} (${pt.n_epochs} epochs / ${pt.n_pairs} pairs — Scaling Study Evidence):**`,
        `- **Post-coreg compute:** \`${Math.round(pt.compute_wall_sec).toLocaleString("en-US")} s\`, Peak RAM \`${pt.peak_rss_gb.toFixed(2)} GB\`, Peak scratch \`${pt.peak_scratch_gb.toFixed(2)} GB\`.`,
        `- **Important framing:** Subset runs measure how runtime scales with stack length (\`T ~ N^0.7654\`) rather than representing a passing optimisation shortcut.`,
      ].join("\n");
    }
  }

  return null;
}

function buildPendingCityHonesty(cityName: string): string {
  if (cityName.toLowerCase().includes("kolkata")) {
    return [
      `**Kolkata Status (Not Yet Processed):**`,
      `- **No B0 velocity map exists for Kolkata yet** (\`PH-08\` queued). Input preparation (\`Pass 12\` orbits, \`3672×2160\` DEM, and CGWB well logs) is staged, but 61 SAR scenes have not been processed yet.`,
      `- Numbers cited in reference framing (\`-2.8 to -5.5 mm/yr\` mean) come from *Thakur et al. (2026)* literature, not our output.`,
    ].join("\n");
  }
  return [
    `**Ahmedabad Status (Not Yet Processed):**`,
    `- **No B0 velocity map exists for Ahmedabad yet** (\`PH-08\` queued). Staged inputs include \`Pass 34\` orbits, \`3348×2160\` DEM, and \`3/58\` downloaded SAR scenes.`,
    `- Literature context (\`-15 to -35 mm/yr\` in SW/SE areas) comes from *Pandit et al. (2025)* and is not our measured output yet.`,
  ].join("\n");
}

/**
 * Precision word-boundary + entity-backed QA synthesizer for Ask Dhara.
 * Resolves exact 348 Delhi NCR localities, D3-001..008 / B0-N45 records, specific InSAR concepts,
 * and route context without false substring hijacking.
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
    .find((m) => m.role === "assistant")
    ?.content.toLowerCase();

  const isDeicticFollowUp = hasPhrase(q, [
    "this area",
    "this spot",
    "this point",
    "this zone",
    "this polygon",
    "this hotspot",
    "selected",
    "this location",
    "explain this",
    "what does this",
    "about this",
  ]);

  // 1. Unsupported live predictions / real-time alerts / pending city velocity requests
  if (hasPhrase(q, ["kolkata", "ahmedabad"]) && hasPhrase(q, ["velocity", "map", "maps", "rate", "rates", "subsidence", "sinking", "moving", "data", "result", "results"])) {
    const parts: string[] = [];
    if (hasPhrase(q, ["kolkata"])) parts.push(buildPendingCityHonesty("kolkata"));
    if (hasPhrase(q, ["ahmedabad"])) parts.push(buildPendingCityHonesty("ahmedabad"));
    parts.push("Today, only the **Delhi NCR 61-epoch B0 baseline** has verified velocity, uncertainty, and time-series maps.");
    return parts.join("\n\n");
  }

  if (hasPhrase(q, ["real-time", "realtime", "alert", "alerts", "notification", "predict", "prediction", "forecast", "2027", "ai score", "risk score"])) {
    return [
      `Dhara-Drishti does **not** provide real-time alerts, future movement forecasts, or synthetic "AI risk scores".`,
      `- **Observation window:** Our verified Delhi NCR dataset covers historical acquisitions from \`2021-01-03\` to \`2022-12-24\` (\`61\` Sentinel-1 epochs; \`Validation Grade C\`).`,
      `- **Scientific stance:** Rather than publishing unvalidated risk scores, we report calibrated LOS speeds (\`mm/yr\`), \`1σ\` uncertainty, and the \`±3.824 mm/yr\` noise floor openly.`,
    ].join("\n");
  }

  // 2. Greeting / Open-ended help
  if (/^(hi|hello|hey|help|what can you do|menu)[\s!?.]*$/i.test(rawQuery.trim())) {
    const pageNote = pageContext
      ? `You are viewing **${pageContext.pageTitle}** (${isAdvanced ? "Advanced" : "Basic"} mode).`
      : "Use the top bar to switch across the six workspace views.";
    const selectedNote = pageContext?.selectedArea
      ? ` Currently selected on the map: **${pageContext.selectedArea.name}** — ask *"Explain this selected area"* for its verified rate.`
      : "";
    return [
      `I am **Ask Dhara**, Dhara-Drishti's grounded research assistant. ${pageNote}${selectedNote}`,
      `Try asking about:`,
      `- **Any Delhi NCR Place:** e.g. *"Is Sarita Vihar sinking?"*, *"Check Gurugram"*, *"Dwarka POS-01"*, or *"Noida"* (\`348\` indexed districts, wards & hotspots)`,
      `- **Maps & Science:** How to read the map, LOS velocity vs vertical subsidence, coherence, uncertainty & \`Grade C\` limits`,
      `- **Experiments & Compute:** Specific runs like \`D3-004\`, \`D3-007\`, \`B0-N45\`, or *"Why did optimisation experiments fail?"*`,
      `- **Downloads:** *"Where can I download the Delhi NCR report?"*`,
    ].join("\n");
  }

  // 3. Direct lookup of a specific D3-001..008 or B0-N15..61 experiment ID
  const specificExp = findSpecificExperimentReply(q);
  if (specificExp) {
    return specificExp;
  }

  // 4. Direct lookup of named Delhi NCR locality / ward / district / hotspot
  const matchedLocalities = findMatchingLocalities(q);
  if (matchedLocalities.length > 0) {
    return matchedLocalities.map(formatLocalityReply).join("\n\n");
  }

  // 5. Currently selected map area on /deformation
  if (pageContext?.selectedArea && (isDeicticFollowUp || (pageContext.pathname === "/deformation" && hasPhrase(q, ["area", "spot", "hotspot", "measure", "moving", "cluster", "sinking"])))) {
    const areaSection = formatSelectedAreaSection(pageContext);
    if (areaSection) return areaSection;
  }

  // 6. Active /interferometry pair/layer if on /interferometry
  if (
    pageContext?.pathname === "/interferometry" &&
    pageContext.activePair &&
    (isDeicticFollowUp || hasPhrase(q, ["pair", "wrapped", "coherence", "unwrapped", "image", "compare"]))
  ) {
    const p = pageContext.activePair;
    return [
      `**Active Interferometry View — Pair \`${p.pairId}\`:**`,
      `- Currently displaying **${p.activeLayer ?? "wrapped"}** layer${p.compareMode ? " (compare split active)" : ""}${
        p.temporalDays ? ` spanning **${p.temporalDays} days**` : ""
      }${p.perpBaselineM !== null && p.perpBaselineM !== undefined ? ` with \`${p.perpBaselineM} m\` perpendicular baseline` : ""}.`,
      `- Full visual previews are rendered from our verified anchor pair \`20210103_20210115\`; all \`230\` SBAS pairs combine inside MintPy.`,
    ].join("\n");
  }

  // 7. Focused topic handlers (checked with strict word-boundary phrases)
  const sections: string[] = [];

  if (
    hasPhrase(q, [
      "what is dhara",
      "what is dhara-drishti",
      "dhara-drishti",
      "about dhara",
      "about this project",
      "why was it built",
      "eyicps",
      "eyantra",
      "e-yantra",
      "team",
      "workstream",
      "workstreams",
      "who built",
      "sohan",
      "yash",
      "saksham",
      "shivani",
    ])
  ) {
    sections.push(
      [
        `**What Dhara-Drishti Is:**`,
        `Dhara-Drishti (**e-Yantra Innovation Challenge EYICPS#50**) is an open, CPU-first satellite research platform studying **urban ground movement in Indian cities** alongside exact **computational cost and quality trade-offs** on ordinary laptops (no GPU required).`,
        `- **Completed Baseline (\`B0\`):** \`61\` Sentinel-1 epochs over Southwest Delhi NCR (\`2021-01-03\` to \`2022-12-24\`, \`230\` pairs, \`7h 41.6m\` cold compute time, \`4.64 GB\` peak RAM, \`934,462\` valid masked pixels).`,
        `- **What Sets It Apart:** Every rate ships with \`1σ\` uncertainty, our \`±3.824 mm/yr\` noise floor, downloadable YAML configs, and transparent \`PASS/FAIL\` gate evaluations.`,
        hasPhrase(q, ["team", "workstream", "workstreams", "who built", "sohan", "yash", "saksham", "shivani"])
          ? `- **Workstreams:** \`WS-A\` Sohan (acquisition & alignment), \`WS-B\` Yash Mishra (interferometry, MintPy & sweeps), \`WS-C\` Saksham (evaluation & gates), \`WS-D\` Shivani (mapping, overlays & integration).`
          : null,
      ]
        .filter(Boolean)
        .join("\n")
    );
  }

  if (
    hasPhrase(q, [
      "read the deformation map",
      "read the map",
      "legend",
      "colors",
      "colours",
      "color scale",
      "colour scale",
      "transparent",
      "red areas",
      "blue areas",
      "grey",
      "gray",
      "map layers",
    ])
  ) {
    sections.push(
      [
        `**How to Read the Ground Movement Map (\`/deformation\`):**`,
        `- **Red / Orange:** Negative LOS velocity — ground moving **away from** the satellite beam (deep red \`< -30 mm/yr\`; orange-red \`-30.0 to -11.47 mm/yr\` exceeds \`3×\` background noise).`,
        `- **Light Gray (\`-3.82 to +3.82 mm/yr\`):** Inside the measured quiet-area noise floor (\`sigma_stable = 3.824 mm/yr\`) — treat as background noise, not confirmed motion.`,
        `- **Light Blue / Teal:** Positive LOS velocity — surface moving **toward** the satellite beam (\`> +3.82\` / \`> +11.47 mm/yr\`).`,
        `- **Transparent gaps (\`75.68%\`):** Excluded because temporal coherence fell below \`0.70\` (fields, trees, water). White ring at \`[28.6186°N, 77.0328°E]\` is the zero-motion reference anchor; thin hollow borders mark \`49\` derived hotspot clusters (\`|v| > 11.47 mm/yr\`, \`>= 25\` px).`,
      ].join("\n")
    );
  }

  if (
    hasPhrase(q, [
      "los",
      "line of sight",
      "line-of-sight",
      "velocity mean",
      "vertical subsidence",
      "vertical vs",
      "negative mean",
      "positive mean",
      "toward or away",
    ])
  ) {
    sections.push(
      [
        `**What LOS Velocity Means (and Why It Differs From Vertical Subsidence):**`,
        `**LOS (Line-of-Sight) velocity** measures movement in \`mm/yr\` directly along Sentinel-1's slanted radar beam (Pass 27 Ascending, South-to-North).`,
        `- **Negative LOS** = ground moved **away** from the satellite; **Positive LOS** = ground moved **toward** the satellite.`,
        `- **Critical Limitation:** A single ascending track mixes **vertical settling/uplift** with **~east-west horizontal shift**. Negative LOS never automatically proves pure vertical subsidence until paired with an opposing descending geometry.`,
      ].join("\n")
    );
  }

  if (
    hasPhrase(q, [
      "optimisation",
      "optimization",
      "optimisations",
      "optimizations",
      "experiments fail",
      "experiment fail",
      "why fail",
      "quality gate",
      "dec-12",
      "30.3",
      "30.3x",
      "tophu",
      "scaling curve",
      "any pass",
      "did any",
      "fastest experiment",
      "d3",
    ]) ||
    (isDeicticFollowUp && lastAssistantText?.includes("d3-"))
  ) {
    sections.push(
      [
        `**Why All 7 Evaluated D3 Optimisation Experiments Failed:**`,
        `Our locked \`DEC-12\` gate requires \`>= 85%\` pixel retention, \`RMSE <= 6.69 mm/yr\`, \`|bias| <= 2.29 mm/yr\`, spatial \`r >= 0.90\`, \`hotspot_f1 >= 0.85\`, stable noise \`<= 5.74 mm/yr\`, and \`B1 PASS\`. **0 of 7 evaluated D3 sweeps pass** (\`D3-008\` paused at \`24/230\`):`,
        `- **Temporal pruning (\`D3-001\`, \`D3-002\`, \`D3-005\`):** Inflated background noise (\`7.00–12.48 mm/yr\`) and cut hotspot \`F1\` to \`0.226–0.518\`.`,
        `- **Coarse multilooking (\`D3-003\`, \`D3-004\`):** \`D3-004\` ran fastest post-coreg (\`1,519.5 s\`, \`90.7%\` faster), but smeared compact sinking zones (\`F1 = 0.495\` vs \`0.85\` needed, \`-2.46 mm/yr\` bias).`,
        `- **Sparse baseline (\`D3-006\`):** Aborted at \`55 s\` network connectivity check.`,
        `- **Pre-unwrap masking (\`D3-007\`, \`coh >= 0.25\`):** Ran \`+71.3%\` slower (\`27,860 s\`) and crashed MintPy after shattering SNAPHU into \`3,546–7,671\` islands and dropping the reference point.`,
        `- **Benchmark caveat:** \`30.3×\` (\`2.84 s\` \`tophu ICU\` vs \`86.09 s\` \`SNAPHU\`) measured only **1 pair** (\`2021-01-03\` vs \`2021-01-15\`), not a 230-pair speedup.`,
      ].join("\n")
    );
  }

  if (
    hasPhrase(q, [
      "accurate",
      "accuracy",
      "uncertainty",
      "reliable",
      "reliability",
      "grade c",
      "validation",
      "gnss",
      "gps",
      "delh",
      "cgwb",
      "groundwater",
      "noise floor",
      "3.824",
      "limitation",
      "limitations",
      "caveat",
      "caveats",
    ])
  ) {
    sections.push(
      [
        `**Measurement Accuracy, Uncertainty & Validation Limits (\`Grade C\`):**`,
        `- **Noise Floor & Uncertainty:** Measured scatter across quiet urban reference ground is \`sigma_stable = 3.824 mm/yr\` (changes smaller than ~\`4 mm/yr\` fall within background noise). Median \`1σ\` formal velocity uncertainty is \`±1.625 mm/yr\` (\`P95 = ±2.155 mm/yr\`); median temporal coherence is \`0.7976\`.`,
        `- **Validation Grade C:** Zero GNSS stations overlap \`2021–2022\` (public station \`DELH\` starts Sept 2023). Direction & magnitude agree with published InSAR (*Garg et al. 2022*, \`B1 PASS\`), while \`10–15\` CGWB groundwater wells show weak linear correlation (\`r = 0.276\` / \`-0.150\`) because well screen depths and delay are unmodelled.`,
      ].join("\n")
    );
  }

  if (
    hasPhrase(q, [
      "download",
      "report",
      "pdf",
      "brief",
      "csv",
      "geotiff",
      "geotiffs",
      "tiff",
      "yaml",
      "config",
      "configs",
      "api",
      "catalogue",
      "catalog",
      "provenance",
      "data source",
      "come from",
    ])
  ) {
    sections.push(
      [
        `**Downloads, Report & Data Provenance (\`/data\`):**`,
        `- **Delhi NCR Brief (PDF):** \`dhara_drishti_delhi_ncr_brief.pdf\` on \`/data\` → *Deliverables & Reports* (and \`/deformation\` Advanced mode).`,
        `- **CSV Exports:** \`delhi_b0_hotspot_clusters.csv\` (49 clusters), \`delhi_b0_grid_700m.csv\` (4,749 cells), \`delhi_b0_timeseries_summary.csv\`, plus live selected-area 61-date CSV export on \`/deformation\`.`,
        `- **Original GeoTIFFs (\`EPSG:32643\`, GitHub Release \`ph04-b0-delhi-v1\`):** \`velocity_los_mmyr.tif\`, \`velocity_std_mmyr.tif\`, \`temporal_coherence.tif\`, \`quality_mask.tif\`.`,
        `- **Provenance & Static JSON API:** ESA Copernicus Sentinel-1 Path 27 Ascending IW2 bursts via ASF DAAC (ISCE2 + MintPy), open boundaries from GeoBoundaries (\`ODbL-1.0\`) & DataMeet (\`CC-BY-SA-2.5-IN\`), plus endpoints \`/api/v1/catalog.json\`, \`/api/v1/collections/delhi-ncr-b0.json\`, \`/api/v1/experiments.json\`.`,
      ].join("\n")
    );
  }

  // Fine-grained InSAR concepts — answer specifically what was asked!
  if (hasPhrase(q, ["coherence", "temporal coherence"])) {
    sections.push(
      [
        `**Coherence (Signal Consistency):**`,
        `- Measures on a \`0–1\` scale how stably radar waves scattered back from the same surface across two passes (computed over a \`5×5\` window per pair). Bright concrete/rooftops stay high; crops, bare fields, and water lose coherence.`,
        `- In our final Delhi B0 map, only pixels with **temporal coherence \`>= 0.70\`** (\`934,462\` pixels, median \`0.7976\`) are kept. High coherence indicates consistent phase, *not* automatically zero displacement error.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["interferogram", "wrapped phase", "wrapped"])) {
    sections.push(
      [
        `**Interferogram (Wrapped Phase):**`,
        `- Created by cross-multiplying two co-registered Sentinel-1 radar images of the same swath so phase differences appear as repeating \`-π to +π\` color fringes.`,
        `- Tightly packed smooth fringes indicate surface distance or elevation gradients; speckled patches reflect vegetated/water noise. Inspect real fringes from pair \`2021-01-03\` vs \`2021-01-15\` on \`/interferometry\`.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["unwrapping", "unwrap", "snaphu"])) {
    sections.push(
      [
        `**Phase Unwrapping (SNAPHU):**`,
        `- Stitches repeating \`-π to +π\` modulo radar cycles inside an interferogram into a continuous relative phase surface so MintPy can convert radians into \`mm/yr\`.`,
        `- Across all \`230\` B0 pairs, **SNAPHU took \`13,178 s\` (\`47.58%\` of total runtime)** — our single biggest computational bottleneck on CPU laptops.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["sbas", "mintpy"])) {
    sections.push(
      [
        `**SBAS & MintPy Deformation Inversion:**`,
        `- **SBAS (Small Baseline Subset)** connects short-interval pairs (\`<= 48\` days apart, perpendicular baseline \`-101.2\` to \`+170.4 m\`) into a redundant \`230\`-pair network with \`330\` triangle closure loops.`,
        `- **MintPy** inverts those unwrapped pairs anchored to reference point \`[28.6186°N, 77.0328°E]\`, filtering out \`tcoh < 0.70\` noise to output geocoded LOS velocity (\`mm/yr\`) and \`1σ\` uncertainty.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["isce2", "topsstack", "coregistration"])) {
    sections.push(
      [
        `**ISCE2 TOPS Coregistration:**`,
        `- Aligns all \`61\` Sentinel-1 SLC bursts onto a single sub-pixel radar geometry grid relative to \`2021-01-03\` using Copernicus GLO-30 DEM and precise orbits (\`< 0.02\` pixel shift). Completed in \`3h 10.6m\` (\`41.78 GB\` peak disk).`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["insar", "sentinel-1", "sentinel", "sar", "cadence", "6-day", "12-day"])) {
    sections.push(
      [
        `**Sentinel-1 SAR Cadence & InSAR Method:**`,
        `- Dhara-Drishti processes ESA Sentinel-1 C-band (\`5.55 cm\`) radar imagery via **InSAR** (comparing radar wave phase between repeated passes) to track millimeter-to-centimeter yearly surface movement regardless of clouds or daylight.`,
        `- **Repeat Cadence:** Our \`2021–2022\` Delhi study stack has \`12-day\` single-satellite spacing following Sentinel-1B's end of service; on **24 June 2026**, Sentinel-1C and 1D restored global nominal **6-day** interferometric coverage.`,
      ].join("\n")
    );
  }

  // Runtime / RAM / Disk / Status / Coverage factual questions
  if (
    hasPhrase(q, [
      "runtime",
      "how long",
      "ram",
      "memory",
      "disk",
      "storage",
      "bottleneck",
      "cpu",
      "epochs",
      "bursts",
      "pairs",
      "resolution",
      "crs",
      "hotspots",
      "strongest",
      "peak",
      "status",
      "progress",
      "ph-04",
      "baseline",
    ]) &&
    sections.length === 0
  ) {
    sections.push(
      [
        `**Delhi NCR 61-Epoch Baseline (\`B0\`) Summary Specs & Compute:**`,
        `- **Coverage & Resolution:** \`61\` Sentinel-1 dates (\`2021-01-03\` to \`2022-12-24\`), \`122\` IW2 bursts, \`230\` SBAS pairs, \`38.71 m\` UTM posting (\`EPSG:32643\`), yielding \`934,462\` valid masked pixels (\`24.32%\`).`,
        `- **Observed Extremes (LOS only):** \`-87.26\` to \`+31.41 mm/yr\` across \`49\` hotspot clusters (\`24\` away / \`25\` toward, led by **Kapashera \`NEG-01\`** at \`-83.92 mm/yr\` peak & **Dwarka \`POS-01\`** at \`+14.32 mm/yr\` median).`,
        `- **Laptop CPU Cost:** \`7h 41.6m\` cold compute (\`27,697 s\`; \`4h 31m\` warm post-coreg), \`4.64 GB\` peak RAM, \`86.88 GB\` peak scratch disk — with **SNAPHU phase unwrapping (\`47.58%\`)** as primary bottleneck.`,
      ].join("\n")
    );
  }

  if (hasPhrase(q, ["roadmap", "future", "next steps", "kolkata", "ahmedabad", "jharia", "sikkim", "landslide", "mining", "nisar", "other cities"])) {
    sections.push(
      [
        `**Staged Geographic & Research Roadmap (Pending Compute):**`,
        `1. **Delhi NCR (\`PH-07\`):** Finish \`D3-008\`, full 230-pair \`tophu\` benchmark, and independent \`B2\` cross-comparison (\`LiCSAR/HyP3\`).`,
        `2. **Kolkata (\`PH-08\`):** Humid delta C-band coherence test (\`61\` scenes queued; DEM/orbits ready).`,
        `3. **Ahmedabad & Jharia Coalfield:** Semi-arid basin (\`3/58\` SAFEs staged) + steep-gradient mining SBAS gate rules.`,
        `4. **Sikkim Landslide Module & Optional NISAR (\`X1\`):** Kept strictly separate from urban subsidence (dual geometry + coherence primary product); NISAR post-Oct 2026 L0–L2 spatial cross-check only.`,
      ].join("\n")
    );
  }

  if (hasPhrase(q, ["basic mode", "advanced mode", "reading mode", "switch mode"])) {
    sections.push(
      [
        `**Basic vs Advanced Reading Modes:**`,
        `Toggle **Basic / Advanced** anytime in the top header (\`?mode=basic|advanced\`) without resetting your map view.`,
        `- **Basic Mode (default):** Plain-English labels, core movement map, noise floor, and visible caveats.`,
        `- **Advanced Mode:** Adds temporal coherence/mask layers, 61-date time-series charts, \`DEC-12\` gate thresholds, and direct GeoTIFF specs.`,
      ].join("\n")
    );
  }

  if (sections.length > 0) {
    return sections.slice(0, 2).join("\n\n");
  }

  // 8. Honest non-matching guard: NEVER return an unrelated canned paragraph on an unmatched query!
  const contextLine = pageContext?.selectedArea
    ? ` (Tip: You currently have **${pageContext.selectedArea.name}** selected — ask *"Explain this selected area"* for its verified metrics.)`
    : "";

  const bestChunk = chunks[0];
  return [
    `I could not match **"${rawQuery.trim()}"** cleanly to a specific locality, experiment, or metric in Dhara-Drishti's verified records.${contextLine}`,
    bestChunk
      ? `- Closest documentation topic retrieved: **${bestChunk.title}** (*${bestChunk.source}*).`
      : null,
    `Try asking more specifically, for example:`,
    `- **A Delhi NCR area:** *"Is Sarita Vihar sinking?"*, *"Check Gurgaon"*, *"Noida"*, *"Dwarka"*, or *"Hotspot NEG-01"*`,
    `- **A specific run or metric:** *"Why did D3-004 fail?"*, *"How much RAM did B0 use?"*, or *"What is coherence?"*`,
    `- **Maps & downloads:** *"How do I read the deformation map?"* or *"Where can I download the Delhi NCR report?"*`,
  ]
    .filter(Boolean)
    .join("\n");
}
