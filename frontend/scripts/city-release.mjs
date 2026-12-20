import assert from "node:assert/strict";
import { booleanValid } from "@turf/boolean-valid";
import { kinks } from "@turf/kinks";

import { readFileSync } from "node:fs";
const cities = JSON.parse(
  readFileSync(
    new URL("../src/data/verified/release_targets.json", import.meta.url),
    "utf8",
  ),
);
const bands = [
  "velocity_los_mmyr.tif",
  "velocity_std_mmyr.tif",
  "temporal_coherence.tif",
  "quality_mask.tif",
];
const positive = (n) => Number.isFinite(n) && n > 0;
const integer = (n) => positive(n) && Number.isInteger(n);
const label = (s) =>
  typeof s === "string" && !!s.trim() && !/<[a-z!/]/i.test(s);
const digest = (s) => /^[a-f0-9]{64}$/.test(s);
function within(bounds, x, y) {
  const [w, s, e, n] = bounds;
  return (
    Number.isFinite(x) &&
    Number.isFinite(y) &&
    x >= w &&
    x <= e &&
    y >= s &&
    y <= n
  );
}

export function validateRelease(entry) {
  const {
    meta: m,
    dataset,
    dates,
    track,
    direction,
    pair_count,
    valid_pixels,
    supplements = [],
  } = entry;
  assert.equal(entry.version, 1);
  assert.ok(Object.hasOwn(cities, m.city_id), "Unsupported release city");
  const {
    utm_epsg: epsg,
    aoi_bounds: bounds,
    relative_orbit,
    direction: pass,
  } = cities[m.city_id];
  assert.equal(track, relative_orbit, "Unexpected relative orbit");
  assert.equal(direction, pass, "Unexpected pass direction");
  assert.equal(m.source_crs_epsg, epsg, "Unexpected city CRS");
  assert.ok(
    m.reference_latlon.length === 2 &&
      within(bounds, m.reference_latlon[1], m.reference_latlon[0]),
    "Reference outside city AOI",
  );
  assert.ok(
    /^[a-z0-9][a-z0-9._-]{0,79}$/.test(dataset) && dataset.includes(m.city_id),
    "Use city-specific release tag",
  );
  assert.ok(
    /^[a-zA-Z0-9_-]+$/.test(m.run_id) &&
      label(m.validation_grade) &&
      label(m.validation_disclaimer),
  );
  assert.equal(m.experiment_id, "B0");
  assert.equal(m.units, "mm/yr");
  assert.ok(
    integer(track) &&
      ["ascending", "descending"].includes(direction) &&
      integer(pair_count) &&
      integer(valid_pixels),
  );
  assert.ok(
    label(m.geometry) &&
      m.geometry.includes("LOS") &&
      m.geometry.toLowerCase().includes(direction),
  );
  assert.equal(
    m.phase_sign_convention,
    "positive_los_toward_satellite_negative_subsidence",
  );
  assert.ok(
    integer(m.epoch_count) &&
      m.epoch_count >= 2 &&
      dates.length === m.epoch_count &&
      dates.every(
        (d, i) =>
          /^\d{4}-\d\d-\d\d$/.test(d) &&
          new Date(d).toISOString().slice(0, 10) === d &&
          (!i || dates[i - 1] < d),
      ),
    "Invalid acquisition dates",
  );
  assert.equal(m.epoch_start, dates[0]);
  assert.equal(m.epoch_end, dates.at(-1));
  assert.ok(
    m.source_shape.length === 2 &&
      m.source_shape.every((x) => integer(x) && x <= 4096) &&
      positive(m.posting_m) &&
      m.posting_m <= 120,
  );
  assert.ok(
    positive(m.sigma_stable_mmyr) &&
      positive(m.hotspot_rule.threshold_mmyr) &&
      integer(m.hotspot_rule.min_cluster_pixels) &&
      m.hotspot_rule.min_cluster_pixels >= 25 &&
      m.hotspot_rule.threshold_mmyr >= 1 &&
      m.hotspot_rule.threshold_mmyr <= 100 &&
      label(m.hotspot_rule.threshold_basis) &&
      m.hotspot_rule.connectivity.startsWith("8-connected"),
  );
  for (const [bins, n] of [
    [m.velocity_bins, 7],
    [m.uncertainty_bins, 5],
  ]) {
    assert.equal(bins.length, n);
    assert.equal(bins[0].min, n === 7 ? null : 0);
    assert.equal(bins.at(-1).max, null);
    for (const [i, b] of bins.entries()) {
      assert.ok(
        label(b.label) && label(b.plainLabel) && /^#[0-9a-f]{6}$/i.test(b.hex),
        "Invalid legend",
      );
      if (i < n - 1)
        assert.ok(
          Number.isFinite(b.max) &&
            b.max === bins[i + 1].min &&
            (b.min === null || b.max > b.min),
          "Non-contiguous bins",
        );
    }
  }
  assert.deepEqual(
    m.release_assets.map((a) => a.filename),
    bands,
  );
  assert.ok(
    new Set(supplements.map((a) => a.filename)).size === supplements.length,
  );
  for (const a of [...m.release_assets, ...supplements]) {
    assert.ok([...bands, "grid.json", "hotspots.geojson"].includes(a.filename));
    assert.ok(!supplements.includes(a) || !bands.includes(a.filename));
    assert.ok(
      digest(a.sha256) &&
        integer(a.size_bytes) &&
        a.size_bytes <= 128 * 1024 * 1024 &&
        label(a.license),
      "Invalid asset integrity metadata",
    );
    assert.equal(
      a.url,
      "https://github.com/YashMishra9/Dhara--Drishti/releases/download/" +
        dataset +
        "/" +
        a.filename,
    );
    if (bands.includes(a.filename)) {
      assert.equal(a.crs, "EPSG:" + epsg);
      assert.ok(
        label(a.id) && label(a.units) && label(a.label),
        "Missing band metadata",
      );
    }
  }
}
export function validateSupplement(entry, name, data) {
  const m = entry.meta,
    bounds = m.wgs84_bounds;
  assert.equal(data.city_id, m.city_id);
  assert.equal(data.run_id, m.run_id);
  if (name === "grid.json") {
    assert.deepEqual(data.dates, entry.dates);
    assert.ok(
      positive(data.cell_size_approx_m) &&
        positive(data.radius_hint_m) &&
        data.series_scale === 0.1,
    );
    assert.ok(
      data.cells.length &&
        data.cells.every(
          (c) =>
            c.length === 13 &&
            within(bounds, c[0], c[1]) &&
            integer(c[2]) &&
            c.slice(3, 11).every(Number.isFinite) &&
            c[9] >= 0 &&
            c[10] >= 0 &&
            c[10] <= 1 &&
            label(c[11]) &&
            c[12].length === entry.dates.length &&
            c[12].every((v) => v === null || Number.isSafeInteger(v)),
        ),
      "Invalid block history",
    );
  } else {
    assert.equal(data.type, "FeatureCollection");
    for (const feature of data.features) {
      const { geometry: g, properties: p } = feature;
      assert.ok(
        g.type === "Polygon" &&
          g.coordinates.flat().every(([x, y]) => within(bounds, x, y)) &&
          booleanValid(feature) &&
          !kinks(feature).features.length,
        "Invalid hotspot polygon",
      );
      assert.ok(
        /^[A-Za-z0-9_-]+$/.test(p.hotspot_id) &&
          ["subsidence_los", "uplift_los"].includes(p.class) &&
          integer(p.pixel_count) &&
          p.pixel_count >= m.hotspot_rule.min_cluster_pixels &&
          p.median_std_mmyr >= 0 &&
          p.median_tcoh >= 0 &&
          p.median_tcoh <= 1 &&
          (p.class === "subsidence_los" ? -1 : 1) * p.peak_vel_mmyr >
            m.hotspot_rule.threshold_mmyr &&
          positive(p.area_km2) &&
          [
            p.median_vel_mmyr,
            p.peak_vel_mmyr,
            p.mean_vel_mmyr,
            p.median_std_mmyr,
            p.median_tcoh,
          ].every(Number.isFinite),
        "Invalid cluster",
      );
    }
  }
}
