import targets from "../../data/verified/release_targets.json";
import { additions } from "./releases";
import stage1aRaw from "@/data/verified/ph04_stage1a_metrics.json";
import stage1bcRaw from "@/data/verified/ph04_stage1bc_metrics.json";
import stage2aRaw from "@/data/verified/ph04_stage2a_metrics.json";
import ph04ConsolidatedRaw from "@/data/verified/ph04_consolidated_summary.json";
import ph07GateVerdictRaw from "@/data/verified/ph07_gate_verdict_snapshot.json";
import ph07ScalingRaw from "@/data/verified/ph07_scaling_snapshot.json";
import ph07D3007Raw from "@/data/verified/ph07_d3_007_record.json";
import delhiB0RasterMetaRaw from "@/data/verified/delhi_b0_raster_meta.json";
import pairNetworkRaw from "@/data/verified/ph04_pair_network.json";
import coregManifestRaw from "@/data/verified/ph04_coreg_manifest.json";
import anchorPreviewMeta from "@/data/verified/anchor_pair_preview_meta.json";
import realPairHandoff from "@/data/verified/ph02_real_pair_handoff.json";
import mod05Comparison from "@/data/verified/ph02_mod05_comparison.json";
import unwrapBenchmarkRaw from "@/data/verified/ph02_unwrap_benchmark.json";
import residualOffsetsRaw from "@/data/verified/ph02_residual_offsets.json";
import catalogEpochsRaw from "@/data/verified/ph03_catalog_epochs.json";
import cityInventoriesRaw from "@/data/verified/ph02_city_inventories.json";

import type {
  CatalogEpochItem,
  CityInventorySummary,
  CityProfile,
  DelhiB0RasterMeta,
  ExperimentRunSummary,
  GapRecord,
  InterferogramPreviewLayer,
  LicsarFrameRecord,
  PairNetworkEdge,
  Ph04BaselineState,
  PipelineStageRecord,
  ResidualOffsetWindow,
  StageTelemetryRow,
  SyntheticScalingRow,
  UnwrapBackendBenchmark,
} from "./types";

interface RawMetric {
  stage_name: string;
  module_id: string;
  wall_sec: number;
  cpu_sec: number;
  peak_rss_bytes: number | null;
  peak_disk_bytes: number | null;
  status: string;
}

function mapStageRows(group: string, rows: RawMetric[]): StageTelemetryRow[] {
  return rows.map((r) => ({
    phaseGroup: group,
    stageName: r.stage_name,
    moduleId: r.module_id,
    wallSec: r.wall_sec,
    cpuSec: r.cpu_sec,
    peakRssGb: (r.peak_rss_bytes ?? 0) / 1e9,
    peakDiskGb: (r.peak_disk_bytes ?? 0) / 1e9,
    status: r.status,
  }));
}

export function getPh04BaselineState(): Ph04BaselineState {
  const s1a = mapStageRows(
    "Part 1a: Orbit & Geometry Alignment (Steps 1–8)",
    stage1aRaw as RawMetric[],
  );
  const s1bc = mapStageRows(
    "Part 1b+1c: Fine Image Registration (Steps 9–13)",
    stage1bcRaw as RawMetric[],
  );
  const s2a = mapStageRows(
    "Part 2a: Observation Network & Interferograms",
    stage2aRaw as RawMetric[],
  );
  const consolidatedStages: StageTelemetryRow[] =
    ph04ConsolidatedRaw.stage_breakdown
      .filter(
        (s) =>
          s.stage_name === "filtering_unwrapping" ||
          s.stage_name === "estimate_deformation",
      )
      .map((s) => ({
        phaseGroup:
          s.stage_name === "filtering_unwrapping"
            ? "Part 2b: Phase Unwrapping (SNAPHU)"
            : "Part 3: Ground Movement Rates (MintPy)",
        stageName: s.stage_name,
        moduleId: s.module_id,
        wallSec: s.wall_sec,
        cpuSec: null, // No per-stage CPU samples in the consolidated ledger.
        peakRssGb: s.peak_rss_gb,
        peakDiskGb: s.peak_scratch_gb,
        status: s.status,
      }));

  return {
    experimentId: "B0",
    experimentName: "Standard Full-Quality Baseline (B0)",
    studyRegion: "Southwest Delhi NCR (Kapashera–Dwarka Corridor)",
    cityId: "delhi_ncr",
    track: 27,
    direction: "ascending",
    crsEpsg: 32643,
    geometry: "Along Satellite Radar Beam (Path 27 Ascending / South-to-North)",
    units: "mm/yr",
    dateWindow: ["2021-01-03", "2022-12-24"],
    epochCount: 61,
    burstCount: 122,
    pairCount: pairNetworkRaw.n_pairs,
    networkStrategy: pairNetworkRaw.strategy,
    multilookLooks: [9, 3],
    unwrapper: "snaphu",
    referenceLatLon: [28.61864281, 77.03276062],
    validationGrade: "Grade B",
    currentStage:
      "Baseline B0 Complete (Grade B B2+CGWB) · 0/9 D3 Gate · B2 r=0.975",
    snapshotProgress: {
      completedPairs: 230,
      totalPairs: 230,
      percent: 100.0,
      snapshotTimestampIst: "2026-12-15 21:05 IST",
      measuredRateSecPerPair: 57.3,
      estimatedRemainingHours: 0.0,
      sourceNote:
        "Delhi 61-date baseline (B0) finished in 7.69 hours (27,697.4 s) across 934,462 valid points (-87.26 mm/yr peak LOS, 3.824 mm/yr quiet-area noise floor, B1 literature PASS, Grade B via B2 COMET-LiCSAR r=0.9748 & CGWB — zero overlapping GNSS). Across ALL 9 tested D3 shortcuts (D3-001..007 + D3-009 FAIL locked gate; D3-008 collapsed at 0.0% mask overlap), ZERO pass. 4-point scaling (N=15..61) measured T ~ N^0.7654.",
    },
    stageMetrics: [...s1a, ...s1bc, ...s2a, ...consolidatedStages],
  };
}

