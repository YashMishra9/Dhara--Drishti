import localitiesRaw from "@/../public/data/delhi_ncr_localities.json";
import timeseriesRaw from "@/../public/data/delhi_b0_timeseries.json";
import d3007Raw from "@/data/verified/ph07_d3_007_record.json";
import gateSnapshotRaw from "@/data/verified/ph07_gate_verdict_snapshot.json";
import scalingRaw from "@/data/verified/ph07_scaling_snapshot.json";
import type { KnowledgeChunk } from "./knowledge-base";
import type { ChatHistoryTurn, ChatPageContext } from "./types";
import {
  appendNumericalCitation,
  buildComparisonSummary,
  buildHindiReply,
  buildReadOnlyWorkflowHelp,
  detectHindiQuery,
} from "./bilingual-citations";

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

interface HotspotSeriesEntry {
  id: string;
  label: string;
  class: string;
  valid_px: number;
  median_vel_mmyr: number;
  mean_vel_mmyr: number;
  peak_neg_mmyr: number;
  peak_pos_mmyr: number;
  median_std_mmyr: number;
  median_tcoh: number;
  series_mean_mm: number[];
  r2_linear?: number;
}

const LOCALITIES = localitiesRaw as LocalityEntry[];
const HOTSPOT_TS = (
  timeseriesRaw as { hotspots?: Record<string, HotspotSeriesEntry> }
).hotspots ?? {};

