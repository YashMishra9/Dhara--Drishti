export type StageStatus =
  | "Completed"
  | "Running"
  | "Pending"
  | "Blocked"
  | "Failed"
  | "Not Yet Validated";

export type ProvenanceKind = "VERIFIED" | "SNAPSHOT" | "PENDING" | "DEMO";

export interface PipelineStageRecord {
  id: string;
  order: number;
  name: string;
  shortName: string;
  moduleId: string;
  architectureId: string;
  owner: string;
  status: StageStatus;
  provenance: ProvenanceKind;
  summary: string;
  ph02Status: string;
  ph04Status: string;
  measuredWallSec?: number;
  measuredCpuSec?: number;
  peakRssGb?: number;
  diskFootprintGb?: number;
  details: string[];
}

export interface StageTelemetryRow {
  phaseGroup: string;
  stageName: string;
  moduleId: string;
  wallSec: number;
  cpuSec: number | null;
  peakRssGb: number;
  peakDiskGb: number;
  status: string;
}

export interface Ph04BaselineState {
  experimentId: string;
  experimentName: string;
  studyRegion: string;
  cityId: string;
  track: number;
  direction: string;
  crsEpsg: number;
  geometry: string;
  units: string;
  dateWindow: [string, string];
  epochCount: number;
  burstCount: number;
  pairCount: number;
  networkStrategy: string;
  multilookLooks: [number, number];
  unwrapper: string;
  referenceLatLon: [number, number];
  validationGrade: "Grade A" | "Grade B" | "Grade C";
  currentStage: string;
  snapshotProgress: {
    completedPairs: number;
    totalPairs: number;
    percent: number;
    snapshotTimestampIst: string;
    measuredRateSecPerPair: number;
    estimatedRemainingHours: number;
    sourceNote: string;
  };
  stageMetrics: StageTelemetryRow[];
}

export interface PairNetworkEdge {
  pair_id: string;
  primary_id: string;
  secondary_id: string;
  primary_date: string;
  secondary_date: string;
  temporal_baseline_days: number;
  perp_baseline_m: number;
}

export interface InterferogramPreviewLayer {
  id: "wrapped" | "coherence" | "unwrapped";
  label: string;
  units: string;
  colormapName: string;
  imagePath: string;
  minLabel: string;
  midLabel: string;
  maxLabel: string;
  description: string;
  stats: string;
}

export interface UnwrapBackendBenchmark {
  variant: string;
  label: string;
  license: string;
  wallSecReal: number;
  unwrapSecReal: number;
  cpuSecReal: number;
  peakRssMbReal: number;
  validPixelsReal: number;
  validUtmPixels: number;
  medianCoh: number;
  unwMinRad: number;
  unwMaxRad: number;
  withinPiPctVsSnaphu: number | null;
  rmseRadVsSnaphu: number | null;
  pearsonRPhaseVsSnaphu: number | null;
  pearsonRUtmVsSnaphu: number | null;
  notes: string;
}

export interface SyntheticScalingRow {
  gridSize: string;
  pixels: number;
  backend: string;
  wallSec: number;
  cpuSec: number;
  peakRssMb: number;
  rmseRad: number;
}

export interface ResidualOffsetWindow {
  row: number;
  column: number;
  lat: number;
  lon: number;
  azimuth_px: number | null;
  range_px: number | null;
  correlation: number | null;
  accepted: boolean;
}

export interface VelocityBinDef {
  id: string;
  label: string;
  plainLabel: string;
  min: number | null;
  max: number | null;
  hex: string;
  isNoiseFloor?: boolean;
  pixelCount: number;
}

export interface ReleaseAssetDef {
  id: string;
  filename: string;
  label: string;
  crs: string;
  nodata: string;
  units: string;
  size_bytes: number;
  sha256: string;
  url: string;
  license: string;
}