export function getPipelineStages(): PipelineStageRecord[] {
  const s1aWall = (stage1aRaw as RawMetric[]).reduce(
    (acc, r) => acc + r.wall_sec,
    0,
  );
  const s1bcWall = (stage1bcRaw as RawMetric[]).reduce(
    (acc, r) => acc + r.wall_sec,
    0,
  );
  const s2aRow = (stage2aRaw as RawMetric[]).find(
    (r) => r.stage_name === "interferogram_coherence",
  );

  return [
    {
      id: "acquisition",
      order: 1,
      name: "Sentinel-1 Data Discovery & Gap Check",
      shortName: "Data Search",
      moduleId: "MOD-03",
      architectureId: "ARC-02",
      owner: "Sohan (WS-A)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Checked public satellite archives (ASF & Copernicus) for gaps across Delhi NCR, Kolkata, and Ahmedabad.",
      ph02Status:
        "2,348 ASF and 2,350 Copernicus radar records audited; zero gaps longer than 12 days in SW Delhi (2021–2022).",
      ph04Status:
        "Verified all 61 observation dates, precise satellite orbit files, calibration files, and GLO-30 elevation grid.",
      details: [
        "Uses Sentinel-1 Pass 27 (moving South-to-North) radar burst footprints 027_056011_IW2 + 027_056012_IW2.",
        "Archive size checked: 18.66 GB radar bursts + 269 MB precise satellite flight paths.",
      ],
    },
    {
      id: "staging",
      order: 2,
      name: "Radar Download & File Verification",
      shortName: "Data Staging",
      moduleId: "MOD-03",
      architectureId: "ARC-02",
      owner: "Sohan (WS-A) / Yash (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Assembled 122 small radar strips into 61 verified Sentinel-1 archive packages with SHA-256 file checks.",
      ph02Status:
        "Initial 2-date and 3-date download and verification tests passed.",
      ph04Status:
        "All 61 observation dates (1,046 files, 18.73 GB radar packages / 19.20 GB total) verified error-free.",
      measuredWallSec: 99.93,
      peakRssGb: 0.095,
      diskFootprintGb: 19.2,
      details: [
        "Download wait times are logged separately so processing speed comparisons stay fair.",
        "Verification run passed with zero missing satellite dates.",
      ],
    },
    {
      id: "coregistration",
      order: 3,
      name: "Aligning Images Over Time (ISCE2)",
      shortName: "Image Alignment",
      moduleId: "MOD-04",
      architectureId: "ARC-03",
      owner: "Sohan (WS-A)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Aligned every Sentinel-1 radar image down to a fraction of a pixel against 2021-01-03 using ISCE2 and elevation data.",
      ph02Status:
        "2-date alignment test passed in 386.46 s (median shift under 0.02 pixels).",
      ph04Status:
        "All 61 dates aligned into crisp stacked radar grids (25,389 × 2,847 px) in 3h 10.6m.",
      measuredWallSec: s1aWall + s1bcWall,
      peakRssGb: 1.183,
      diskFootprintGb: 41.78,
      details: [
        "Coarse & geometry steps took 59.1 min; fine cross-burst alignment succeeded across all 61 dates.",
        "Fine registration took 131.5 min; temporary files were safely cleaned per date after checks.",
      ],
    },
    {
      id: "interferograms",
      order: 4,
      name: "Interferogram & Coherence Generation",
      shortName: "Interferograms",
      moduleId: "MOD-05",
      architectureId: "ARC-04",
      owner: "Yash Mishra (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Built 230 SBAS image pairs and generated interferograms plus coherence quality maps for each pair.",
      ph02Status:
        "Early 2-date (6.0 s) and 3-date (3 pairs) interferogram tests passed cleanly.",
      ph04Status:
        "All 230 image pairs (60/60 dates connected, 330 check loops, 949 × 2821 px grid) finished in 12.01 min.",
      measuredWallSec: s2aRow?.wall_sec ?? 720.63,
      measuredCpuSec: s2aRow?.cpu_sec ?? 1057.55,
      peakRssGb: (s2aRow?.peak_rss_bytes ?? 847000000) / 1e9,
      diskFootprintGb: 7.39,
      details: [
        "Paired images up to 48 days apart and within 200 m difference in satellite position (-101.2 m to +170.4 m).",
        "Typical signal consistency (coherence): 0.3389 on Jan 2021 pair and 0.3542 on Dec 2022 pair.",
      ],
    },
    {
      id: "unwrapping",
      order: 5,
      name: "Phase Unwrapping (SNAPHU)",
      shortName: "Phase Unwrapping",
      moduleId: "MOD-05",
      architectureId: "ARC-05",
      owner: "Yash Mishra (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Converted repeating radar wave cycles into continuous movement surfaces across all 230 pairs.",
      ph02Status:
        "Compared SNAPHU (86.09 s), tophu ICU (2.84 s), and tophu+SNAPHU (90.43 s) on one real pair.",
      ph04Status:
        "All 230 pairs finished in 13,178.27 s (47.58% of total CPU time — our largest bottleneck).",
      measuredWallSec: 13178.27,
      peakRssGb: 3.873,
      diskFootprintGb: 52.25,
      details: [
        "Identified as nearly half of all computing cost, motivating our PH-07 speed-vs-accuracy tests.",
        "Every pair stayed connected cleanly around the locked stable comparison location.",
      ],
    },
    {
      id: "deformation",
      order: 6,
      name: "Ground Movement Rate Estimation (MintPy)",
      shortName: "Movement Rate",
      moduleId: "MOD-06",
      architectureId: "ARC-06",
      owner: "Yash Mishra (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Combined all 230 unwrapped pairs with MintPy SBAS to calculate yearly ground movement rates.",
      ph02Status:
        "Initial 2-date and 3-date MintPy GeoTIFF map exports verified on 38.71 m UTM grid.",
      ph04Status:
        "934,462 reliable points (24.32%), fastest rate -87.26 mm/yr along radar beam, median uncertainty 1.625 mm/yr.",
      measuredWallSec: 2195.3,
      peakRssGb: 4.643,
      diskFootprintGb: 10.06,
      details: [
        "Anchored to stable urban point [28.61864281, 77.03276062] with 0.986 consistency over time.",
        "Measures Line-of-Sight (LOS) motion along Pass 27 plus measurement uncertainty.",
      ],
    },
    {
      id: "evaluation",
      order: 7,
      name: "Quality Audit & Speed Tests",
      shortName: "Quality Checks",
      moduleId: "MOD-08",
      architectureId: "ARC-09",
      owner: "Saksham (WS-C) / Yash (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary:
        "Checked baseline noise over stable zones (3.824 mm/yr), verified hotspot comparison, evaluated ALL 9 D3 sweeps, and completed B2 COMET-LiCSAR cross-check (r=0.9748).",
      ph02Status:
        "Unit tests complete; checked GPS station availability and Central Ground Water Board well logs for 2021–2022.",
      ph04Status:
        "Kapashera matches Garg et al. (2022) (-83.92 mm/yr PASS) and B2 COMET-LiCSAR (r=0.9748 across 526 blocks); ALL 9 D3 shortcuts (D3-001..009) FAILED the locked quality gate.",
      details: [
        "Locked quality rules require >= 85% coverage, <= 6.69 mm/yr RMSE vs B0, >= 0.90 spatial r, and >= 0.85 hotspot F1.",
        "Complete PH-07 gate verdict: 0/8 full sweeps (D3-001..007, D3-009) + 0/1 mask-collapse early stop (D3-008) pass locked quality_gate.yaml (D3-004 F1=0.495 vs 0.85; D3-009 tophu_icu -66.9% compute but 34.0% coverage & F1=0.151).",
      ],
    },
    {
      id: "mapping",
      order: 8,
      name: "Final Maps & Other Cities (Kolkata, Ahmedabad)",
      shortName: "City Mapping",
      moduleId: "MOD-09",
      architectureId: "ARC-08",
      owner: "Yash (WS-B) / Shivani (WS-D)",
      status: "Running",
      provenance: "SNAPSHOT",
      summary:
        "Exporting shareable GeoTIFF ground movement maps, groundwater overlays, and expanding tests to Ahmedabad and Kolkata.",
      ph02Status:
        "Map export, cost-quality plot, and groundwater/NISAR overlay tools built and tested.",
      ph04Status:
        "Delhi baseline GeoTIFF + 10-well groundwater overlay (r = 0.276) exported; Ahmedabad & Kolkata data partially staged.",
      details: [
        "Ahmedabad 3-date download trace and DEM/orbit inputs ready; Kolkata elevation grid and orbits staged.",
        "Cross-city comparison report generator ready for upcoming city runs.",
      ],
    },
  ];
}