const LOCALITY_ALIASES: Record<string, string> = {
  noida: "DIST_GAUTAM_BUDDHA_NAGAR",
  "greater noida": "DIST_GAUTAM_BUDDHA_NAGAR",
  gurugram: "DIST_GURGAON",
  "vasant kunj": "WARD_171",
  "rk puram": "WARD_167",
  "r k puram": "WARD_167",
  janakpuri: "WARD_117",
  "janak puri": "WARD_117",
  "igi airport": "LOC_IGI",
  airport: "LOC_IGI",
  samalkha: "LOC_IGI",
  "reference point": "LOC_REF_PT",
  "ref point": "LOC_REF_PT",
  kapashera: "NEG-01",
  bijwasan: "NEG-01",
  "mayur vihar": "NEG-02",
  khoda: "NEG-02",
  dwarka: "POS-01",
  "dwarka sector 21": "LOC_DWARKA_21",
};

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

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
      if (found) matches.push({ item: found, score: alias.length + 12 });
    }
  }

  for (const loc of LOCALITIES) {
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
      `- Either it lies outside our Southwest-centered Pass 27 IW2 bounding corridor or vegetation/water reduced temporal coherence below \`0.70\`. No interpolated values are shown.`,
    ].join("\n");
  }

  const tsEntry = loc.timeseries_key ? HOTSPOT_TS[loc.timeseries_key] : undefined;
  const isPositiveCluster = loc.id.startsWith("POS-") || tsEntry?.class === "uplift_los";
  const vel = loc.median_vel_mmyr;
  const withinNoise = Math.abs(vel) < 3.8236;

  const directionNote = withinNoise
    ? `Its median rate (\`${fmtSigned(vel)} mm/yr\`) sits inside the map's quiet-area noise floor (\`±3.824 mm/yr\`), so area-wide motion is indistinguishable from background noise.`
    : vel < 0
    ? `Overall median motion is **away from** the ascending Pass 27 satellite beam (\`${fmtSigned(vel)} mm/yr\`), consistent with surface settling or eastward horizontal motion.`
    : `Overall median motion is **toward** the ascending Pass 27 satellite beam (\`${fmtSigned(vel)} mm/yr\`, consistent with slight uplift/rebound or westward shift).`;

  let extremeLine: string | null = null;
  if (isPositiveCluster && tsEntry) {
    extremeLine = `- **Peak positive LOS pixel:** \`+${tsEntry.peak_pos_mmyr.toFixed(2)} mm/yr\` (2-year H5 cumulative \`${fmtSigned(
      tsEntry.series_mean_mm[tsEntry.series_mean_mm.length - 1],
      1
    )} mm\`, median coherence \`${tsEntry.median_tcoh.toFixed(3)}\`).`;
  } else if (tsEntry && loc.kind === "hotspot") {
    extremeLine = `- **Peak negative LOS pixel:** \`${tsEntry.peak_neg_mmyr.toFixed(2)} mm/yr\` (2-year H5 cumulative \`${fmtSigned(
      tsEntry.series_mean_mm[tsEntry.series_mean_mm.length - 1],
      1
    )} mm\`, median coherence \`${tsEntry.median_tcoh.toFixed(3)}\`).`;
  } else if (loc.peak_neg_mmyr !== null) {
    if (loc.peak_neg_mmyr < 0) {
      extremeLine =
        loc.peak_neg_mmyr <= -11.4707 && Math.abs(vel) < 11.4707
          ? `- **Localized negative pocket inside boundary:** Strongest negative pixel reaches \`${loc.peak_neg_mmyr.toFixed(2)} mm/yr\` LOS; inspect \`/deformation\` to see whether it is a compact local pocket rather than district-wide sinking.`
          : `- **Strongest negative pixel inside boundary:** \`${loc.peak_neg_mmyr.toFixed(2)} mm/yr\` LOS.`;
    } else {
      extremeLine = `- **Minimum pixel inside boundary:** \`+${loc.peak_neg_mmyr.toFixed(2)} mm/yr\` LOS (no negative/away pixels detected inside boundary).`;
    }
  }

  return [
    `**${loc.name}** (*${loc.subtitle}* — Verified 2021–2022 B0 Result):`,
    `- **Median LOS velocity:** \`${fmtSigned(vel)} mm/yr\` (${loc.valid_px.toLocaleString("en-US")} valid masked UTM pixels, formal 1σ fit uncertainty \`±${(loc.median_std_mmyr ?? 0).toFixed(2)} mm/yr\`)`,
    extremeLine,
    `- **Interpretation & Caveat:** ${directionNote} Single-geometry LOS rates are never automatically confirmed pure vertical subsidence without descending-track decomposition.`,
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
      `- **0 valid masked pixels:** Surface coherence over this selection dropped below \`0.70\` (e.g., water, crops, or trees), so B0 masks it out rather than inventing measurements.`,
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
      ? "Negative LOS (moving **away** from ascending Pass 27 beam — consistent with subsidence or eastward horizontal motion, NOT confirmed pure vertical subsidence alone)."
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

function formatSingleExperiment(expId: string): string | null {
  if (expId === "D3-007") {
    const hours = (d3007Raw.compute_wall_sec / 3600).toFixed(2);
    return [
      `**Experiment D3-007 (\`pre_unwrap_coherence_min = 0.25\`) — Gate Verdict: \`FAIL\`**`,
      `- **Runtime:** \`${Math.round(d3007Raw.compute_wall_sec).toLocaleString("en-US")} s\` (\`${hours} h\`, \`+71.3%\` **slower** than warm B0's \`16,262 s\`), \`${d3007Raw.peak_rss_gb.toFixed(2)} GB\` peak RAM.`,
      `- **Why it failed:** ${d3007Raw.error_summary}`,
    ].join("\n");
  }
  if (expId === "D3-008") {
    return [
      `**Experiment D3-008 (\`pre_unwrap_coherence_min = 0.45\`) — Verdict: \`FAIL (Mask Collapse)\`**`,
      `- Empirically verified on \`24\` unwrapped \`.conncomp\` rasters: connected-component intersection collapsed to \`0.0%\` (\`0\` overlapping valid pixels) across just the first \`10\` pairs, proving deterministic MintPy \`reference_point\` failure matching \`D3-007\` without burning 8 GPU/CPU-hours.`,
    ].join("\n");
  }

  const run = gateSnapshotRaw.runs.find((r) => r.experiment_id === expId);
  if (!run) return null;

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
    `- **Setting:** \`${JSON.stringify(run.varied_parameters)}\``,
    `- **Post-coreg compute time:** ${wallLabel}${deltaLabel}${rssLabel}.`,
    run.status === "COMPLETED" && qMetrics.rmse_mmyr !== null
      ? `- **Quality vs B0:** Coverage \`${qMetrics.valid_pixel_retention_pct?.toFixed(1)}%\`, RMSE \`${qMetrics.rmse_mmyr.toFixed(2)} mm/yr\` (limit \`<= 6.69\`), Bias \`${fmtSigned(qMetrics.bias_mmyr)} mm/yr\`, Spatial \`r = ${qMetrics.spatial_corr_block_pearson?.toFixed(3)}\`, Hotspot \`F1 = ${qMetrics.hotspot_f1?.toFixed(3)}\` (limit \`>= 0.85\`).`
      : `- **Execution stopped:** Status \`${run.status}\` before deformation map completion.`,
    `- **Failed DEC-12 gate rules:** \`${failed}\`.`,
  ].join("\n");
}

