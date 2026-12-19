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
 * Keeps existing verified static bundle synchronous so Vercel deploys work
 * standalone with zero external database, while allowing NEXT_PUBLIC_DHARA_API_URL
 * to connect optional live Python FastAPI endpoints (/api/v1/*) seamlessly.
 */
async function apiFetchJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T | null> {
  const base = process.env.NEXT_PUBLIC_DHARA_API_URL?.replace(/\/+$/, "");
  if (!base) return null;
  const res = await fetch(`${base}${path}`, {
    signal: AbortSignal.timeout(20000),
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    const msg =
      (err && typeof err === "object" && "detail" in err
        ? (err.detail as { error?: string })?.error
        : null) || `API returned HTTP ${res.status}`;
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const dharaClient = {
  apiBaseUrl: process.env.NEXT_PUBLIC_DHARA_API_URL || null,
  hasLiveApi: () => Boolean(process.env.NEXT_PUBLIC_DHARA_API_URL?.trim()),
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
  async fetchHealth() {
    return apiFetchJson<{
      status: string;
      api_version: string;
      native_tiles_ready: boolean;
      native_valid_pixels: number | null;
      grid_blocks: number;
    }>("/api/v1/health");
  },
  async analyzeAreaRemote(cityId: string, geometry: unknown) {
    return apiFetchJson("/api/v1/area-analysis", {
      method: "POST",
      body: JSON.stringify({ city_id: cityId, geometry }),
    });
  },
  async preflightJob(
    token: string,
    body: {
      city_id: string;
      experiment_id: string;
      overrides?: Record<string, unknown>;
      input_manifest?: string;
    },
  ) {
    return apiFetchJson<{
      ready: boolean;
      city_id: string;
      experiment_id: string;
      config_hash: string;
      city_config: string;
      experiment_config: string;
      input_manifest_present: boolean;
      cpu_logical: number | null;
      cpu_physical: number | null;
      ram_total_gb: number;
      ram_available_gb: number;
      disk_free_gb: number;
      warnings: string[];
      errors: string[];
    }>("/api/v1/jobs/preflight", {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(body),
    });
  },
  async jobArrays(token: string, id: string) {
    const base = process.env.NEXT_PUBLIC_DHARA_API_URL?.replace(/\/+$/, "");
    if (!base) throw new Error("Processing is unavailable.");
    const response = await fetch(
      base + "/api/v1/jobs/" + encodeURIComponent(id) + "/artifacts/arrays_npz",
      {
        headers: { Authorization: "Bearer " + token },
        cache: "no-store",
        signal: AbortSignal.timeout(20000),
        redirect: "error",
      },
    );
    if (!response.ok)
      throw new Error("Could not verify or retrieve this output.");
    return response.blob();
  },
  async listJobs(token: string) {
    return apiFetchJson<{
      count: number;
      jobs: Array<{
        job_id: string;
        city_id: string;
        experiment_id: string;
        config_hash: string;
        status: string;
        created_utc: string;
        finished_utc?: string | null;
        dry_run?: boolean;
        telemetry?: {
          stages_completed?: string[];
          last_stage?: string | null;
          elapsed_wall_sec?: number;
          cpu_sec?: number | null;
          peak_rss_gb?: number | null;
          peak_disk_gb?: number | null;
          cache_state?: string | null;
          failed_stage?: string | null;
          error_message?: string | null;
        };
      }>;
    }>("/api/v1/jobs", {
      method: "GET",
      headers: { Authorization: `Bearer ${token}` },
    });
  },
  async submitJob(
    token: string,
    body: {
      city_id: string;
      experiment_id: string;
      overrides?: Record<string, unknown>;
      input_manifest?: string;
      idempotency_key?: string;
      expected_config_hash?: string;
      expected_input_sha256?: string;
      force_cold_cache?: boolean;
      dry_run?: boolean;
    },
  ) {
    return apiFetchJson("/api/v1/jobs", {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(body),
    });
  },
  async cancelJob(token: string, jobId: string) {
    return apiFetchJson(`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    });
  },
  async resumeJob(token: string, jobId: string) {
    return apiFetchJson(`/api/v1/jobs/${encodeURIComponent(jobId)}/resume`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    });
  },
};