export function getPairNetworkSummary() {
  const dates = new Map(
    pairNetworkRaw.epochs.map((epoch) => [
      epoch.epoch_id,
      epoch.acquisition_date,
    ]),
  );
  const edges: PairNetworkEdge[] = pairNetworkRaw.pairs.map((pair) => ({
    ...pair,
    primary_date: dates.get(pair.primary_id) ?? pair.primary_id,
    secondary_date: dates.get(pair.secondary_id) ?? pair.secondary_id,
  }));
  const bperpVals = (
    coregManifestRaw.epochs as { perp_baseline_m: number }[]
  ).map((e) => e.perp_baseline_m);
  return {
    strategy: pairNetworkRaw.strategy,
    nEpochs: pairNetworkRaw.n_epochs,
    nPairs: pairNetworkRaw.n_pairs,
    isConnected: pairNetworkRaw.is_connected,
    matrixRank: pairNetworkRaw.matrix_rank,
    requiredRank: pairNetworkRaw.required_rank,
    triangleCount: pairNetworkRaw.triangle_count,
    maxGapDays: pairNetworkRaw.max_gap_days,
    minBperpM: Math.min(...bperpVals),
    maxBperpM: Math.max(...bperpVals),
    edges,
    epochs: coregManifestRaw.epochs as {
      epoch_id: string;
      acquisition_date: string;
      perp_baseline_m: number;
    }[],
  };
}