function findSpecificExperimentReply(q: string): string | null {
  const d3Matches = [...q.matchAll(/\bd3[-\s]?0*([1-9])\b/gi)];
  if (d3Matches.length > 0) {
    const ids = Array.from(new Set(d3Matches.map((m) => `D3-00${m[1]}`))).slice(0, 2);
    const blocks = ids.map(formatSingleExperiment).filter((x): x is string => Boolean(x));
    if (blocks.length > 0) return blocks.join("\n\n");
  }

  const scalingMatches = [...q.matchAll(/\bb0[-\s]?(n15|n30|n45|n61)\b/gi)];
  if (scalingMatches.length > 0) {
    const labels = Array.from(
      new Set(scalingMatches.map((m) => `B0-${m[1].toUpperCase()}`))
    ).slice(0, 2);
    const blocks = labels
      .map((label) => {
        const pt = scalingRaw.points.find((p) => p.label.toUpperCase().startsWith(label));
        if (!pt) return null;
        return [
          `**${pt.label} (${pt.n_epochs} epochs / ${pt.n_pairs} pairs — Scaling Study Evidence):**`,
          `- **Post-coreg compute:** \`${Math.round(pt.compute_wall_sec).toLocaleString("en-US")} s\`, Peak RAM \`${pt.peak_rss_gb.toFixed(2)} GB\`, Peak scratch \`${pt.peak_scratch_gb.toFixed(2)} GB\`.`,
          `- **Important framing:** Subset runs measure how runtime scales with stack length (\`T ~ N^0.7654\`) rather than representing an optimisation speedup.`,
        ].join("\n");
      })
      .filter((x): x is string => Boolean(x));
    if (blocks.length > 0) return blocks.join("\n\n");
  }

  return null;
}

function buildPendingCityHonesty(cityName: string): string {
  if (cityName.toLowerCase().includes("kolkata")) {
    return [
      `**Kolkata Status (External B2 Checked; Full 61-Epoch B0 Deferred):**`,
      `- **No local ISCE2 B0 velocity map exists for Kolkata yet** — external Earthdata ASF burst download throttled at \`~5–20 KB/s\`, deferring full 61-epoch staging.`,
      `- However, our **independent COMET-LiCSAR \`012A_06687_181919\` \`B2\` check** processed \`94\` pairs (\`<=24d\`, \`61\` epochs, \`20,039\` valid \`100 m\` px, median temporal coherence \`0.9986\`; *Thakur et al. 2026* box \`[88.32..88.44, 22.48..22.61]\` shows \`P5 = -0.96\` to \`mean = +2.72 mm/yr\` relative to \`[22.5145, 88.3185]\` without GACOS).`,
    ].join("\n");
  }
  return [
    `**Ahmedabad Status (3-Epoch Config Screening Complete; 58-Epoch B0 Deferred):**`,
    `- **No 58-epoch velocity map exists for Ahmedabad yet** (deferred by throttled Earthdata ASF bandwidth), so multi-year rates from *Pandit et al. (2025)* (\`-15 to -35 mm/yr\`) remain external literature only.`,
    `- **What IS verified:** Config-only **3-epoch Track 34 IW3** pipeline execution succeeded cleanly with zero \`src/\` edits (\`2,001,228\` valid px, median coherence \`0.9383\`), locking \`AMD-REF-01 [23.055, 72.585]\` (\`tcoh = 0.9941\`, \`PASS\`) in \`configs/cities/ahmedabad.yaml\`.`,
  ].join("\n");
}

function buildDelhiResultsSummary(): string {
  return [
    `**Verified Delhi NCR 61-Epoch Findings (\`2021-01-03\` to \`2022-12-24\`):**`,
    `- **Overall City Picture:** Across \`934,462\` valid masked urban pixels (\`24.32%\` of the box at \`38.71 m\` UTM resolution), \`42.5%\` (\`397,059\` px) fall within the \`±3.824 mm/yr\` quiet noise floor, \`47.8%\` (\`446,277\` px) show mild positive shift (\`+3.82 to +11.47 mm/yr\`), and \`1.2%\` (\`11,211\` px) show fast negative-LOS motion below \`-11.47 mm/yr\`.`,
    `- **Fastest Negative-LOS Corridors (\`24\` clusters):** Largest sustained cluster is **\`NEG-01\` (Kapashera–Bijwasan: \`1,895\` px / \`2.84 km²\`, median \`-35.5 mm/yr\`, peak \`-83.92 mm/yr\`, \`-76.7 mm\` 2-yr cumulative)**. Sharpest single pixel on the grid reaches **\`-87.26 mm/yr\`** inside **\`NEG-02\`** (East Delhi / Khoda–Vasundhara border near Gautam Buddha Nagar, median \`-31.29 mm/yr\`).`,
    `- **Positive-LOS Zones (\`25\` clusters):** Led by **\`POS-01\` (Dwarka Sector 9–12: \`+14.28 mm/yr\` UTM median / \`+14.32 mm/yr\` H5, \`+21.8 mm\` 2-yr shift)**. Reminder: single-track ascending LOS motion is not automatically pure vertical subsidence (\`Grade B\` via \`B2\` COMET-LiCSAR \`r=0.9748\` + CGWB wells; zero 2021–2022 GNSS overlap).`,
  ].join("\n");
}

