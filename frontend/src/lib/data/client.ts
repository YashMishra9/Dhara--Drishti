import {
  getAnchorWgs84Overlay,
  getCatalogueData,
  getCityProfiles,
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
 * Reads verified local static artifacts without disturbing active WSL2 PH-04 processing.
 * Designed so NEXT_PUBLIC_DHARA_API_URL can transparently switch endpoints to FastAPI later.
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
  }),
  getDeformation: () => ({
    cities: getCityProfiles(),
    residualOffsets: getResidualOffsets(),
    anchorOverlay: getAnchorWgs84Overlay(),
    ph04: getPh04BaselineState(),
  }),
  getExperiments: () => ({
    runs: getExperimentRuns(),
    benchmarks: getUnwrapBenchmarks(),
    ph04: getPh04BaselineState(),
  }),
  getCatalogue: () => ({
    ...getCatalogueData(),
    ph04: getPh04BaselineState(),
  }),
};