export function getInterferogramPreviewLayers(): {
  meta: typeof anchorPreviewMeta;
  layers: InterferogramPreviewLayer[];
} {
  return {
    meta: anchorPreviewMeta,
    layers: [
      {
        id: "wrapped",
        label: "Interferogram (Wrapped Phase)",
        units: "radians (-π to +π cycle)",
        colormapName: "twilight_shifted (repeating cycle)",
        imagePath: "/previews/int_20210103_20210115.png",
        minLabel: "-3.14 rad",
        midLabel: "0.00 rad",
        maxLabel: "+3.14 rad",
        description:
          "An image comparing two Sentinel-1 radar passes (2021-01-03 vs 2021-01-15, satellite position difference -17.41 m). Colour bands wrap around every wave cycle; sharp or repeating patterns mark surface shifts or terrain.",
        stats: `Usable pixels: ${anchorPreviewMeta.valid_pixels.toLocaleString("en-US")} of 2,677,129 · 12 days apart`,
      },
      {
        id: "coherence",
        label: "Coherence (Signal Consistency)",
        units: "0 (no match) to 1 (identical)",
        colormapName: "viridis (dark = low, yellow = high)",
        imagePath: "/previews/cor_20210103_20210115.png",
        minLabel: "0.00",
        midLabel: "0.45",
        maxLabel: "0.90",
        description:
          "Shows how consistently the radar signal returned across both observations (5 × 5 pixel window). Yellow indicates stronger consistency, purple weaker consistency. Coherence alone cannot establish displacement accuracy.",
        stats: `Typical (median) consistency: ${anchorPreviewMeta.cor_median.toFixed(3)} · Top 10%: ${anchorPreviewMeta.cor_p90.toFixed(3)}`,
      },
      {
        id: "unwrapped",
        label: "Unwrapped Phase (Continuous)",
        units: "radians (continuous scale)",
        colormapName: "RdBu_r (blue vs red shift)",
        imagePath: "/previews/unw_20210103_20210115.png",
        minLabel: `-${anchorPreviewMeta.unw_sym_range_rad.toFixed(2)} rad`,
        midLabel: "0.00 rad",
        maxLabel: `+${anchorPreviewMeta.unw_sym_range_rad.toFixed(2)} rad`,
        description:
          "Result of Phase Unwrapping via SNAPHU: removes the artificial wave-cycle jumps so smooth colour differences can go into MintPy to separate atmospheric effects from real ground movement.",
        stats: `Typical range (P2–P98): ${anchorPreviewMeta.unw_p02_rad.toFixed(2)} to +${anchorPreviewMeta.unw_p98_rad.toFixed(2)} rad`,
      },
    ],
  };
}

