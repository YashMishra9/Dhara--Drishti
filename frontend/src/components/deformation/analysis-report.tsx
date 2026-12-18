import type { Map as MapView } from "maplibre-gl";
import meta from "@/data/verified/delhi_b0_raster_meta.json";
import type { Measurement } from "./spatial";
import type { Frame } from "./history";
import type { DeformationLayerState } from "./deformation-map";

export const provenance = {
  source:
    "Modified Copernicus Sentinel-1 • Delhi B0 InSAR / MintPy • " +
    meta.geometry,
  run: meta.run_id,
  period: [meta.epoch_start, meta.epoch_end],
  referenceLatLon: meta.reference_latlon,
  nativeCRS: "EPSG:32643",
  geometryCRS: "WGS84 longitude, latitude",
  velocityUnit: "relative LOS mm/yr",
  uncertaintyUnit: "mm/yr (1σ)",
  coherenceUnit: "unitless",
  sampling:
    "Containing native pixel for points. Equal weight per valid centre inside regions. Coverage denominator includes masked and off-raster centres. Population SD. Median ancillary bands. Histogram equal-width from min through max.",
  limits:
    "Positive toward satellite. Single-track LOS, not vertical or ground truth. Context overlap does not establish cause or risk.",
  assets: meta.release_assets.map((a) => ({ url: a.url, sha256: a.sha256 })),
};
export function save(name: string, data: unknown) {
  const url = URL.createObjectURL(
    data instanceof Blob
      ? data
      : new Blob(
          [typeof data === "string" ? data : JSON.stringify(data, null, 2)],
          { type: name.endsWith("csv") ? "text/csv" : "application/json" },
        ),
  );
  const a = document.createElement("a");
  a.download = "dhara-" + name;
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
export function fmt(x?: number | null, n = 2) {
  return x == null ? "—" : x.toFixed(n);
}
export function Report({
  result,
  pin,
  setPin,
}: {
  result: Measurement;
  pin: Measurement | null;
  setPin: (m: Measurement | null) => void;
}) {
  const {
    geometry,
    areaM2,
    velocity: v,
    valid,
    status,
    coverage,
    coherence,
    uncertainty,
  } = result;
  const region = geometry.type === "Polygon";
  const rows = pin ? [pin, result] : [result];
  return (
    <>
      <div className="report-title">
        <b>{status}</b>
        <span>
          {region
            ? fmt(areaM2 / 1e6, 4) + " km²"
            : geometry.coordinates
                .slice()
                .reverse()
                .map((x) => fmt(x, 6))
                .join(", ")}
        </span>
      </div>
      <p>
        {valid.toLocaleString()} valid / {result.total?.toLocaleString() ?? "—"}{" "}
        centres · {fmt(coverage, 1)}% valid{" "}
        {region && " · " + fmt(result.perimeterKm) + " km outer ring"}
      </p>
      {v && (
        <>
          <div>
            <strong className="text-xl">{fmt(v.mean)}</strong> mm/yr ·{" "}
            {region ? "mean " : ""}relative LOS
          </div>
          <p>
            {region ? "Median " : ""}σ {fmt(uncertainty)} mm/yr · coherence{" "}
            {fmt(coherence, 3)}
          </p>
          {region && (
            <>
              <dl className="region-values">
                {Object.entries({
                  Median: v.median,
                  SD: v.sd,
                  Minimum: v.min,
                  Maximum: v.max,
                  P05: v.p05,
                  P10: v.p10,
                  P90: v.p90,
                  P95: v.p95,
                }).map(([k, n]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{fmt(n)}</dd>
                  </div>
                ))}
              </dl>
              <div className="bins" aria-label="Velocity histogram">
                {v.histogram.map((n, i) => {
                  const step = (v.max - v.min) / v.histogram.length;
                  const label =
                    fmt(v.min + step * i) +
                    " to " +
                    fmt(v.min + step * (i + 1)) +
                    " mm/yr · " +
                    n +
                    " pixels";
                  return (
                    <i
                      key={i}
                      title={label}
                      aria-label={label}
                      style={{
                        height: (100 * n) / Math.max(...v.histogram) + "%",
                      }}
                    />
                  );
                })}
              </div>
              <div className="flex justify-between">
                {fmt(v.min)}
                <span>mm/yr · pixels per bin</span>
                {fmt(v.max)}
              </div>
            </>
          )}
        </>
      )}
      {pin && (
        <div className="comparison">
          <b>
            Pinned {pin.geometry.type} · {fmt(pin.velocity?.mean)} mm/yr
          </b>
          <p>
            {pin.valid} valid · {fmt(pin.coverage, 1)}% ·{" "}
            {fmt(pin.areaM2 / 1e6, 4)} km²
          </p>
          {v && pin.velocity && (
            <>Current − pinned = {fmt(v.mean - pin.velocity.mean)} mm/yr</>
          )}
        </div>
      )}
      <div className="tool-row">
        <button
          onClick={() => setPin(pin ? null : result)}
          disabled={!pin && !v}
        >
          {pin ? "Unpin" : "Pin to compare"}
        </button>
        <button onClick={() => save("summary.json", { provenance, rows })}>
          JSON
        </button>
        <button
          onClick={() =>
            save("selection.geojson", {
              type: "Feature",
              geometry,
              properties: { ...provenance, ...result, geometry: undefined },
            })
          }
        >
          GeoJSON
        </button>
        <button
          onClick={() =>
            save(
              "velocity.csv",
              [
                "run,start,end,ref_lat,ref_lon,selection,wgs84_geojson,area_m2,status,valid,total,coverage_pct,mean_los_mm_yr,median_los_mm_yr,min_mm_yr,max_mm_yr,sd_mm_yr,p05_mm_yr,p95_mm_yr,median_sigma_mm_yr,median_temporal_coherence",
                ...rows.map((r, i) =>
                  [
                    provenance.run,
                    ...provenance.period,
                    ...provenance.referenceLatLon,
                    rows.length === 2 && !i ? "pinned" : "current",
                    '"' +
                      JSON.stringify(r.geometry).replaceAll('"', '""') +
                      '"',
                    r.areaM2,
                    r.status,
                    r.valid,
                    r.total,
                    r.coverage,
                    r.velocity?.mean,
                    r.velocity?.median,
                    r.velocity?.min,
                    r.velocity?.max,
                    r.velocity?.sd,
                    r.velocity?.p05,
                    r.velocity?.p95,
                    r.uncertainty,
                    r.coherence,
                  ].join(","),
                ),
              ].join("\n"),
            )
          }
        >
          CSV
        </button>
      </div>
      <details>
        <summary>Sampling and limitations</summary>
        {provenance.sampling} {provenance.limits} Temporal coherence measures
        consistency, not accuracy.
      </details>
    </>
  );
}
export function exportMap(
  map: MapView,
  layers: DeformationLayerState,
  frame: Frame | null,
  dates: string[],
  fail: () => void,
) {
  if (!map.areTilesLoaded()) {
    fail();
    return;
  }
  map.once("render", () => {
    try {
      const image = map.getCanvas(),
        canvas = document.createElement("canvas");
      const w = (canvas.width = Math.max(image.width, 820)),
        h = Math.round((image.height * w) / image.width);
      canvas.height = h + 160;
      const c = canvas.getContext("2d")!;
      c.drawImage(image, 0, 0, w, h);
      const history = map
        .getContainer()
        .querySelector<HTMLCanvasElement>(".historical-grid");
      if (history) c.drawImage(history, 0, 0, w, h);
      c.fillStyle = "#101721";
      c.fillRect(0, h, w, 160);
      c.font = "14px sans-serif";
      c.fillStyle = "#fff";
      const bins = layers.uncertainty
        ? meta.uncertainty_bins
        : meta.velocity_bins;
      const label = frame
        ? "Block LOS mm · " +
          (frame.compare >= 0 ? dates[frame.compare] + " | " : "") +
          dates[frame.index] +
          " · orange ≤ −50 / white 0 / blue ≥ +50"
        : layers.mask
          ? "Quality mask · green = valid pixels"
          : layers.temporalCoherence
            ? "Temporal coherence · purple ≤ 0.70 to yellow 1.00"
            : layers.uncertainty
              ? "1σ uncertainty · mm/yr"
              : layers.velocity
                ? "Relative LOS · mm/yr"
                : "No raster";
      const p = map.getCenter(),
        q = map.unproject([
          map.getCanvas().clientWidth / 2 + (100 * image.clientWidth) / w,
          image.clientHeight / 2,
        ]);
      const lines = [
        meta.run_id +
          "  •  " +
          meta.epoch_start +
          " – " +
          meta.epoch_end +
          "  •  " +
          label,
        "WGS84 extent " +
          map
            .getBounds()
            .toArray()
            .flat()
            .map((x) => fmt(x, 5))
            .join(", ") +
          " · bearing " +
          fmt(map.getBearing()) +
          "°",
        "Modified Copernicus Sentinel-1 (2021–22) · Dhara-Drishti · CGWB / NWIC NWDP",
        "geoBoundaries IND ADM2 2021 ODbL · DataMeet municipal wards CC BY-SA 2.5 IN",
        "Reference " +
          meta.reference_latlon.join(", ") +
          " · LOS toward positive, not vertical",
      ];
      lines.forEach((line, i) => c.fillText(line, 14, h + 21 + i * 22, w - 28));
      c.fillRect(w - 136, h + 88, 100, 3);
      c.fillText(fmt(p.distanceTo(q) / 1000, 3) + " km", w - 136, h + 108);
      if (
        !frame &&
        !layers.mask &&
        !layers.temporalCoherence &&
        (layers.velocity || layers.uncertainty)
      )
        bins.forEach((b, i) => {
          const dx = (w - 20) / bins.length,
            x = 10 + i * dx;
          c.fillStyle = b.hex;
          c.fillRect(x, h + 119, dx, 10);
          c.fillStyle = "white";
          c.fillText(b.label, x, h + 148, dx - 5);
        });
      canvas.toBlob((blob) => (blob ? save("map.png", blob) : fail()));
    } catch {
      fail();
    }
  });
  map.triggerRepaint();
}
