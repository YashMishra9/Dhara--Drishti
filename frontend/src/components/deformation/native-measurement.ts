import type { Release } from "@/lib/data/releases";
import type { Measurement, Shape } from "./spatial";

type NativeResponse = Omit<Measurement, "areaM2" | "perimeterKm"> & {
  area_m2: number;
  perimeter_km: number;
  city_id: string;
  dataset: string;
  run_id: string;
  spatial_support: string;
  source_crs_epsg: number;
  units: string;
  posting_m: number;
  period: string[];
};

function validVelocity(v: Measurement["velocity"], count: number) {
  if (!v || !Array.isArray(v.histogram)) return false;
  const quantiles = [v.min, v.p05, v.p10, v.median, v.p90, v.p95, v.max];
  return (
    Number.isFinite(v.mean) &&
    Number.isFinite(v.sd) &&
    v.sd >= 0 &&
    quantiles.every(
      (n, i) => Number.isFinite(n) && (!i || quantiles[i - 1] <= n),
    ) &&
    v.histogram.every((n) => Number.isSafeInteger(n) && n >= 0) &&
    v.histogram.reduce((a, b) => a + b, 0) === count
  );
}

// Reject stale or incomplete responses before attaching local release provenance.
export function nativeMeasurement(
  remote: unknown,
  { meta, dataset }: Release,
  geometry: Shape,
): Measurement {
  if (!remote || typeof remote !== "object") throw Error("Empty response");
  const res = remote as NativeResponse;
  const support =
    meta.city_id === "delhi_ncr" ? "native_38_7m_pixels" : "native_pixels";
  if (
    res.run_id !== meta.run_id ||
    res.dataset !== dataset ||
    res.city_id !== meta.city_id ||
    res.spatial_support !== support ||
    res.source_crs_epsg !== meta.source_crs_epsg ||
    res.units !== meta.units ||
    res.posting_m !== meta.posting_m ||
    res.period?.[0] !== meta.epoch_start ||
    res.period?.[1] !== meta.epoch_end ||
    res.geometry?.type !== geometry.type ||
    JSON.stringify(res.geometry.coordinates) !==
      JSON.stringify(geometry.coordinates)
  ) {
    throw Error("Measurement does not match release or selection");
  }
  const {
    valid,
    inside,
    total,
    coverage,
    velocity,
    status,
    uncertainty,
    coherence,
  } = res;
  if (
    total === null ||
    ![valid, inside, total].every(Number.isSafeInteger) ||
    valid < 0 ||
    valid > inside ||
    inside > total ||
    (total === 0
      ? coverage !== null
      : coverage === null ||
        !Number.isFinite(coverage) ||
        Math.abs(coverage - (100 * valid) / total) > 1e-6) ||
    ![res.area_m2, res.perimeter_km].every(
      (n) => Number.isFinite(n) && n >= 0,
    ) ||
    ![uncertainty, coherence].every((n) => n === null || Number.isFinite(n))
  ) {
    throw Error("Invalid native coverage");
  }
  if (valid === 0) {
    if (
      velocity !== null ||
      uncertainty !== null ||
      coherence !== null ||
      !["outside_coverage", "masked_out"].includes(status)
    )
      throw Error("Invalid missing observation");
  } else if (
    !["measured", "partial_coverage"].includes(status) ||
    !validVelocity(velocity, valid)
  ) {
    throw Error("Incomplete native statistics");
  }
  return {
    geometry,
    areaM2: res.area_m2,
    perimeterKm: res.perimeter_km,
    valid,
    inside,
    total,
    coverage,
    status,
    velocity,
    uncertainty,
    coherence,
  };
}