export function getUnwrapBenchmarks(): {
  realPair: UnwrapBackendBenchmark[];
  syntheticScaling: SyntheticScalingRow[];
} {
  const realMap = new Map(mod05Comparison.map((r) => [r.variant, r]));
  const handoffRuns = new Map(realPairHandoff.runs.map((r) => [r.variant, r]));

  const cmpIcu =
    realPairHandoff.comparisons["tophu_icu_vs_snaphu_phase_coh>=0.4"];
  const cmpIcuUtm =
    realPairHandoff.comparisons["tophu_icu_vs_snaphu_utm_velocity"];
  const cmpSnap =
    realPairHandoff.comparisons["tophu_snaphu_vs_snaphu_phase_coh>=0.4"];
  const cmpSnapUtm =
    realPairHandoff.comparisons["tophu_snaphu_vs_snaphu_utm_velocity"];

  const snaphuMod05 = realMap.get("snaphu")!;
  const snaphuHand = handoffRuns.get("snaphu")!;
  const icuMod05 = realMap.get("tophu_icu")!;
  const icuHand = handoffRuns.get("tophu_icu")!;
  const tsnapMod05 = realMap.get("tophu_snaphu")!;
  const tsnapHand = handoffRuns.get("tophu_snaphu")!;

  const realPair: UnwrapBackendBenchmark[] = [
    {
      variant: "snaphu",
      label: "SNAPHU v2.0.7 (B0 Reference)",
      license: "Stanford Non-Commercial / Eval Clause",
      wallSecReal: snaphuMod05.total_wall_sec,
      unwrapSecReal: snaphuHand.stages[1].wall_sec,
      cpuSecReal: snaphuHand.stages[1].cpu_sec,
      peakRssMbReal: snaphuHand.stages[1].peak_rss_mb,
      validPixelsReal: snaphuMod05.valid_unw_pixels,
      validUtmPixels: snaphuHand.summary.valid_pixel_count,
      medianCoh: snaphuMod05.cor_median,
      unwMinRad: snaphuMod05.unw_min_rad,
      unwMaxRad: snaphuMod05.unw_max_rad,
      withinPiPctVsSnaphu: 100.0,
      rmseRadVsSnaphu: 0.0,
      pearsonRPhaseVsSnaphu: 1.0,
      pearsonRUtmVsSnaphu: 1.0,
      notes:
        "Standard reference method (SNAPHU); accurate and currently used across all 230 baseline pairs, though slowest.",
    },
    {
      variant: "tophu_icu",
      label: "tophu 0.2.1 (Fast ICU)",
      license: "BSD-3-Clause / Apache-2.0 (Open Commercial-Friendly)",
      wallSecReal: icuMod05.total_wall_sec,
      unwrapSecReal: icuHand.stages[1].wall_sec,
      cpuSecReal: icuHand.stages[1].cpu_sec,
      peakRssMbReal: icuHand.stages[1].peak_rss_mb,
      validPixelsReal: icuMod05.valid_unw_pixels,
      validUtmPixels: icuHand.summary.valid_pixel_count,
      medianCoh: icuMod05.cor_median,
      unwMinRad: icuMod05.unw_min_rad,
      unwMaxRad: icuMod05.unw_max_rad,
      withinPiPctVsSnaphu: cmpIcu.within_pi_pct,
      rmseRadVsSnaphu: cmpIcu.rmse_rad,
      pearsonRPhaseVsSnaphu: cmpIcu.pearson_r,
      pearsonRUtmVsSnaphu: cmpIcuUtm.pearson_r,
      notes:
        "30.3x faster than SNAPHU (2.84 s vs 86.09 s) on real pair 2021-01-03 vs 2021-01-15 with 99.68% map match.",
    },
    {
      variant: "tophu_snaphu",
      label: "tophu 0.2.1 + SNAPHU (Multi-Scale)",
      license: "tophu Apache-2.0 + snaphu-py",
      wallSecReal: tsnapMod05.total_wall_sec,
      unwrapSecReal: tsnapHand.stages[1].wall_sec,
      cpuSecReal: tsnapHand.stages[1].cpu_sec,
      peakRssMbReal: tsnapHand.stages[1].peak_rss_mb,
      validPixelsReal: tsnapMod05.valid_unw_pixels,
      validUtmPixels: tsnapHand.summary.valid_pixel_count,
      medianCoh: tsnapMod05.cor_median,
      unwMinRad: tsnapMod05.unw_min_rad,
      unwMaxRad: tsnapMod05.unw_max_rad,
      withinPiPctVsSnaphu: cmpSnap.within_pi_pct,
      rmseRadVsSnaphu: cmpSnap.rmse_rad,
      pearsonRPhaseVsSnaphu: cmpSnap.pearson_r,
      pearsonRUtmVsSnaphu: cmpSnapUtm.pearson_r,
      notes:
        "Closest visual match to standard SNAPHU (r = 0.9999), but uses more laptop RAM (2,261 MB).",
    },
  ];

  const syntheticScaling: SyntheticScalingRow[] = (
    unwrapBenchmarkRaw.results as {
      grid_size: string;
      pixels: number;
      backend: string;
      wall_sec: number;
      cpu_sec: number;
      peak_rss_mb: number;
      rmse_rad: number;
    }[]
  ).map((b) => ({
    gridSize: b.grid_size,
    pixels: b.pixels,
    backend: b.backend,
    wallSec: b.wall_sec,
    cpuSec: b.cpu_sec,
    peakRssMb: b.peak_rss_mb,
    rmseRad: b.rmse_rad,
  }));

  return { realPair, syntheticScaling };
}

