import {
  getAnchorWgs84Overlay,
  getCatalogueData,
  getCityProfiles,
  getDelhiB0RasterMeta,
  getExperimentRuns,
  getInterferogramPreviewLayers,
  getPairNetworkSummary,
  getPh04BaselineState,
  getPipelineStages,
  getResidualOffsets,
  getUnwrapBenchmarks,
} from "./verified-repository";

/**
 * Frontend data client abstraction.
 * Reads verified local static artifacts without disturbing active WSL2 processing.
 * Designed so NEXT_PUBLIC_DHARA_API_URL can transparently switch endpoints later.
 */
export const dharaClient = {
  apiBaseUrl: process.env.NEXT_PUBLIC_DHARA_API_URL || null,
  getOverview: () => ({
    ph04: getPh04BaselineState(),
    stages: getPipelineStages(),
    network: getPairNetworkSummary(),
  }),
  getInterferometry: () => ({
    previews: getInterferogramPreviewLayers(),
    network: getPairNetworkSummary(),
    benchmarks: getUnwrapBenchmarks(),
    residualOffsets: getResidualOffsets(),
  }),
  getDeformation: () => ({
    cities: getCityProfiles(),
    anchorOverlay: getAnchorWgs84Overlay(),
    delhiB0Raster: getDelhiB0RasterMeta(),
    ph04: getPh04BaselineState(),
  }),
  getExperiments: () => ({
    runs: getExperimentRuns(),
    benchmarks: getUnwrapBenchmarks(),
    ph04: getPh04BaselineState(),
  }),
  getCatalogue: () => ({
    ...getCatalogueData(),
    delhiB0Raster: getDelhiB0RasterMeta(),
    ph04: getPh04BaselineState(),
  }),
};