export function buildGroundedReply(
  rawQuery: string,
  history: ChatHistoryTurn[],
  pageContext: ChatPageContext | undefined,
  chunks: readonly KnowledgeChunk[],
): string {
  const isHindi = detectHindiQuery(rawQuery, pageContext);
  if (isHindi) {
    const qLower = rawQuery.trim().toLowerCase();
    const matched = findMatchingLocalities(qLower);
    const exp = findSpecificExperimentReply(qLower);
    const actionHelp =
      matched.length === 0 && !exp
        ? buildReadOnlyWorkflowHelp(rawQuery, true)
        : null;
    const rawReply =
      actionHelp ?? buildHindiReply(rawQuery, pageContext, matched, exp);
    return appendNumericalCitation(rawReply, pageContext, chunks, true);
  }
  const reply = _buildEnglishGroundedReply(rawQuery, history, pageContext, chunks);
  return appendNumericalCitation(reply, pageContext, chunks, false);
}

function _buildEnglishGroundedReply(
  rawQuery: string,
  history: ChatHistoryTurn[],
  pageContext: ChatPageContext | undefined,
  chunks: readonly KnowledgeChunk[],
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
    "tell me more",
    "explain more",
    "why?",
    "why did it fail",
  ]);

  // 1. Unsupported live predictions / real-time alerts / pending city velocity requests
  if (
    hasPhrase(q, ["kolkata", "ahmedabad"]) &&
    hasPhrase(q, [
      "velocity",
      "map",
      "maps",
      "rate",
      "rates",
      "subsidence",
      "sinking",
      "moving",
      "data",
      "result",
      "results",
      "why not",
      "why isn",
      "missing",
    ])
  ) {
    const parts: string[] = [];
    if (hasPhrase(q, ["kolkata"])) parts.push(buildPendingCityHonesty("kolkata"));
    if (hasPhrase(q, ["ahmedabad"])) parts.push(buildPendingCityHonesty("ahmedabad"));
    parts.push(
      "Today, only the **Delhi NCR 61-epoch B0 baseline** has verified velocity, uncertainty, and time-series maps."
    );
    return parts.join("\n\n");
  }

  if (
    hasPhrase(q, [
      "real-time",
      "realtime",
      "alert",
      "alerts",
      "notification",
      "predict",
      "prediction",
      "forecast",
      "2027",
      "future subsidence",
      "ai score",
      "risk score",
    ])
  ) {
    return [
      `Dhara-Drishti does **not** provide real-time alerts, future movement forecasts, or synthetic "AI risk scores".`,
      `- **Observation window:** Our verified Delhi NCR dataset covers historical acquisitions from \`2021-01-03\` to \`2022-12-24\` (\`61\` Sentinel-1 epochs; \`Validation Grade B\` multi-proxy via \`B2\` COMET-LiCSAR + CGWB; no 2021–2022 GNSS).`,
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
      `- **Delhi NCR Results & Any Place:** e.g. *"Is Delhi sinking?"*, *"Is Sarita Vihar sinking?"*, *"Dwarka"*, *"Noida"*, or *"Gurgaon"* (\`348\` indexed districts, wards & hotspots)`,
      `- **Maps & Science:** *"How do I read the deformation map?"*, *"Why are parts of the map blank?"*, or *"What does LOS velocity mean?"*`,
      `- **Experiments & Compute:** *"Why did D3-004 fail?"*, *"Compare D3-002 and D3-004"*, or *"Why did optimisation experiments fail?"*`,
      `- **Downloads:** *"Where can I download the Delhi NCR report?"*`,
    ].join("\n");
  }

  // 3. Direct lookup of specific D3-001..008 or B0-N15..61 experiments
  const specificExp = findSpecificExperimentReply(q);
  if (specificExp) {
    return specificExp;
  }

  // 4. Direct lookup of named Delhi NCR locality / ward / district / hotspot
  const matchedLocalities = findMatchingLocalities(q);
  if (matchedLocalities.length > 0) {
    if (
      matchedLocalities.length >= 2 &&
      /\b(compare|vs|versus|difference)\b/i.test(q)
    ) {
      const cmp = buildComparisonSummary(matchedLocalities, false);
      if (cmp) return cmp;
    }
    return matchedLocalities.map(formatLocalityReply).join("\n\n");
  }

  // 5. Currently selected map area on /deformation
  if (
    pageContext?.selectedArea &&
    (isDeicticFollowUp ||
      (pageContext.pathname === "/deformation" &&
        hasPhrase(q, ["spot", "cluster", "selected"])))
  ) {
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
      `- Full visual previews come from our verified anchor pair \`20210103_20210115\`; all \`230\` SBAS pairs combine inside MintPy.`,
    ].join("\n");
  }

  // 7. Focused topic handlers
  const sections: string[] = [];

  // A. "Is Delhi sinking?", "Which areas are sinking fastest?", "What did Sentinel-1 find in Delhi?"
  if (
    (hasPhrase(q, ["delhi", "delhi ncr"]) &&
      hasPhrase(q, [
        "sinking",
        "subsiding",
        "subsidence",
        "moving",
        "movement",
        "happening",
        "find",
        "found",
        "result",
        "results",
        "fastest",
        "worst",
        "hotspots",
        "areas",
        "zones",
        "how much",
        "summary",
      ])) ||
    hasPhrase(q, [
      "fastest sinking",
      "worst subsidence",
      "top hotspots",
      "which areas are sinking",
      "where is it sinking",
      "how much subsidence",
      "sinking fastest",
    ])
  ) {
    sections.push(buildDelhiResultsSummary());
  }

  // B. Hotspot definition rule
  if (hasPhrase(q, ["hotspot rule", "how are hotspots", "defined", "hotspots defined", "threshold", "11.47", "8-connected", "cluster"])) {
    sections.push(
      [
        `**How Derived Hotspot Polygons Are Defined (\`quality_gate.yaml\` Rule):**`,
        `- A valid quality-masked pixel (\`tcoh >= 0.70\`) must exceed **\`|v| > 11.4707 mm/yr\`** — i.e., \`3 × sigma_stable\` (\`3 × 3.8236 mm/yr\`, the quiet-area noise floor).`,
        `- Qualifying pixels are grouped using **\`8-connected\` (\`3×3\`) adjacency** on the \`38.71 m\` UTM grid with minimum size **\`25\` pixels (\`>= 0.0375 km²\`)**, yielding \`24\` negative-LOS clusters and \`25\` positive-LOS clusters (\`49\` total).`,
      ].join("\n")
    );
  }

  // C. Project Identity
  if (
    hasPhrase(q, [
      "what is dhara",
      "what is dhara-drishti",
      "dhara-drishti",
      "what is this website",
      "what does this website do",
      "what is this platform",
      "what is this project",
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

  // D. Why parts of map are blank/empty/masked
  if (
    hasPhrase(q, [
      "hole",
      "holes",
      "gap",
      "gaps",
      "empty",
      "blank",
      "missing",
      "uncolored",
      "uncoloured",
      "nodata",
      "no data",
      "transparent",
      "why no data",
    ])
  ) {
    sections.push(
      [
        `**Why Parts of the Map Are Transparent / Uncolored (\`75.68%\` Masked):**`,
        `- Pixels whose temporal radar coherence falls below **\`0.70\`** (farmland, floodplains, vegetated parks, trees, water bodies) are excluded by \`quality_mask.tif\`.`,
        `- Masking out noisy pixels instead of interpolating over them guarantees that uncolored ground never displays false movement values.`,
      ].join("\n")
    );
  }

  // E. How to read the deformation map
  if (
    hasPhrase(q, [
      "read the deformation map",
      "read the map",
      "explain this map",
      "explain the map",
      "legend",
      "colors",
      "colours",
      "color scale",
      "colour scale",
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
        `- **Light Gray (\`-3.82 to +3.82 mm/yr\`):** Inside the quiet-area noise floor (\`sigma_stable = 3.824 mm/yr\`) — treat as background noise, not reliable motion.`,
        `- **Light Blue / Teal:** Positive LOS velocity — surface moving **toward** the satellite beam (\`> +3.82\` / \`> +11.47 mm/yr\`).`,
        `- **Reference & Overlays:** White ring at \`[28.6186°N, 77.0328°E]\` is the zero-motion reference anchor; thin hollow borders mark \`49\` derived hotspot clusters; toggle **Uncertainty (1σ)** to dim lower-confidence areas.`,
      ].join("\n")
    );
  }

  // F. LOS vs Vertical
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
      "-87.26",
    ])
  ) {
    sections.push(
      [
        `**What LOS Velocity Means (and Why It Differs From Vertical Subsidence):**`,
        `**LOS (Line-of-Sight) velocity** measures movement in \`mm/yr\` directly along Sentinel-1's slanted radar beam (Pass 27 Ascending, South-to-North).`,
        `- **Negative LOS** = ground moved **away** from the satellite (\`-87.26 mm/yr\` is the sharpest negative pixel in Delhi B0); **Positive LOS** = ground moved **toward** the satellite.`,
        `- **Critical Limitation:** A single ascending track mixes **vertical settling/uplift** with **~east-west horizontal shift**. Negative LOS never automatically proves pure vertical subsidence until paired with a descending track.`,
      ].join("\n")
    );
  }

  // G. Optimisation / D3 / Speed-vs-Accuracy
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
      "reduce pairs",
      "fewer pairs",
      "speed up",
      "shortcut",
      "shortcuts",
      "multilook",
      "multilooking",
      "trade-off",
      "tradeoff",
      "cost vs quality",
    ]) ||
    (isDeicticFollowUp && lastAssistantText?.includes("d3-"))
  ) {
    sections.push(
      [
        `**Why All 9 Tested D3 Optimisation Experiments Failed:**`,
        `Our locked \`DEC-12\` gate requires \`>= 85%\` pixel retention, \`RMSE <= 6.69 mm/yr\`, \`|bias| <= 2.29 mm/yr\`, spatial \`r >= 0.90\`, \`hotspot_f1 >= 0.85\`, stable noise \`<= 5.74 mm/yr\`, and \`B1 PASS\`. **0 of 9 tested D3 sweeps pass**:`,
        `- **Temporal pruning (\`D3-001\`, \`D3-002\`, \`D3-005\`):** Inflated background noise (\`7.00–12.48 mm/yr\`) and cut hotspot \`F1\` to \`0.226–0.518\`.`,
        `- **Coarse multilooking (\`D3-003\`, \`D3-004\`):** \`D3-004\` ran fastest post-coreg (\`1,519.5 s\`, \`90.7%\` faster), but smeared compact sinking zones (\`F1 = 0.495\` vs \`0.85\` needed, \`-2.46 mm/yr\` bias).`,
        `- **Sparse baseline (\`D3-006\`):** Aborted at \`55 s\` network connectivity check.`,
        `- **Pre-unwrap masking (\`D3-007\` \`0.25\` & \`D3-008\` \`0.45\`):** \`D3-007\` ran \`+71.3%\` slower (\`27,860 s\`) and crashed MintPy after shattering SNAPHU into \`3,546–7,671\` islands; \`D3-008\` collapsed to \`0.0%\` overlap across just the first \`10\` pairs.`,
        `- **Full-stack \`tophu_icu\` (\`D3-009\`, \`goldstein_alpha = 0.5\`):** Finished all \`230\` pairs in \`5,380 s\` (\`-66.9%\` compute), but conservative region-growing dropped valid pixel retention to \`34.02%\` (\`< 85%\`), spatial \`r = 0.676\`, hotspot \`F1 = 0.151\`, and raised noise to \`7.36 mm/yr\`. Proves why the \`30.3×\` single-pair winter benchmark (\`2.84 s\` vs \`86.09 s\`) does not generalize cleanly across a 2-year seasonal stack.`,
      ].join("\n")
    );
  }

  // H. Accuracy, Literature, GNSS, CGWB
  if (
    hasPhrase(q, [
      "accurate",
      "accuracy",
      "uncertainty",
      "reliable",
      "reliability",
      "grade b",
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
      "garg",
      "thakur",
      "pandit",
      "literature",
    ])
  ) {
    sections.push(
      [
        `**Measurement Accuracy, Validation Grade \`B\` (Multi-Proxy) & Literature Checks:**`,
        `- **Noise Floor & Uncertainty:** Scatter over stable urban reference ground is \`sigma_stable = 3.824 mm/yr\` (changes smaller than ~\`4 mm/yr\` lie in noise). Median \`1σ\` velocity uncertainty is \`±1.625 mm/yr\` (\`P95 = ±2.155 mm/yr\`); median temporal coherence is \`0.7976\`.`,
        `- **Validation Grade B (Multi-Proxy; Still Zero Overlapping GNSS):** No continuous GPS station overlaps \`2021–2022\` (\`DELH\` began Sept 2023). Our \`B1\` literature check **PASSES** (*Garg et al. 2022*), and our independent \`B2\` cross-check against COMET-LiCSAR (\`027A_06190_131313\`, \`111\` pairs) achieves Pearson \`r = 0.9748\` (\`rho = 0.921\`, \`RMSE = 2.551 mm/yr\`) across \`526\` 500 m blocks — ruling out systemic local pipeline bugs while remaining an InSAR cross-comparison, not ground truth. \`CGWB\` wells show weak correlation (\`r = 0.276\` / \`-0.150\`) due to mixed borehole depths.`,
      ].join("\n")
    );
  }

  // I. Downloads & Provenance
  if (
    hasPhrase(q, [
      "download",
      "downloads",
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

  // J. Fine-grained InSAR concepts
  if (hasPhrase(q, ["coherence", "temporal coherence"])) {
    sections.push(
      [
        `**Coherence (Signal Consistency):**`,
        `- Measures on a \`0–1\` scale how stably radar waves scattered back from the same surface across two passes (\`5×5\` window per pair). Concrete/rooftops stay high; crops and water scatter low.`,
        `- Final B0 retains only **temporal coherence \`>= 0.70\`** (\`934,462\` pixels, median \`0.7976\`). High coherence means consistent phase, *not* automatically zero displacement error.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["interferogram", "wrapped phase", "wrapped"])) {
    sections.push(
      [
        `**Interferogram (Wrapped Phase):**`,
        `- Cross-multiplies two aligned Sentinel-1 radar passes so phase differences appear as repeating \`-π to +π\` color fringes. Smooth fringes highlight deformation or elevation gradients; inspect real pair \`2021-01-03\` vs \`2021-01-15\` on \`/interferometry\`.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["unwrapping", "unwrap", "snaphu"])) {
    sections.push(
      [
        `**Phase Unwrapping (SNAPHU):**`,
        `- Stitches repeating \`-π to +π\` modulo radar cycles inside each interferogram into continuous relative radians for MintPy inversion.`,
        `- Across \`230\` B0 pairs, **SNAPHU consumed \`13,178 s\` (\`47.58%\` of runtime)** — the single dominant bottleneck on laptop CPUs.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["sbas", "mintpy"])) {
    sections.push(
      [
        `**SBAS & MintPy Deformation Inversion:**`,
        `- **SBAS** connects short-interval pairs (\`<= 48\` days, perpendicular baseline \`-101.2\` to \`+170.4 m\`) into \`230\` pairs with \`330\` triangle closure loops; **MintPy** inverts them into LOS velocity (\`mm/yr\`) and \`1σ\` uncertainty relative to \`[28.6186°N, 77.0328°E]\`.`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["isce2", "topsstack", "coregistration"])) {
    sections.push(
      [
        `**ISCE2 TOPS Coregistration:**`,
        `- Aligns all \`61\` Sentinel-1 SLC bursts onto one sub-pixel geometry grid (\`< 0.02\` px shift) using Copernicus GLO-30 DEM and precise orbits in \`3h 10.6m\` (\`41.78 GB\` peak disk).`,
      ].join("\n")
    );
  } else if (hasPhrase(q, ["insar", "sentinel-1", "sentinel", "sar", "cadence", "6-day", "12-day"])) {
    sections.push(
      [
        `**Sentinel-1 SAR Cadence & InSAR Method:**`,
        `- Processes ESA Sentinel-1 C-band (\`5.55 cm\`) radar imagery via **InSAR** to measure ground movement day/night and through clouds.`,
        `- Our \`2021–2022\` Delhi stack has \`12-day\` single-satellite spacing; on **24 June 2026**, Sentinel-1C and 1D restored nominal **6-day** global interferometric coverage.`,
      ].join("\n")
    );
  }

  // K. Compute / Specs / Status
  if (
    hasPhrase(q, [
      "runtime",
      "how long",
      "ram",
      "memory",
      "disk",
      "storage",
      "gb",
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
      "b0",
    ]) &&
    sections.length === 0
  ) {
    sections.push(
      [
        `**Delhi NCR 61-Epoch Baseline (\`B0\`) Specs & CPU Cost:**`,
        `- **Coverage & Grid:** \`61\` dates (\`2021-01-03\` to \`2022-12-24\`), \`122\` IW2 bursts, \`230\` SBAS pairs, \`38.71 m\` UTM grid (\`EPSG:32643\`), \`934,462\` valid pixels (\`24.32%\`).`,
        `- **Observed Range (LOS):** \`-87.26\` to \`+31.41 mm/yr\` across \`49\` hotspots (\`NEG-01\` Kapashera \`-83.92 mm/yr\` peak, \`NEG-02\` \`-87.26 mm/yr\` peak pixel; \`POS-01\` Dwarka \`+14.28\` UTM / \`+14.32 mm/yr\` H5).`,
        `- **Laptop CPU Cost:** \`7h 41.6m\` cold (\`27,697 s\`; \`4h 31m\` post-coreg), \`4.64 GB\` peak RAM, \`86.88 GB\` peak scratch disk (**SNAPHU = \`47.58%\`** bottleneck).`,
      ].join("\n")
    );
  }

  // L. Roadmap & Pending / Non-Supported Cities
  if (
    hasPhrase(q, [
      "roadmap",
      "future",
      "next steps",
      "kolkata",
      "ahmedabad",
      "jharia",
      "sikkim",
      "landslide",
      "mining",
      "nisar",
      "mumbai",
      "chennai",
      "guwahati",
      "bengaluru",
      "bangalore",
      "hyderabad",
      "other cities",
      "supported cities",
      "how many cities",
    ])
  ) {
    sections.push(
      [
        `**City Coverage & Staged Roadmap:**`,
        `Today, only **Delhi NCR** has completed \`B0\` velocity maps. Expansion proceeds strictly city-by-city as compute finishes:`,
        `1. **Delhi NCR (\`PH-07\` Complete):** All \`9\` D3 runs evaluated (\`0/9 pass\` locked gate, incl. \`D3-009 tophu_icu\` & \`D3-008\` mask collapse); \`B2\` COMET-LiCSAR cross-check achieved \`r = 0.9748\` across \`526\` blocks (\`Grade B\`).`,
        `2. **Ahmedabad & Kolkata (\`PH-08\` Screened):** Ahmedabad config-only 3-epoch Track 34 screening passed (\`2.00M\` px, \`tcoh 0.9383\`); Kolkata \`012A\` COMET-LiCSAR \`B2\` checked (\`94\` pairs); full 58/61-epoch ASF downloads deferred by throttled \`~5–20 KB/s\` bandwidth.`,
        `3. **Jharia Mining & Sikkim Landslides (Future):** Steep-gradient mining gate for Jharia; dual-geometry + coherence-first module strictly separate for Sikkim landslides. Cities outside our config (\`Mumbai\`, \`Chennai\`, \`Guwahati\`) are deferred Stage 5 targets with zero data today.`,
      ].join("\n")
    );
  }

  if (hasPhrase(q, ["basic mode", "advanced mode", "reading mode", "switch mode"])) {
    sections.push(
      [
        `**Basic vs Advanced Reading Modes:**`,
        `Toggle **Basic / Advanced** anytime in the top header (\`?mode=basic|advanced\`) without losing your map position.`,
        `- **Basic Mode (default):** Plain-English labels, core movement map, noise floor, and visible caveats.`,
        `- **Advanced Mode:** Adds temporal coherence/mask overlays, 61-date point charts, \`DEC-12\` gate thresholds, and direct GeoTIFF specs.`,
      ].join("\n")
    );
  }

  if (sections.length > 0) {
    return sections.slice(0, 2).join("\n\n");
  }

  const workflowGuide = buildReadOnlyWorkflowHelp(rawQuery, false);
  if (workflowGuide) {
    return workflowGuide;
  }

  // 8. Honest fallback when no specific verified topic/entity matches cleanly
  const contextLine = pageContext?.selectedArea
    ? ` (You currently have **${pageContext.selectedArea.name}** selected — ask *"Explain this selected area"* for its verified metrics.)`
    : "";

  const bestChunk = chunks[0];
  return [
    `I could not match **"${rawQuery.trim()}"** cleanly to a specific locality, experiment, or measurement in Dhara-Drishti's verified records.${contextLine}`,
    bestChunk
      ? `- Closest documentation topic: **${bestChunk.title}** (*${bestChunk.source}*).`
      : null,
    `Try asking about a specific place, run, or metric — for example: *"Is Delhi sinking?"*, *"Is Sarita Vihar sinking?"*, *"Dwarka"*, *"Compare D3-002 and D3-004"*, *"Why are parts of the map blank?"*, or *"Where can I download the Delhi NCR report?"*.`,
  ]
    .filter(Boolean)
    .join("\n");
}