export function getExperimentRuns(): ExperimentRunSummary[] {
  return [
    {
      id: "ph02-2epoch-snaphu",
      name: "Early Check: 2 Dates with SNAPHU",
      scope: "PH-02 Validation",
      cityId: "delhi_ncr",
      epochs: 2,
      pairs: 1,
      unwrapper: "snaphu",
      multilookLooks: "9 x 3",
      cacheState: "cold",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: 492.9,
      unwrapWallSec: 86.09,
      peakRssGb: 1.521,
      validUtmPixels: 1352924,
      qualityNote:
        "Single 12-day pair baseline test (proves processing chain works; too short for multi-year rate).",
      citationOrRef: "PH-02 Real Pair Handoff · PR #19",
    },
    {
      id: "ph02-2epoch-tophu-icu",
      name: "Early Benchmark (1 Pair Only): tophu ICU",
      scope: "PH-02 Validation",
      cityId: "delhi_ncr",
      epochs: 2,
      pairs: 1,
      unwrapper: "tophu (icu)",
      multilookLooks: "9 x 3",
      cacheState: "warm",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: 24.71,
      unwrapWallSec: 2.84,
      peakRssGb: 1.458,
      validUtmPixels: 1380469,
      qualityNote:
        "Single-pair unwrapper benchmark only (30.3x faster on 1 pair; D3-009 later failed the 230-pair quality gate).",
      citationOrRef: "PH-02 Benchmark Evidence (real_pair_handoff.json)",
    },
    {
      id: "ph02-2epoch-tophu-snaphu",
      name: "Early Benchmark (1 Pair Only): tophu + SNAPHU",
      scope: "PH-02 Validation",
      cityId: "delhi_ncr",
      epochs: 2,
      pairs: 1,
      unwrapper: "tophu (snaphu)",
      multilookLooks: "9 x 3",
      cacheState: "warm",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: 113.73,
      unwrapWallSec: 90.43,
      peakRssGb: 2.261,
      validUtmPixels: 1380469,
      qualityNote:
        "Single-pair benchmark only (99.99% pixels within half-cycle of SNAPHU, r = 0.9999; 2.26 GB peak RAM).",
      citationOrRef: "PH-02 Benchmark Evidence (real_pair_handoff.json)",
    },
    {
      id: "ph03-3epoch-b0",
      name: "Early End-to-End Check: 3 Dates (Full MintPy)",
      scope: "PH-02 Validation",
      cityId: "delhi_ncr",
      epochs: 3,
      pairs: 3,
      unwrapper: "snaphu",
      multilookLooks: "9 x 3",
      cacheState: "cold",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: 1194.07,
      unwrapWallSec: 353.0,
      peakRssGb: null,
      validUtmPixels: null,
      qualityNote:
        "Confirmed ISCE2 -> MintPy connection and GeoTIFF map export work cleanly.",
      citationOrRef: "PR #21 · Issue #1 Log",
    },
    {
      id: "ph03-3epoch-exp001",
      name: "Early Coarser-Grid Check: 3 Dates (18x6 looks)",
      scope: "PH-02 Validation",
      cityId: "delhi_ncr",
      epochs: 3,
      pairs: 3,
      unwrapper: "snaphu",
      multilookLooks: "18 x 6",
      cacheState: "warm",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: null,
      unwrapWallSec: 57.0,
      peakRssGb: null,
      validUtmPixels: null,
      qualityNote:
        "3-pair warm-cache sanity check only; full 61-date 18x6 sweep (D3-003) later FAILED the locked quality gate.",
      citationOrRef: "PR #21 · Issue #1 Log",
    },
    {
      id: "ph04-61epoch-b0",
      name: "Full Delhi NCR Baseline B0 (61 Dates · Reference Standard)",
      scope: "PH-04 Completed Baseline",
      cityId: "delhi_ncr",
      epochs: 61,
      pairs: 230,
      unwrapper: "snaphu",
      multilookLooks: "9 x 3",
      cacheState: "cold",
      status: "Completed",
      provenance: "VERIFIED",
      totalComputeWallSec: ph04ConsolidatedRaw.ledger.compute_wall_sec,
      unwrapWallSec: 13178.27,
      peakRssGb: ph04ConsolidatedRaw.ledger.peak_rss_gb,
      validUtmPixels: 934462,
      gateVerdict: "BASELINE",
      rmseMmYr: 0.0,
      hotspotF1: 1.0,
      qualityNote:
        "Reference baseline complete (7.69 h cold / 4.52 h post-coreg, 86.88 GB peak scratch, peak -87.26 mm/yr LOS, 3.824 mm/yr noise floor, B1 literature PASS, B2 COMET-LiCSAR r=0.9748, Grade B multi-proxy).",
      citationOrRef: "PH-04–PH-08 Baseline & B2 Summary",
    },
    ...ph07GateVerdictRaw.runs
      .filter((r) => r.experiment_id !== "B0")
      .map((r) => ({
        id: `ph07-${r.experiment_id.toLowerCase()}`,
        name: `Gate FAIL · ${r.experiment_id} (${Object.entries(
          r.varied_parameters,
        )
          .map(([k, v]) => `${k}=${Array.isArray(v) ? JSON.stringify(v) : v}`)
          .join(", ")})`,
        scope: "PH-07 D3 Sweep" as const,
        cityId: r.city_id,
        epochs: 61,
        pairs:
          r.experiment_id === "D3-001"
            ? 117
            : r.experiment_id === "D3-002"
              ? 174
              : r.experiment_id === "D3-005"
                ? 176
                : r.experiment_id === "D3-006"
                  ? 0
                  : 230,
        unwrapper:
          r.experiment_id === "D3-009"
            ? "tophu (icu) + goldstein 0.5"
            : String(
                (r.varied_parameters as Record<string, unknown>).unwrapper ??
                  "snaphu",
              ),
        multilookLooks: Array.isArray(r.varied_parameters.multilook_looks)
          ? r.varied_parameters.multilook_looks.join(" x ")
          : "9 x 3",
        cacheState: "warm" as const,
        status: "Failed" as const,
        provenance: "VERIFIED" as const,
        totalComputeWallSec: r.computational_cost.compute_wall_sec,
        unwrapWallSec:
          (
            r.computational_cost.stage_wall_sec as
              Record<string, number> | undefined
          )?.filtering_unwrapping ?? null,
        peakRssGb: r.computational_cost.peak_rss_gb,
        validUtmPixels: null,
        gateVerdict: r.gate_verdict as "PASS" | "FAIL",
        rmseMmYr: r.output_quality_vs_b0.rmse_mmyr,
        hotspotF1: r.output_quality_vs_b0.hotspot_f1,
        qualityNote:
          r.experiment_id === "D3-007"
            ? `GATE FAIL (run_completed, +71.3% SLOWER than B0): ${ph07D3007Raw.error_summary}`
            : r.status === "FAILED"
              ? `GATE FAIL: Topology/mask check failed (${r.failed_rules.join(", ") || "maskConnComp"}).`
              : `GATE FAIL (${r.failed_rules.join(", ")}): Coverage=${r.output_quality_vs_b0.valid_pixel_retention_pct?.toFixed(1) ?? "N/A"}%, RMSE=${r.output_quality_vs_b0.rmse_mmyr?.toFixed(2) ?? "N/A"} mm/yr, r=${r.output_quality_vs_b0.spatial_corr_block_pearson?.toFixed(3) ?? "N/A"}, hotspot F1=${r.output_quality_vs_b0.hotspot_f1?.toFixed(3) ?? "N/A"} (requires >=0.85).`,
        citationOrRef: "PH-07 Locked Gate Evaluation (docs/evidence/ph07)",
      })),
    ...ph07ScalingRaw.points
      .filter(
        (p) =>
          p.label === "B0-N15" || p.label === "B0-N30" || p.label === "B0-N45",
      )
      .map((p) => ({
        id: `ph07-${p.label.toLowerCase()}`,
        name: `Scaling Evidence (Not Optimisation) · ${p.label} (${p.n_epochs} Dates / ${p.n_pairs} Pairs)`,
        scope: "PH-07 Scaling Curve" as const,
        cityId: "delhi_ncr",
        epochs: p.n_epochs,
        pairs: p.n_pairs,
        unwrapper: "snaphu (4 workers)",
        multilookLooks: "9 x 3",
        cacheState: "warm" as const,
        status: "Completed" as const,
        provenance: "VERIFIED" as const,
        totalComputeWallSec: p.compute_wall_sec,
        unwrapWallSec: null,
        peakRssGb: p.peak_rss_gb,
        validUtmPixels: null,
        gateVerdict: "SCALING" as const,
        rmseMmYr: null,
        hotspotF1: null,
        qualityNote: `Baseline B0 subset used strictly to measure runtime growth across stack length (CPU ${(p.compute_cpu_sec / 3600).toFixed(2)}h, peak scratch ${p.peak_scratch_gb.toFixed(2)} GB; 4-pt fit T ~ N^${ph07ScalingRaw.scaling_fit.postcoreg_power_law_vs_epochs.exponent}). Not an optimisation.`,
        citationOrRef: "PH-07 4-Point Scaling Study (compile_ph07_scaling.py)",
      })),
    {
      id: "ph07-d3-008",
      name: "Early Collapse FAIL · D3-008 (pre_unwrap_coherence_min=0.45)",
      scope: "PH-07 D3 Sweep",
      cityId: "delhi_ncr",
      epochs: 61,
      pairs: 230,
      unwrapper: "snaphu",
      multilookLooks: "9 x 3",
      cacheState: "warm",
      status: "Failed",
      provenance: "VERIFIED",
      totalComputeWallSec: null,
      unwrapWallSec: null,
      peakRssGb: null,
      validUtmPixels: 0,
      gateVerdict: "FAIL",
      rmseMmYr: null,
      hotspotF1: null,
      qualityNote:
        "MASK COLLAPSE FAIL: 24/230 .conncomp rasters inspected; connected-component intersection hit 0.0% (0 px) across just the first 10 pairs, proving deterministic MintPy reference_point failure before wasting compute.",
      citationOrRef: "docs/evidence/ph07/d3_008_collapse_evidence.json",
    },
  ];
}

