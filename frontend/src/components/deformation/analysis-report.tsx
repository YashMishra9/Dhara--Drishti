import type { Map as MapView } from "maplibre-gl";
import { type Release } from "@/lib/data/releases";
import type { Measurement } from "./spatial";
import type { Frame } from "./history";
import type { DeformationLayerState } from "./deformation-map";
import { buildSelectionBriefPdfBlob } from "@/lib/export-pdf";
import { contextNotes, contextSources } from "@/lib/scientific-context";
import type { GridStatsDataset } from "./deformation-map";
import { dharaClient } from "@/lib/data/client";

export function provenanceFor(release: Release) {
  const { meta } = release;
  const pilot = meta.city_id === "delhi_ncr";
  return {
    cityId: meta.city_id,
    dataset: release.dataset,
    configHash: release.config_hash,
    manifestSha256: release.manifest_sha256,
    validation: meta.validation_disclaimer,
    postingM: meta.posting_m,
    contextNotes: pilot ? contextNotes : [meta.validation_disclaimer],
    contextSources: pilot ? contextSources : [release.dataset],
    source:
      "Modified Copernicus Sentinel-1 • " +
      meta.city_id +
      " B0 InSAR / MintPy • " +
      meta.geometry,
    run: meta.run_id,
    period: [meta.epoch_start, meta.epoch_end],
    referenceLatLon: meta.reference_latlon,
    nativeCRS: "EPSG:" + meta.source_crs_epsg,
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
}
export function save(name: string, data: unknown) {
  const url = URL.createObjectURL(
    data instanceof Blob
      ? data
      : new Blob(
          [typeof data === "string" ? data : JSON.stringify(data, null, 2)],
          {
            type: name.endsWith("csv")
              ? "text/csv;charset=utf-8"
              : name.endsWith(".md")
                ? "text/markdown;charset=utf-8"
                : name.endsWith(".geojson")
                  ? "application/geo+json"
                  : "application/json",
          },
        ),
  );
  const a = document.createElement("a");
  a.download = "dhara-" + name;
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
export function blockHistory(
  release: Release,
  result: Measurement,
  grid?: GridStatsDataset | null,
) {
  if (!grid || !result.valid || result.geometry.type !== "Point") return null;
  const [lon, lat] = result.geometry.coordinates;
  let nearest = Infinity;
  let best: GridStatsDataset["cells"][number] | undefined;
  for (const row of grid.cells) {
    const d =
      111195 *
      Math.hypot(
        (row[0] - lon) * Math.cos((lat * Math.PI) / 180),
        row[1] - lat,
      );
    if (d < nearest) {
      nearest = d;
      best = row;
    }
  }
  if (
    !best ||
    nearest > grid.radius_hint_m ||
    best[12]?.length !== grid.dates.length
  )
    return null;
  return {
    label: `Nearest ~${grid.cell_size_approx_m} m block mean (not a pixel history)`,
    source:
      release.meta.city_id === "delhi_ncr"
        ? "delhi_b0_grid_stats.json"
        : "grid.json",
    center_lon_lat: best.slice(0, 2),
    distance_m: nearest,
    dates: grid.dates,
    series_mean_mm: best[12].map((v) =>
      v == null ? null : Number((v * grid.series_scale).toFixed(1)),
    ),
  };
}
export function buildSelectionBriefHtml(
  release: Release,
  rows: Measurement[],
  pageUrl?: string,
  notes: string[] = [],
) {
  const { meta } = release;
  const provenance = provenanceFor(release);
  const esc = (s: unknown) =>
    String(s ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  const cur = rows[rows.length - 1];
  const pin = rows.length === 2 ? rows[0] : null;
  const v = cur.velocity;
  const geomDesc =
    cur.geometry.type === "Point"
      ? `${fmt(cur.geometry.coordinates[1], 6)} N, ${fmt(cur.geometry.coordinates[0], 6)} E`
      : `${fmt(cur.areaM2 / 1e6, 4)} km² polygon (${fmt(cur.perimeterKm)} km ring)`;
  const pinBlock = pin
    ? `<tr><th>Pinned comparison</th><td>${esc(pin.status)} · ${fmt(pin.velocity?.mean)} mm/yr · Δ (current − pinned) = ${v && pin.velocity ? fmt(v.mean - pin.velocity.mean) + " mm/yr" : "—"}</td></tr>`
    : "";
  const linkRow =
    pageUrl && /^https?:\/\//.test(pageUrl)
      ? `<tr><th>Map workspace</th><td><a href="${esc(pageUrl)}">${esc(pageUrl)}</a></td></tr>`
      : "";
  return (
    "<!doctype html><html lang='en'><head><meta charset='utf-8'/><title>Dhara-Drishti Selection Brief</title>" +
    "<style>body{overflow-wrap:anywhere;font-family:system-ui,sans-serif;max-width:760px;margin:28px auto;padding:0 16px;color:#111;line-height:1.5}table{width:100%;border-collapse:collapse;margin:14px 0}th,td{border:1px solid #d4d4d8;padding:8px 10px;text-align:left;font-size:14px}th{background:#f4f4f5;width:34%}.warn{background:#fffbeb;border:1px solid #d97706;padding:12px 14px;border-radius:6px;margin-top:16px;font-size:13px}</style>" +
    "</head><body>" +
    `<h1>Dhara-Drishti Selection Brief (${esc(cur.geometry.type)})</h1>` +
    `<p><strong>Source:</strong> ${esc(provenance.source)} &middot; <strong>Run:</strong> <code>${esc(provenance.run)}</code> &middot; <strong>Period:</strong> ${esc(provenance.period[0])} – ${esc(provenance.period[1])}</p>` +
    "<table>" +
    `<tr><th>Selection</th><td>${esc(geomDesc)}</td></tr>` +
    `<tr><th>Status &amp; coverage</th><td>${esc(cur.status)} &middot; ${cur.valid.toLocaleString()} / ${cur.total?.toLocaleString() ?? "—"} centres (${fmt(cur.coverage, 1)}% valid)</td></tr>` +
    `<tr><th>Mean / Median LOS velocity</th><td>${v ? `${fmt(v.mean)} / ${fmt(v.median)} mm/yr` : "Unavailable (masked or outside coverage)"}</td></tr>` +
    `<tr><th>Range &amp; spread</th><td>${v ? `${fmt(v.min)} .. ${fmt(v.max)} mm/yr (SD ${fmt(v.sd)}, P05 ${fmt(v.p05)}, P95 ${fmt(v.p95)})` : "Unavailable"}</td></tr>` +
    `<tr><th>1σ uncertainty &amp; coherence</th><td>${fmt(cur.uncertainty)} mm/yr &middot; temporal coherence ${fmt(cur.coherence, 3)}</td></tr>` +
    notes
      .map((note) => "<tr><th>Provenance</th><td>" + esc(note) + "</td></tr>")
      .join("") +
    pinBlock +
    linkRow +
    "</table>" +
    `<div class='warn'><strong>Sampling &amp; limitations:</strong> ${esc(provenance.sampling)} ${esc(provenance.limits)} Stable-area noise floor: &plusmn;${meta.sigma_stable_mmyr} mm/yr. Validation: ${esc(meta.validation_grade)}. Temporal coherence measures phase consistency, not accuracy.</div>` +
    (meta.city_id !== "delhi_ncr"
      ? "<p>" + esc(meta.validation_disclaimer) + "</p>"
      : "<p style='font-size:12px;color:#52525b;margin-top:14px'>Attribution: Copernicus Sentinel-1 (ESA/ASF) &middot; geoBoundaries IND ADM2 2021 (ODbL-1.0) &middot; DataMeet Delhi wards (CC BY-SA 2.5 IN) &middot; CGWB / NWIC NWDP.</p>") +
    "</body></html>"
  );
}
export function fmt(x?: number | null, n = 2) {
  return x == null ? "—" : x.toFixed(n);
}
export function Report({
  release,
  grid,
  result,
  pin,
  setPin,
}: {
  release: Release;
  grid?: GridStatsDataset | null;
  result: Measurement;
  pin: Measurement | null;
  setPin: (m: Measurement | null) => void;
}) {
  const { meta } = release;
  const provenance = provenanceFor(release);
  const { contextNotes, contextSources } = provenance;
  const csvValidation = '"' + provenance.validation.replaceAll('"', '""') + '"';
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
  const history = blockHistory(release, result, grid);
  const notes = [
    meta.city_id +
      " · " +
      provenance.dataset +
      " · " +
      provenance.nativeCRS +
      " · " +
      meta.posting_m +
      " m · WGS84 longitude, latitude · reference lat/lon " +
      provenance.referenceLatLon.join(", "),
    ...(history
      ? [
          history.label +
            " · " +
            history.source +
            " · " +
            history.dates.at(-1) +
            " cumulative LOS " +
            (history.series_mean_mm.at(-1) ?? "Unavailable") +
            " mm",
        ]
      : []),
    ...contextNotes.map((n, i) => n + " " + contextSources[i]),
  ];
  const details = rows.map((r) => JSON.stringify(r.geometry));
  const markdown = [
    "# Dhara-Drishti Selection Brief",
    provenance.source,
    meta.run_id + " · " + provenance.period.join(" to "),
    ...rows.map((r, i) =>
      [
        "## " + (i === rows.length - 1 ? "Current" : "Pinned"),
        details[i],
        r.status +
          " · " +
          r.valid +
          "/" +
          (r.total ?? "Unavailable") +
          " px · " +
          fmt(r.coverage, 3) +
          "%",
        r.velocity
          ? "Mean / median LOS " +
            r.velocity.mean +
            " / " +
            r.velocity.median +
            " mm/yr · SD " +
            r.velocity.sd +
            " mm/yr"
          : "LOS unavailable. Missing data is not zero.",
        "1σ " +
          fmt(r.uncertainty, 4) +
          " mm/yr · coherence " +
          fmt(r.coherence, 4),
      ].join("\n\n"),
    ),
    ...notes,
    provenance.sampling,
    provenance.limits,
  ].join("\n\n");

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
        <button onClick={() => save("selection-brief.md", markdown)}>
          Markdown
        </button>
        {history && (
          <button
            onClick={() =>
              save(
                "block-history.csv",
                [
                  "city,run,date,block_lon,block_lat,mean_cumulative_los_mm,support,source,validation",
                  ...history.dates.map((d, i) =>
                    [
                      meta.city_id,
                      meta.run_id,
                      d,
                      ...history.center_lon_lat,
                      history.series_mean_mm[i],
                      history.label,
                      history.source,
                      csvValidation,
                    ].join(","),
                  ),
                ].join("\n"),
              )
            }
          >
            Block history CSV
          </button>
        )}
        <button
          onClick={() => save("summary.json", { provenance, rows, history })}
        >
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
                "run,start,end,ref_lat,ref_lon,selection,wgs84_geojson,area_m2,status,valid,total,coverage_pct,mean_los_mm_yr,median_los_mm_yr,min_mm_yr,max_mm_yr,sd_mm_yr,p05_mm_yr,p95_mm_yr,median_sigma_mm_yr,median_temporal_coherence,city,dataset,crs,posting_m,context_sources,validation",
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
                    meta.city_id,
                    provenance.dataset,
                    provenance.nativeCRS,
                    meta.posting_m,
                    contextSources.join(" "),
                    csvValidation,
                  ].join(","),
                ),
              ].join("\n"),
            )
          }
        >
          CSV
        </button>
        <button
          onClick={() =>
            save(
              "selection-brief.html",
              new Blob(
                [
                  buildSelectionBriefHtml(
                    release,
                    rows,
                    window.location.origin + window.location.pathname,
                    [...notes, ...details],
                  ),
                ],
                { type: "text/html;charset=utf-8" },
              ),
            )
          }
        >
          HTML Brief
        </button>
        <button
          onClick={async () => {
            if (!pin && dharaClient.hasLiveApi()) {
              try {
                const res = await fetch(
                  `${dharaClient.apiBaseUrl?.replace(/\/+$/, "")}/api/v1/reports`,
                  {
                    method: "POST",
                    signal: AbortSignal.timeout(15000),
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      city_id: meta.city_id,
                      geometry,
                      format: "pdf",
                      language: "en",
                    }),
                  },
                );
                if (
                  res.ok &&
                  res.headers.get("content-type")?.includes("application/pdf")
                ) {
                  save("selection-brief.pdf", await res.blob());
                  return;
                }
              } catch {
                // Fall back seamlessly to local deterministic PDF generation
              }
            }
            save(
              "selection-brief.pdf",
              buildSelectionBriefPdfBlob(
                rows,
                provenance,
                meta.sigma_stable_mmyr,
                meta.validation_grade,
                window.location.origin + window.location.pathname,
                [...notes, ...details],
              ),
            );
          }}
        >
          PDF Brief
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
  release: Release,
  map: MapView,
  layers: DeformationLayerState,
  frame: Frame | null,
  dates: string[],
  fail: () => void,
) {
  const { meta } = release;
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
        meta.city_id !== "delhi_ncr"
          ? "Modified Copernicus Sentinel-1 · " + release.dataset
          : "Modified Copernicus Sentinel-1 (2021–22) · Dhara-Drishti · CGWB / NWIC NWDP",
        meta.city_id !== "delhi_ncr"
          ? meta.geometry
          : "geoBoundaries IND ADM2 2021 ODbL · DataMeet municipal wards CC BY-SA 2.5 IN",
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
