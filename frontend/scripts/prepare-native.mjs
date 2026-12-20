// Build only from the published, masked B0 release. Never fetch raw SAR.
import { gzipSync } from "node:zlib";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile, rm } from "node:fs/promises";
import { fromArrayBuffer } from "geotiff";
import assert from "node:assert/strict";

import proj4 from "proj4";
import { join } from "node:path";
import { rename } from "node:fs/promises";
import { validateRelease, validateSupplement } from "./city-release.mjs";

const registry = "src/data/verified/city_releases.json";
const entries = JSON.parse(await readFile(registry, "utf8"));
const register = process.argv[2] === "--register";
if (register) {
  const candidate = JSON.parse(await readFile(process.argv[3], "utf8"));
  // Cross-check MOD-09 independently. Never follow local paths in its artifacts object.
  const source = await readFile(process.argv[4]);
  const bundle = JSON.parse(source.toString("utf8"));
  const m = candidate.meta;
  for (const key of [
    "city_id",
    "run_id",
    "experiment_id",
    "epoch_count",
    "epoch_start",
    "epoch_end",
    "units",
    "phase_sign_convention",
    "reference_latlon",
    "validation_grade",
    "validation_disclaimer",
  ]) {
    assert.deepEqual(m[key], bundle[key], "map_manifest.json mismatch: " + key);
  }
  assert.equal(bundle.geometry, "LOS");
  assert.equal(bundle.crs_epsg, m.source_crs_epsg);
  assert.deepEqual(bundle.shape, m.source_shape);
  assert.equal(bundle.valid_pixel_count, candidate.valid_pixels);
  assert.equal(bundle.total_pixel_count, m.source_shape[0] * m.source_shape[1]);
  assert.match(bundle.config_hash, /^[0-9a-f]{64}$/);
  candidate.config_hash = bundle.config_hash;
  candidate.manifest_sha256 = createHash("sha256").update(source).digest("hex");
  candidate.transform = bundle.transform;
  validateRelease(candidate);
  const city = candidate.meta.city_id;
  const previous = entries[city];
  const built = await prepare(candidate.meta, candidate);
  if (previous?.dataset === built.dataset)
    assert.deepEqual(built, previous, "Use a new immutable release tag");
  const dest = "public/native-b0/" + city + "/" + built.dataset;
  if (previous?.dataset !== built.dataset) {
    await mkdir("public/native-b0/" + city, { recursive: true });
    await rename(".prod03/" + city + "/" + built.dataset + "/pending", dest);
  }
  entries[city] = built;
  await writeFile(registry + ".tmp", JSON.stringify(entries, null, 2) + "\n");
  await rename(registry + ".tmp", registry);
} else {
  await prepare(
    JSON.parse(
      await readFile("src/data/verified/delhi_b0_raster_meta.json", "utf8"),
    ),
  );
  for (const [city, entry] of Object.entries(entries)) {
    validateRelease(entry);
    assert.equal(city, entry.meta.city_id);
    const expected = structuredClone(entry);
    assert.deepEqual(
      await prepare(entry.meta, entry),
      expected,
      "Release changed",
    );
  }
}
async function prepare(meta, extra) {
  const suffix = extra ? "/" + meta.city_id + "/" + extra.dataset : "";
  const dest = "public/native-b0" + suffix;
  const out = register ? ".prod03" + suffix + "/pending" : dest;
  const cache = ".prod03" + suffix;
  const edge = 256;
  const sha = (data) => createHash("sha256").update(data).digest("hex");
  await mkdir(cache, { recursive: true });
  await mkdir(out, { recursive: true });
  await rm(out + "/index.json", { force: true });

  async function load(name) {
    const asset = meta.release_assets.find((a) => a.filename === name + ".tif");
    return decode(await verifiedBytes(asset), name);
  }
  async function verifiedBytes(asset) {
    const path = join(cache, asset.filename);
    let bytes = await readFile(path).catch((error) => {
      if (error.code !== "ENOENT") throw error;
      return null;
    });
    if (register && bytes)
      assert.equal(sha(bytes), asset.sha256, asset.filename + " SHA-256");
    if (!bytes || sha(bytes) !== asset.sha256) {
      if (extra?.meta.validation_grade === "TEST")
        throw Error("Synthetic fixtures must stay offline");
      // Retry a transient connection timeout once, before checking immutable bytes.
      const request = () =>
        fetch(asset.url, { signal: AbortSignal.timeout(60000) });
      const response = await request().catch((error) => {
        if (error.cause?.code !== "UND_ERR_CONNECT_TIMEOUT") throw error;
        return request();
      });
      if (!response.ok)
        throw new Error("Release asset unavailable: " + response.status);
      bytes = Buffer.from(await response.arrayBuffer());
      assert.equal(sha(bytes), asset.sha256, asset.filename + " SHA-256");
      await writeFile(path, bytes);
    }
    assert.equal(bytes.length, asset.size_bytes);
    return bytes;
  }
  async function decode(bytes, name) {
    const image = await (
      await fromArrayBuffer(
        bytes.buffer.slice(
          bytes.byteOffset,
          bytes.byteOffset + bytes.byteLength,
        ),
      )
    ).getImage();
    assert.equal(
      image.getGeoKeys().ProjectedCSTypeGeoKey,
      meta.source_crs_epsg,
    );
    assert.equal(image.getGeoKeys().GTRasterTypeGeoKey, 1);
    const [x, y] = image.getOrigin();
    const [dx, dy] = image.getResolution();
    assert.ok(dx > 0 && dy === -dx);
    const grid = {
      x,
      y,
      step: dx,
      width: image.getWidth(),
      height: image.getHeight(),
    };
    assert.equal(image.getSamplesPerPixel(), 1);
    if (extra)
      assert.deepEqual(
        [image.getHeight(), image.getWidth()],
        meta.source_shape,
        "Unexpected image shape",
      );
    assert.ok(
      !image.fileDirectory.ModelTransformation,
      "Expected north-up pixel grid",
    );
    const [values] = await image.readRasters();
    if (extra) {
      const mask = name === "quality_mask";
      assert.ok(
        mask ? values instanceof Uint8Array : values instanceof Float32Array,
        "Expected uint8 mask and float32 LOS bands",
      );
      const nodata = image.getGDALNoData();
      if (nodata != null)
        assert.ok(
          mask ? nodata === 255 : Number.isNaN(nodata),
          "Unexpected NoData encoding",
        );
    }
    return { grid, values };
  }

  const [v, s, c, m] = await Promise.all(
    [
      "velocity_los_mmyr",
      "velocity_std_mmyr",
      "temporal_coherence",
      "quality_mask",
    ].map(load),
  );
  const g = v.grid;
  for (const source of [s, c, m]) assert.deepEqual(source.grid, g);
  assert.deepEqual([g.height, g.width], meta.source_shape);
  if (extra) {
    assert.ok(Math.abs(g.step - meta.posting_m) < 0.0001, "Posting mismatch");
    assert.ok(
      g.width <= 4096 && g.height <= 4096 && g.width * g.height <= 12000000,
      "Oversize native texture",
    );
    assert.deepEqual(
      extra.transform,
      [g.step, 0, g.x, 0, -g.step, g.y],
      "MOD-09 affine mismatch",
    );
    const utm = proj4(
      "EPSG:4326",
      "+proj=utm +zone=" +
        (meta.source_crs_epsg - 32600) +
        " +datum=WGS84 +units=m +no_defs",
    );
    const corners = [
      [0, 0],
      [g.width, 0],
      [g.width, g.height],
      [0, g.height],
    ].map(([x, y]) => utm.inverse([g.x + x * g.step, g.y - y * g.step]));
    const xs = corners.map((c) => c[0]),
      ys = corners.map((c) => c[1]);
    meta.wgs84_coordinates_quad = corners;
    meta.wgs84_bounds = [
      Math.min(...xs),
      Math.min(...ys),
      Math.max(...xs),
      Math.max(...ys),
    ];
    const [rx, ry] = utm.forward([...meta.reference_latlon].reverse());
    const col = Math.floor((rx - g.x) / g.step),
      row = Math.floor((g.y - ry) / g.step);
    assert.ok(
      col >= 0 &&
        row >= 0 &&
        col < g.width &&
        row < g.height &&
        m.values[row * g.width + col] === 1,
      "Reference outside valid grid",
    );
  }
  const tiles = {};
  let valid = 0;
  const velocities = [],
    sigmas = [],
    coherences = [];
  // Each sparse record is one local row-major index followed by three float32s.
  for (let top = 0; top < g.height; top += edge)
    for (let left = 0; left < g.width; left += edge) {
      const data = Buffer.allocUnsafe(edge * edge * 16);
      let n = 0;
      for (let y = top; y < Math.min(top + edge, g.height); y++)
        for (let x = left; x < Math.min(left + edge, g.width); x++) {
          const idx = y * g.width + x;
          // In this release every masked-out pixel is NoData. Reject a different validity contract.
          if (
            (m.values[idx] === 0 || m.values[idx] === 255) &&
            Number.isNaN(v.values[idx])
          )
            continue;
          if (m.values[idx] !== 1 || !Number.isFinite(v.values[idx]))
            throw Error("Inconsistent mask and velocity at index " + idx);

          if (extra) {
            assert.ok(
              Number.isFinite(s.values[idx]) &&
                s.values[idx] >= 0 &&
                c.values[idx] >= 0 &&
                c.values[idx] <= 1,
              "Invalid ancillary pixel " + idx,
            );
            velocities.push(v.values[idx]);
            sigmas.push(s.values[idx]);
            coherences.push(c.values[idx]);
          }
          data.writeUInt32LE((y - top) * edge + x - left, n);
          for (const [i, a] of [v, s, c].entries())
            data.writeFloatLE(a.values[idx], n + 4 + 4 * i);
          n += 16;
          valid++;
        }
      if (n) {
        const tile = data.subarray(0, n);
        const hash = sha(tile);
        tiles[left / edge + "-" + top / edge] = hash;
        await writeFile(out + "/" + hash + ".bin", tile);
      }
    }
  if (extra) {
    assert.ok(valid > 0, "Empty mask");
    assert.equal(valid, extra.valid_pixels, "Mask count mismatch");
    const quantile = (a, p) => {
      const pos = p * (valid - 1),
        lo = Math.floor(pos);
      return a[lo] + (a[Math.ceil(pos)] - a[lo]) * (pos - lo);
    };
    for (const a of [velocities, sigmas, coherences]) a.sort((a, b) => a - b);
    meta.summary_stats = {
      valid_pixel_count: valid,
      total_pixel_count: g.width * g.height,
      coverage_pct: (100 * valid) / (g.width * g.height),
      velocity_min_mmyr: velocities[0],
      velocity_p5_mmyr: quantile(velocities, 0.05),
      velocity_median_mmyr: quantile(velocities, 0.5),
      velocity_p95_mmyr: quantile(velocities, 0.95),
      velocity_max_mmyr: velocities.at(-1),
      velocity_std_median_mmyr: quantile(sigmas, 0.5),
      velocity_std_p95_mmyr: quantile(sigmas, 0.95),
      temporal_coherence_median: quantile(coherences, 0.5),
    };
    for (const bin of [...meta.velocity_bins, ...meta.uncertainty_bins])
      bin.pixelCount = 0;
  } else assert.equal(valid, meta.summary_stats.valid_pixel_count);
  const index = {
    ...g,
    ...(extra ? { epsg: meta.source_crs_epsg } : {}),
    edge,
    valid,
    tiles,
    hashes: meta.release_assets.map((a) => a.sha256),
  };
  await writeFile(out + "/index.json", JSON.stringify(index));
  console.log(
    "Verified " + meta.city_id + " B0:",
    valid,
    "pixels in",
    Object.keys(tiles).length,
    "sparse tiles",
  );

  // Display-only texture bytes. The native measurement index and floats above
  // remain the sole input to scientific queries. Pad transparent east/south
  // edges to keep 2x2 mip footprints aligned through seven overview levels.
  const width = Math.ceil(g.width / 128) * 128;
  const height = Math.ceil(g.height / 128) * 128;
  const display = {
    ...g,
    ...(extra ? { epsg: meta.source_crs_epsg } : {}),
    texture: [width, height],
    release: index.hashes,
    bands: {},
  };
  function palette(bins, alpha) {
    return bins.map(({ hex }, i) => [
      ...Buffer.from(hex.slice(1), "hex"),
      alpha[i],
    ]);
  }
  const velocity = palette(
    meta.velocity_bins,
    [232, 224, 206, 145, 190, 218, 228],
  );
  const sigma = palette(meta.uncertainty_bins, [200, 205, 215, 225, 235]);
  const validMask = [110, 212, 145, 165];
  const stops = [
    [0, 68, 1, 84],
    [0.33, 49, 104, 142],
    [0.66, 53, 183, 121],
    [1, 253, 231, 37],
  ];
  function coherence(value) {
    const t = Math.max(0, Math.min(1, (value - 0.7) / 0.3));
    const i = t < 0.33 ? 0 : t < 0.66 ? 1 : 2;
    const a = stops[i],
      b = stops[i + 1],
      f = (t - a[0]) / (b[0] - a[0]);
    return [...[1, 2, 3].map((j) => Math.floor(a[j] + (b[j] - a[j]) * f)), 215];
  }
  async function render(name, source, color) {
    const data = Buffer.alloc(width * height * 4);
    for (let y = 0; y < g.height; y++)
      for (let x = 0; x < g.width; x++) {
        const j = y * g.width + x;
        if (!m.values[j] || !Number.isFinite(source.values[j])) continue;
        const rgba = color(source.values[j]);
        if (extra && (name === "velocity" || name === "uncertainty")) {
          const bins =
            name === "velocity" ? meta.velocity_bins : meta.uncertainty_bins;
          bins[(name === "velocity" ? velocity : sigma).indexOf(rgba)]
            .pixelCount++;
        }
        const offset = (y * width + x) * 4;
        for (let i = 0; i < 3; i++)
          data[offset + i] = Math.round((rgba[i] * rgba[3]) / 255);
        data[offset + 3] = rgba[3];
      }
    const hash = sha(data);
    await writeFile(out + "/" + hash + ".rgba", gzipSync(data));
    display.bands[name] = hash;
  }
  // Match the published inclusive noise floor and signed thresholds.
  await render(
    "velocity",
    v,
    (value) =>
      velocity[
        meta.velocity_bins.findIndex(
          ({ max }) => max === null || (max < 0 ? value < max : value <= max),
        )
      ],
  );
  await render(
    "uncertainty",
    s,
    (value) =>
      sigma[
        meta.uncertainty_bins.findIndex(
          ({ max }) => max === null || value < max,
        )
      ],
  );
  await render("temporalCoherence", c, coherence);
  await render("mask", m, () => validMask);
  await writeFile(out + "/display.json", JSON.stringify(display));

  if (!extra) return;
  const root = "/native-b0" + suffix + "/";
  meta.overlay_urls = {
    velocity: "",
    uncertainty: "",
    temporalCoherence: "",
    validMask: "",
    hotspotsGeojson: "",
  };
  meta.hotspot_rule.min_cluster_area_km2 =
    (meta.hotspot_rule.min_cluster_pixels * g.step * g.step) / 1e6;
  meta.hotspot_rule.subsidence_cluster_count = 0;
  meta.hotspot_rule.uplift_cluster_count = 0;
  for (const asset of extra.supplements ?? []) {
    const bytes = await verifiedBytes(asset);
    const data = JSON.parse(bytes.toString("utf8"));
    validateSupplement(extra, asset.filename, data);
    if (asset.filename === "hotspots.geojson") {
      for (const { properties: p } of data.features) {
        if (p.class === "subsidence_los")
          meta.hotspot_rule.subsidence_cluster_count++;
        else meta.hotspot_rule.uplift_cluster_count++;
      }
    }
    await writeFile(out + "/" + asset.filename, bytes);
    if (asset.filename === "hotspots.geojson")
      meta.overlay_urls.hotspotsGeojson = root + asset.filename;
  }
  return {
    ...extra,
    indexHash: sha(JSON.stringify(index)),
    displayHash: sha(JSON.stringify(display)),
  };
}