export function getDelhiB0RasterMeta(): DelhiB0RasterMeta {
  return delhiB0RasterMetaRaw as DelhiB0RasterMeta;
}

export function getCityProfiles(): CityProfile[] {
  const profiles: CityProfile[] = [
    {
      cityId: "delhi_ncr",
      name: "Delhi NCR (SW Corridor)",
      role: "Primary Pilot City (Completed 61-Date Baseline)",
      aoiBounds: [77.0, 28.48, 77.13, 28.62],
      centerLatLon: [28.54, 77.08],
      zoom: 10.6,
      utmEpsg: 32643,
      trackLabel: "Pass 27 (Ascending) · Swath IW2",
      status:
        "61-date B0 baseline complete: 934,462 valid pixels, peak -87.26 mm/yr LOS (median fit uncertainty 1.625 mm/yr, stable noise floor 3.824 mm/yr, COMET-LiCSAR B2 r=0.9748 across 526 blocks, Validation Grade B multi-proxy — zero overlapping GNSS).",
      publishedLiterature: {
        citation: "Garg et al. (2022), Nature Scientific Reports",
        reportedRate:
          "Kapashera > 11–17 cm/yr along radar beam; Dwarka ground rebound (2014–2020 study)",
        zones: [
          {
            name: "Stable Comparison Location (DEC-19)",
            lat: 28.61864281,
            lon: 77.03276062,
            expectedSign: "Stable reference (~ -0.24 mm/yr)",
            note: "Stable urban building point connected across all 230 pairs (98.6% consistency over time) used as zero-movement baseline.",
          },
          {
            name: "Northern Verification Check Point",
            lat: 28.61920226,
            lon: 77.04341922,
            expectedSign: "Stable nearby check",
            note: "Confirming nearby point 0.95 km east inside stable northern ground zone (noise under 3.824 mm/yr).",
          },
          {
            name: "Kapashera / Udyog Vihar Sinking Zone",
            lat: 28.49390389,
            lon: 77.07952709,
            expectedSign: "Negative (ground moving away / sinking)",
            note: "Published fast-sinking zone (>11–17 cm/yr in 2014–2020 study); strong urban radar reflectivity.",
          },
          {
            name: "DELH GPS Survey Station (No 2021–2022 Overlap)",
            lat: 28.5806,
            lon: 77.0905,
            expectedSign:
              "No overlap in 2021–2022 (Grade B via B2 LiCSAR + CGWB only; zero 2021–2022 GNSS)",
            note: "Public GPS station data only covers Sept 2023–Sept 2025, so it cannot directly verify 2021–2022 satellite numbers.",
          },
        ],
      },
    },
    {
      cityId: "kolkata",
      name: "Kolkata Metropolitan",
      role: "Upcoming Transfer City (Humid River Delta)",
      aoiBounds: targets.kolkata.aoi_bounds as CityProfile["aoiBounds"],
      centerLatLon: [22.55, 88.375],
      zoom: 11.4,
      utmEpsg: 32645,
      trackLabel: "Pass 12 (South-to-North) · Swath IW2",
      status:
        "Input prep verified (DEM, 61 orbits, CGWB); external COMET-LiCSAR 012A B2 check finished (94 pairs, 20,039 px, tcoh 0.999); no verified Kolkata native B0 release.",
      publishedLiterature: {
        citation: "Thakur et al. (2026), ISPRS Annals XI-3-2026",
        reportedRate:
          "Average -2.8 to -5.5 mm/yr along radar beam across ~196 sq km (2017–2023)",
        zones: [
          {
            name: "Central-East Kolkata Study Zone",
            lat: 22.55,
            lon: 88.375,
            expectedSign:
              "Negative along radar beam (sinking test over delta vegetation)",
            note: "Scheduled next (PH-08) to test how well C-band radar keeps signal consistency in humid greenery.",
          },
        ],
      },
    },
    {
      cityId: "ahmedabad",
      name: "Ahmedabad Basin",
      role: "Upcoming Transfer City (Semi-Arid Basin)",
      aoiBounds: targets.ahmedabad.aoi_bounds as CityProfile["aoiBounds"],
      centerLatLon: [23.025, 72.575],
      zoom: 11.4,
      utmEpsg: 32643,
      trackLabel: "Pass 34 (North-to-South) · Swath IW3",
      status:
        "Config-only 3-epoch Track 34 IW3 screening PASS (2,001,228 valid px, median coh 0.9383, AMD-REF-01 tcoh 0.9941 locked in configs/cities/ahmedabad.yaml); no verified Ahmedabad native B0 release.",
      publishedLiterature: {
        citation: "Pandit et al. (2025), ISPRS Annals X-G-2025",
        reportedRate:
          "-15 to -35 mm/yr along radar beam in SW/SE areas (Apr 2020–Dec 2023)",
        zones: [
          {
            name: "SW/SE Ahmedabad Alluvial Basin Zone",
            lat: 22.99,
            lon: 72.56,
            expectedSign: "Negative along radar beam (sinking)",
            note: "Scheduled next (PH-08); uses north-to-south descending satellite pass (Track 34).",
          },
        ],
      },
    },
  ];
  return profiles.map((p) => {
    const release = additions[p.cityId];
    if (!release) return p;
    const { meta } = release,
      [w, s, e, n] = meta.wgs84_bounds;
    return {
      ...p,
      role: "Released Sentinel-1 B0",
      status: meta.validation_disclaimer,
      trackLabel: meta.geometry,
      utmEpsg: meta.source_crs_epsg,
      centerLatLon: [(n + s) / 2, (e + w) / 2],
    };
  });
}