export interface DelhiB0RasterMeta {
  run_id: string;
  city_id: string;
  experiment_id: string;
  epoch_start: string;
  epoch_end: string;
  epoch_count: number;
  geometry: string;
  units: string;
  phase_sign_convention: string;
  source_crs_epsg: number;
  posting_m: number;
  source_shape: number[];
  reference_latlon: [number, number];
  validation_grade: string;
  validation_disclaimer: string;
  sigma_stable_mmyr: number;
  hotspot_rule: {
    threshold_mmyr: number;
    threshold_basis: string;
    connectivity: string;
    min_cluster_pixels: number;
    min_cluster_area_km2: number;
    subsidence_cluster_count: number;
    uplift_cluster_count: number;
  };
  reprojection_method: {
    target_crs: string;
    resampling: string;
    quantisation_note: string;
  };
  wgs84_bounds: [number, number, number, number];
  wgs84_coordinates_quad: [
    [number, number],
    [number, number],
    [number, number],
    [number, number],
  ];
  wgs84_shape: number[];
  summary_stats: {
    valid_pixel_count: number;
    total_pixel_count: number;
    coverage_pct: number;
    velocity_min_mmyr: number;
    velocity_p5_mmyr: number;
    velocity_median_mmyr: number;
    velocity_p95_mmyr: number;
    velocity_max_mmyr: number;
    velocity_std_median_mmyr: number;
    velocity_std_p95_mmyr: number;
    temporal_coherence_median: number;
  };
  velocity_bins: VelocityBinDef[];
  uncertainty_bins: VelocityBinDef[];
  overlay_urls: {
    velocity: string;
    uncertainty: string;
    temporalCoherence: string;
    validMask: string;
    hotspotsGeojson: string;
  };
  release_assets: ReleaseAssetDef[];
}

export interface CityProfile {
  cityId: "delhi_ncr" | "kolkata" | "ahmedabad";
  name: string;
  role: string;
  aoiBounds: [number, number, number, number]; // [west, south, east, north]
  centerLatLon: [number, number];
  zoom: number;
  utmEpsg: number;
  trackLabel: string;
  status: string;
  publishedLiterature: {
    citation: string;
    reportedRate: string;
    zones: {
      name: string;
      lat: number;
      lon: number;
      expectedSign: string;
      note: string;
    }[];
  };
}

export interface ExperimentRunSummary {
  id: string;
  name: string;
  scope:
    | "PH-02 Validation"
    | "PH-04 Completed Baseline"
    | "PH-07 D3 Sweep"
    | "PH-07 Scaling Curve";
  cityId: string;
  epochs: number;
  pairs: number;
  unwrapper: string;
  multilookLooks: string;
  cacheState: "cold" | "warm";
  status: StageStatus;
  provenance: ProvenanceKind;
  totalComputeWallSec: number | null;
  unwrapWallSec: number | null;
  peakRssGb: number | null;
  validUtmPixels: number | null;
  gateVerdict?: "BASELINE" | "PASS" | "FAIL" | "SCALING" | "RUNNING" | "QUEUED";
  rmseMmYr?: number | null;
  hotspotF1?: number | null;
  qualityNote: string;
  citationOrRef: string;
}

export interface CatalogEpochItem {
  date: string;
  absolute_orbit: number;
  parent_scene: string;
  burst_1: string;
  burst_2: string;
  asf_catalog_bytes: number;
  orbit_filename: string;
  orbit_sha256: string;
}

export interface CityInventorySummary {
  city: string;
  provider: string;
  direction: string;
  track: number;
  burst_records: number;
  unique_dates: number;
  first_date: string;
  last_date: string;
}

export interface GapRecord {
  city: string;
  provider: string;
  direction: string;
  track: number;
  earlier: string;
  later: string;
  days: number;
}

export interface LicsarFrameRecord {
  city: string;
  frame: string;
  full_aoi: boolean;
  portal_products: number;
  portal_epochs_pct: number;
  portal_max_network_years: number;
  product_directory: string;
}
