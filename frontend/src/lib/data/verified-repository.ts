import stage1aRaw from "@/data/verified/ph04_stage1a_metrics.json";
import stage1bcRaw from "@/data/verified/ph04_stage1bc_metrics.json";
import stage2aRaw from "@/data/verified/ph04_stage2a_metrics.json";
import ph04ConsolidatedRaw from "@/data/verified/ph04_consolidated_summary.json";
import ph07GateVerdictRaw from "@/data/verified/ph07_gate_verdict_snapshot.json";
import ph07ScalingRaw from "@/data/verified/ph07_scaling_snapshot.json";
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
  const s1a = mapStageRows("Stage 1a (run_01-08)", stage1aRaw as RawMetric[]);
  const s1bc = mapStageRows("Stage 1b+1c (run_09-13)", stage1bcRaw as RawMetric[]);
  const s2a = mapStageRows("Stage 2a (Network + IFG)", stage2aRaw as RawMetric[]);
  const consolidatedStages: StageTelemetryRow[] = ph04ConsolidatedRaw.stage_breakdown
    .filter((s) => s.stage_name === "filtering_unwrapping" || s.stage_name === "estimate_deformation")
    .map((s) => ({
      phaseGroup:
        s.stage_name === "filtering_unwrapping" ? "Stage 2b (SNAPHU)" : "Stage 3 (MintPy LOS)",
      stageName: s.stage_name,
      moduleId: s.module_id,
      wallSec: s.wall_sec,
      cpuSec: s.wall_sec,
      peakRssGb: s.peak_rss_gb,
      peakDiskGb: s.peak_scratch_gb,
      status: s.status,
    }));

  return {
    experimentId: "B0",
    experimentName: "B0 Conventional Dense SBAS Baseline",
    studyRegion: "Southwest Delhi Corridor (Kapashera-Dwarka)",
    cityId: "delhi_ncr",
    track: 27,
    direction: "ascending",
    crsEpsg: 32643,
    geometry: "LOS (Single-Track Ascending Relative Orbit 27)",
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
    currentStage: "PH-04..06 Complete · PH-07 (6/8 D3 + N15/30 Scaling)",
    snapshotProgress: {
      completedPairs: 230,
      totalPairs: 230,
      percent: 100.0,
      snapshotTimestampIst: "2026-12-13 01:15 IST",
      measuredRateSecPerPair: 57.3,
      estimatedRemainingHours: 0.0,
      sourceNote:
        "PH-04 B0 completed (27,697.4 s compute, 934,462 valid px, peak -87.26 mm/yr LOS, B1 PASS, sigma_stable 3.824 mm/yr). PH-07 D3-001..006 evaluated and B0-N15/N30 scaling complete (T ~ N^0.7639).",
    },
    stageMetrics: [...s1a, ...s1bc, ...s2a, ...consolidatedStages],
  };
}