export function getResidualOffsets(): ResidualOffsetWindow[] {
  return residualOffsetsRaw as ResidualOffsetWindow[];
}

export function getAnchorWgs84Overlay() {
  return {
    pairId: anchorPreviewMeta.pair_id,
    bounds: anchorPreviewMeta.wgs84_bounds as [number, number, number, number],
    coordinatesQuad: anchorPreviewMeta.wgs84_coordinates_quad as [
      [number, number],
      [number, number],
      [number, number],
      [number, number],
    ],
    coherenceImageUrl: "/previews/cor_20210103_20210115_wgs84.png",
    validMaskImageUrl: "/previews/valid_mask_20210103_20210115_wgs84.png",
    medianCoh: anchorPreviewMeta.cor_median,
    validPixels: anchorPreviewMeta.valid_pixels,
  };
}

export function getCatalogueData() {
  return {
    epochs: catalogEpochsRaw as CatalogEpochItem[],
    cityInventories: cityInventoriesRaw.summary as CityInventorySummary[],
    gaps: cityInventoriesRaw.gaps as GapRecord[],
    licsarFrames: cityInventoriesRaw.licsar_frames as LicsarFrameRecord[],
    burstSamples: cityInventoriesRaw.burst_samples as {
      city: string;
      provider: string;
      direction: string;
      track: number;
      day: string;
      burst_id: string;
      catalog_id: string;
      parent_scene: string;
      full_aoi: boolean;
    }[],
  };
}