export function getPipelineStages(): PipelineStageRecord[] {
  const s1aWall = (stage1aRaw as RawMetric[]).reduce((acc, r) => acc + r.wall_sec, 0);
  const s1bcWall = (stage1bcRaw as RawMetric[]).reduce((acc, r) => acc + r.wall_sec, 0);
  const s2aRow = (stage2aRaw as RawMetric[]).find((r) => r.stage_name === "interferogram_coherence");

  return [
    {
      id: "acquisition",
      order: 1,
      name: "Sentinel-1 Acquisition & Gap Audit",
      shortName: "Acquisition",
      moduleId: "MOD-03",
      architectureId: "ARC-02",
      owner: "Sohan (WS-A)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "ASF & CDSE burst catalog audit across Delhi NCR, Kolkata, and Ahmedabad.",
      ph02Status: "2,348 ASF & 2,350 CDSE burst records audited; 0 gaps >12 d in SW Delhi 2021-2022.",
      ph04Status: "61 epochs, 61 AUX_POEORB orbits, S1A_AUX_CAL, and WGS84 GLO-30 DEM verified.",
      details: [
        "Track 27 ascending IW2 VV bursts: 027_056011_IW2 + 027_056012_IW2.",
        "Catalog bytes: 18.66 GB burst data + 269 MB precise orbits.",
      ],
    },
    {
      id: "staging",
      order: 2,
      name: "Burst Staging & Checksum Verification",
      shortName: "Burst Staging",
      moduleId: "MOD-03",
      architectureId: "ARC-02",
      owner: "Sohan (WS-A) / Yash (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "Repackaged 122 atomic bursts into 61 SHA-256 verified SAFE archives.",
      ph02Status: "2-epoch and 3-epoch SAFE staging verified cleanly.",
      ph04Status: "61/61 epochs (1,046 member files, 18.73 GB SAFEs, 19.20 GB total) staged & SHA-256 checked.",
      measuredWallSec: 99.93,
      peakRssGb: 0.095,
      diskFootprintGb: 19.2,
      details: [
        "Download wall-clock cleanly separated from compute time.",
        "Checkpoint attempt 2ff8f569f4194c998bc344ef9faccef0 passed with zero gaps.",
      ],
    },
    {
      id: "coregistration",
      order: 3,
      name: "TOPS Coregistration (ISCE2 topsStack)",
      shortName: "Coregistration",
      moduleId: "MOD-04",
      architectureId: "ARC-03",
      owner: "Sohan (WS-A)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "Sub-pixel back-geocoding & cross-burst NESD alignment onto 2021-01-03 reference.",
      ph02Status: "2-epoch coreg verified (386.46 s, median residual +0.004 px az / -0.016 px rg).",
      ph04Status: "All 61/61 merged SLCs (25,389 x 2,847) validated in 3h 10.6m; intermediates safely pruned.",
      measuredWallSec: s1aWall + s1bcWall,
      peakRssGb: 1.183,
      diskFootprintGb: 41.78,
      details: [
        "Stage 1a (run_01-08): 59.1 min; finite NESD shifts across all 61 epochs.",
        "Stage 1b+1c (run_09-13): 131.5 min; coreg_secondarys pruned per date after merge validation.",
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
      summary: "Connected dense_sbas pair network + line-streamed 9x3 interferograms & coherence.",
      ph02Status: "2-epoch (6.0 s) and 3-epoch (3 pairs) verified cleanly.",
      ph04Status: "All 230/230 pairs (rank 60/60, 330 closure loops, 949 x 2821 px) generated in 12.01 min.",
      measuredWallSec: s2aRow?.wall_sec ?? 720.63,
      measuredCpuSec: s2aRow?.cpu_sec ?? 1057.55,
      peakRssGb: (s2aRow?.peak_rss_bytes ?? 847000000) / 1e9,
      diskFootprintGb: 7.39,
      details: [
        "max_temporal_days=48, max_perp_baseline_m=200.0 (Bperp range -101.2 to +170.4 m).",
        "Median coherence sampled 0.3389 (2021-01-03_2021-01-15) and 0.3542 (2022-12-12_2022-12-24).",
      ],
    },
    {
      id: "unwrapping",
      order: 5,
      name: "2D Phase Unwrapping (SNAPHU v2.0.7)",
      shortName: "Unwrapping",
      moduleId: "MOD-05",
      architectureId: "ARC-05",
      owner: "Yash Mishra (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "Resolved 2pi phase ambiguities across all 230 SBAS interferograms on CPU.",
      ph02Status: "Benchmarked SNAPHU (86.09 s) vs tophu ICU (2.84 s) vs tophu+SNAPHU (90.43 s) on 2-epoch pair.",
      ph04Status: "All 230/230 pairs completed in 13,178.27 s (47.58% of B0 compute — dominant bottleneck).",
      measuredWallSec: 13178.27,
      peakRssGb: 3.873,
      diskFootprintGb: 52.25,
      details: [
        "Confirmed dominant bottleneck in PH-06 (47.58% wall share), triggering Path A (D3) sweeps.",
        "Verified connected-component topology across 230/230 pairs after DEC-19 ref shift.",
      ],
    },
    {
      id: "deformation",
      order: 6,
      name: "Time-Series Inversion & Velocity (MintPy)",
      shortName: "Deformation",
      moduleId: "MOD-06",
      architectureId: "ARC-06",
      owner: "Yash Mishra (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "Weighted SBAS inversion, temporal coherence >= 0.70 masking & EPSG:32643 LOS velocity.",
      ph02Status: "2-epoch & 3-epoch MintPy 1.6.4 UTM GeoTIFF export verified (38.71 m grid).",
      ph04Status: "934,462 valid pixels (24.32%), peak -87.26 mm/yr LOS, median uncertainty 1.625 mm/yr.",
      measuredWallSec: 2195.3,
      peakRssGb: 4.643,
      diskFootprintGb: 10.06,
      details: [
        "Anchored to DEC-19 connected scatterer [28.61864281, 77.03276062] (tcoh = 0.986).",
        "Outputs single-track ascending Path 27 LOS mm/yr + formal slope uncertainty.",
      ],
    },
    {
      id: "evaluation",
      order: 7,
      name: "Baseline Audit, Gate Lock & D3 Sweeps",
      shortName: "Evaluation",
      moduleId: "MOD-08",
      architectureId: "ARC-09",
      owner: "Saksham (WS-C) / Yash (WS-B)",
      status: "Completed",
      provenance: "VERIFIED",
      summary: "PH-05 B1 hotspot sanity (PASS), sigma_stable = 3.824 mm/yr, and locked DEC-12 quality gate.",
      ph02Status: "MOD-08 unit suite implemented; DELH GNSS gap audit + CGWB 2021-2022 audit complete.",
      ph04Status: "PH-05/06 complete: Garg et al. (2022) peak -83.92 mm/yr PASS; DEC-12 gate thresholds locked.",
      details: [
        "quality_gate.yaml locked: coverage >= 85%, RMSE <= 6.69 mm/yr, |bias| <= 2.29, r >= 0.90, F1 >= 0.85, sigma_stable <= 5.74.",
        "PH-07 D3 sweeps active: 5/8 evaluated (D3-001..004, D3-006); D3-005 SNAPHU running (49/176).",
      ],
    },
    {
      id: "mapping",
      order: 8,
      name: "Cartographic Export & Multi-City Transfer",
      shortName: "Mapping",
      moduleId: "MOD-09",
      architectureId: "ARC-08",
      owner: "Yash (WS-B) / Shivani (WS-D)",
      status: "Running",
      provenance: "SNAPSHOT",
      summary: "Masked UTM GeoTIFF bundles, X2 CGWB overlays, Pareto figures & PH-08 city transfer.",
      ph02Status: "MOD-09 GeoTIFF + Pareto + X1/X2 overlay CLIs implemented and tested (PR #43–#49).",
      ph04Status: "Delhi NCR B0 GeoTIFF + X2 CGWB (10 wells, r=0.276) INT-2 PASSED; Ahmedabad & Kolkata staged/queued.",
      details: [
        "DEC-20 PH-08 handover accepted; Ahmedabad 3-epoch ASF split_staging trace archived (PR #48).",
        "Cross-city transfer compiler scripts/compile_ph08_transfer.py merged cleanly (PR #49).",
      ],
    },
  ];
}

export function getPairNetworkSummary() {
  const edges = pairNetworkRaw.pairs as PairNetworkEdge[];
  const bperpVals = (coregManifestRaw.epochs as { perp_baseline_m: number }[]).map(
    (e) => e.perp_baseline_m
  );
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
        label: "Wrapped Differential Phase",
        units: "radians [-pi, pi]",
        colormapName: "twilight_shifted (cyclic)",
        imagePath: "/previews/int_20210103_20210115.png",
        minLabel: "-3.14 rad",
        midLabel: "0.00 rad",
        maxLabel: "+3.14 rad",
        description:
          "9x3 multilooked wrapped interferometric phase between 2021-01-03 and 2021-01-15 (Bperp = -17.41 m, Goldstein alpha = 0.0).",
        stats: `Valid px: ${anchorPreviewMeta.valid_pixels.toLocaleString("en-US")} / 2,677,129 · 12-day baseline`,
      },
      {
        id: "coherence",
        label: "Spatial Coherence (gamma)",
        units: "dimensionless [0, 1]",
        colormapName: "viridis (perceptual sequential)",
        imagePath: "/previews/cor_20210103_20210115.png",
        minLabel: "0.00",
        midLabel: "0.45",
        maxLabel: "0.90",
        description:
          "5x5 boxcar spatial coherence quantifying phase stability; bright urban SW Delhi blocks contrast with vegetated/agricultural fringe.",
        stats: `Median coherence: ${anchorPreviewMeta.cor_median.toFixed(3)} · P90: ${anchorPreviewMeta.cor_p90.toFixed(3)}`,
      },
      {
        id: "unwrapped",
        label: "Unwrapped Phase (SNAPHU v2.0.7)",
        units: "radians (symmetric P2-P98 clip)",
        colormapName: "RdBu_r (diverging)",
        imagePath: "/previews/unw_20210103_20210115.png",
        minLabel: `-${anchorPreviewMeta.unw_sym_range_rad.toFixed(2)} rad`,
        midLabel: "0.00 rad",
        maxLabel: `+${anchorPreviewMeta.unw_sym_range_rad.toFixed(2)} rad`,
        description:
          "Continuous unwrapped phase solved by SNAPHU MCF smooth-cost before multi-epoch atmospheric screening and MintPy inversion.",
        stats: `P2–P98 span: ${anchorPreviewMeta.unw_p02_rad.toFixed(2)} to +${anchorPreviewMeta.unw_p98_rad.toFixed(2)} rad`,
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

  const cmpIcu = realPairHandoff.comparisons["tophu_icu_vs_snaphu_phase_coh>=0.4"];
  const cmpIcuUtm = realPairHandoff.comparisons["tophu_icu_vs_snaphu_utm_velocity"];
  const cmpSnap = realPairHandoff.comparisons["tophu_snaphu_vs_snaphu_phase_coh>=0.4"];
  const cmpSnapUtm = realPairHandoff.comparisons["tophu_snaphu_vs_snaphu_utm_velocity"];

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
      notes: "Baseline B0 standard MCF unwrapper; used in active 230-pair PH-04 processing.",
    },
    {
      variant: "tophu_icu",
      label: "tophu 0.2.1 (ICUUnwrap)",
      license: "BSD-3-Clause / Apache-2.0 (Permissive)",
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
      notes: "30.3x faster unwrap vs SNAPHU (2.84 s vs 86.09 s) on real 2021-01-03_2021-01-15 pair.",
    },
    {
      variant: "tophu_snaphu",
      label: "tophu 0.2.1 + SNAPHU Multiscale",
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
      notes: "Highest phase fidelity (r = 0.9999) with higher multi-tile peak RSS (2261 MB).",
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
      name: "PH-02 Real 2-Epoch Handoff (SNAPHU)",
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
      qualityNote: "Reference 12-day baseline check (velocityStd=NaN for 2 epochs; non-trend).",
      citationOrRef: "docs/PH02_REAL_PAIR_HANDOFF.md · PR #19",
    },
    {
      id: "ph02-2epoch-tophu-icu",
      name: "PH-02 Real 2-Epoch (tophu ICU)",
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
      qualityNote: "99.88% phase within pi; r = 0.9968 UTM agreement vs SNAPHU.",
      citationOrRef: "docs/evidence/ph02/real_pair_handoff.json",
    },
    {
      id: "ph02-2epoch-tophu-snaphu",
      name: "PH-02 Real 2-Epoch (tophu + SNAPHU)",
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
      qualityNote: "99.99% phase within pi; r = 0.9999 UTM agreement vs SNAPHU.",
      citationOrRef: "docs/evidence/ph02/real_pair_handoff.json",
    },
    {
      id: "ph03-3epoch-b0",
      name: "PR #21 Live 3-Epoch B0 E2E (MintPy Full)",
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
      qualityNote: "Verified MintPy 1.6.4 zero-ambiguity workaround & EPSG:32643 export.",
      citationOrRef: "PR #21 · Issue #1 comment #7553640340",
    },
    {
      id: "ph03-3epoch-exp001",
      name: "PR #21 Live 3-Epoch EXP-001 (Warm 18x6)",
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
      qualityNote: "6.2x faster SNAPHU unwrap (353 s -> 57 s) using warm staged_coreg + 18x6 looks.",
      citationOrRef: "PR #21 · Issue #1 comment #7553640340",
    },
    {
      id: "ph04-61epoch-b0",
      name: "PH-04 Delhi NCR B0 Baseline (61 Epochs)",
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
        "B0 complete (7.69h compute, 86.88 GB scratch, -87.26 mm/yr peak LOS, B1 PASS, sigma_stable 3.824 mm/yr).",
      citationOrRef: "docs/evidence/ph04/stage3_summary.json · PH-05/06",
    },
    ...(
      ph07GateVerdictRaw.runs.filter((r) => r.experiment_id !== "B0").map((r) => ({
        id: `ph07-${r.experiment_id.toLowerCase()}`,
        name: `PH-07 ${r.experiment_id} (${Object.entries(r.varied_parameters)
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
        unwrapper: "snaphu",
        multilookLooks: Array.isArray(r.varied_parameters.multilook_looks)
          ? r.varied_parameters.multilook_looks.join(" x ")
          : "9 x 3",
        cacheState: "warm" as const,
        status: "Failed" as const,
        provenance: "VERIFIED" as const,
        totalComputeWallSec: r.computational_cost.compute_wall_sec,
        unwrapWallSec:
          (r.computational_cost.stage_wall_sec as Record<string, number> | undefined)
            ?.filtering_unwrapping ?? null,
        peakRssGb: r.computational_cost.peak_rss_gb,
        validUtmPixels: null,
        gateVerdict: r.gate_verdict as "PASS" | "FAIL",
        rmseMmYr: r.output_quality_vs_b0.rmse_mmyr,
        hotspotF1: r.output_quality_vs_b0.hotspot_f1,
        qualityNote:
          r.status === "FAILED"
            ? `Topology guard FAIL (${r.failed_rules.join(", ")})`
            : `RMSE=${r.output_quality_vs_b0.rmse_mmyr?.toFixed(2) ?? "N/A"}, r=${r.output_quality_vs_b0.spatial_corr_block_pearson?.toFixed(3) ?? "N/A"}, F1=${r.output_quality_vs_b0.hotspot_f1?.toFixed(3) ?? "N/A"} -> FAIL (${r.failed_rules.join(", ")})`,
        citationOrRef: "PH-07 Sweep · DEC-12 Gate (eval_postcoreg)",
      }))
    ),
    ...(
      ph07ScalingRaw.points
        .filter((p) => p.label === "B0-N15" || p.label === "B0-N30")
        .map((p) => ({
          id: `ph07-${p.label.toLowerCase()}`,
          name: `PH-07 ${p.label} Scaling (${p.n_epochs} Epochs / ${p.n_pairs} Pairs)`,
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
          qualityNote: `CPU=${(p.compute_cpu_sec / 3600).toFixed(2)}h, peak scratch=${p.peak_scratch_gb.toFixed(2)} GB; fit T ~ N^${ph07ScalingRaw.scaling_fit.postcoreg_power_law_vs_epochs.exponent}.`,
          citationOrRef: "scripts/compile_ph07_scaling.py · del05_scaling",
        }))
    ),
    {
      id: "ph07-d3-007-008-n45",
      name: "PH-07 Remaining: D3-007, D3-008 (coh_min=0.25/0.45) & B0-N45",
      scope: "PH-07 D3 Sweep",
      cityId: "delhi_ncr",
      epochs: 61,
      pairs: 230,
      unwrapper: "snaphu",
      multilookLooks: "9 x 3",
      cacheState: "warm",
      status: "Pending",
      provenance: "PENDING",
      totalComputeWallSec: null,
      unwrapWallSec: null,
      peakRssGb: null,
      validUtmPixels: null,
      gateVerdict: "QUEUED",
      rmseMmYr: null,
      hotspotF1: null,
      qualityNote: "Queued for next processing session under locked DEC-12 thresholds.",
      citationOrRef: "configs/sweeps/delhi_ncr_d3.yaml",
    },
  ];
}

export function getCityProfiles(): CityProfile[] {
  return [
    {
      cityId: "delhi_ncr",
      name: "Delhi NCR (SW Corridor)",
      role: "Primary Pilot City (PH-03 / PH-04 / PH-07)",
      aoiBounds: [77.0, 28.48, 77.13, 28.62],
      centerLatLon: [28.55, 77.065],
      zoom: 11.4,
      utmEpsg: 32643,
      trackLabel: "Asc Path 27 · IW2 Bursts 056011–056012",
      status: "PH-04..06 Complete (934,462 px, -87.26 mm/yr LOS, B1 PASS); PH-07 D3 sweeps active",
      publishedLiterature: {
        citation: "Garg et al. (2022), Nature Scientific Reports",
        reportedRate: "Kapashera > 11–17 cm/yr LOS; Dwarka reversal (2014–2020 study)",
        zones: [
          {
            name: "DEC-19 Locked Connected Reference",
            lat: 28.61864281,
            lon: 77.03276062,
            expectedSign: "stable (-0.24 mm/yr B0 ref)",
            note: "Shifted 154.8 m NW via DEC-19 to 230/230 SNAPHU-connected scatterer (tcoh = 0.986).",
          },
          {
            name: "Northern Corroborating Point",
            lat: 28.61920226,
            lon: 77.04341922,
            expectedSign: "stable neighbor check",
            note: "Corroborates locked ref (corr=0.4116, 0.95 km east); PH-04 screening <= 1.0 * sigma_stable.",
          },
          {
            name: "Kapashera / Udyog Vihar Subsidence Zone (B1)",
            lat: 28.49390389,
            lon: 77.07952709,
            expectedSign: "negative LOS subsidence",
            note: "Literature B1 hotspot (>11-17 cm/yr in 2014-2020 Garg et al. 2022); high amplitude corr=0.5562.",
          },
          {
            name: "UNR DELH GNSS Monument (Out-of-Window)",
            lat: 28.5806,
            lon: 77.0905,
            expectedSign: "Grade C (0 rows in 2021-2022)",
            note: "Available DELH.tenv3 spans 2023-09-10..2025-09-13 only; zero overlap with 2021-2022 pilot.",
          },
        ],
      },
    },
    {
      cityId: "kolkata",
      name: "Kolkata Metropolitan",
      role: "Cross-City Deltaic Generalisation Target (PH-08)",
      aoiBounds: [88.3, 22.47, 88.45, 22.63],
      centerLatLon: [22.55, 88.375],
      zoom: 11.4,
      utmEpsg: 32645,
      trackLabel: "Asc Path 12 · IW2 Bursts 023756–023757",
      status: "PH-08 pre-flight verified: fullburst DEM (3672x2160), 61 orbits, B1/CGWB ready; staging queued",
      publishedLiterature: {
        citation: "Thakur et al. (2026), ISPRS Annals XI-3-2026",
        reportedRate: "Mean -2.8 to -5.5 mm/yr LOS across ~196 sq km (2017–2023)",
        zones: [
          {
            name: "Central-East Kolkata Deltaic Core (B1 Reference Box)",
            lat: 22.55,
            lon: 88.375,
            expectedSign: "negative LOS (vegetated delta stress test)",
            note: "Deferred to PH-08; tests C-band coherence retention under humid vegetation.",
          },
        ],
      },
    },
    {
      cityId: "ahmedabad",
      name: "Ahmedabad Basin",
      role: "Semi-Arid Multi-City Generalisation Target (PH-08)",
      aoiBounds: [72.5, 22.95, 72.65, 23.1],
      centerLatLon: [23.025, 72.575],
      zoom: 11.4,
      utmEpsg: 32643,
      trackLabel: "Desc Path 34 · IW3 Bursts 071821–071822",
      status: "PH-08 DEC-20 active: DEM (3348x2160), 58 orbits & 3/58 SAFEs verified (PR #48 trace)",
      publishedLiterature: {
        citation: "Pandit et al. (2025), ISPRS Annals X-G-2025",
        reportedRate: "-1.5 to -3.5 cm/yr LOS in SW/SE zones (Apr 2020–Dec 2023)",
        zones: [
          {
            name: "SW/SE Ahmedabad Alluvial Basin (B1 Reference Box)",
            lat: 22.99,
            lon: 72.56,
            expectedSign: "negative LOS subsidence",
            note: "Deferred to PH-08; descending geometry only (Track 34).",
          },
        ],
      },
    },
  ];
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
