// Build only from the published, masked B0 release. Never fetch raw SAR.
import { gzipSync } from "node:zlib";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile, rm } from "node:fs/promises";
import { fromArrayBuffer } from "geotiff";
import assert from "node:assert/strict";

const meta = JSON.parse(
  await readFile("src/data/verified/delhi_b0_raster_meta.json", "utf8"),
);
const out = "public/native-b0";
const edge = 256;
const sha = (data) => createHash("sha256").update(data).digest("hex");
await mkdir(".prod03", { recursive: true });
await mkdir(out, { recursive: true });
await rm(out + "/index.json", { force: true });

async function load(name) {
  const asset = meta.release_assets.find((a) => a.filename === name + ".tif");
  const path = ".prod03/" + asset.filename;
  let bytes = await readFile(path).catch(() => null);
  if (!bytes || sha(bytes) !== asset.sha256) {
    const response = await fetch(asset.url, {
      signal: AbortSignal.timeout(60000),
    });
    if (!response.ok)
      throw new Error("Release asset unavailable: " + response.status);
    bytes = Buffer.from(await response.arrayBuffer());
    assert.equal(sha(bytes), asset.sha256, name + " SHA-256");
    await writeFile(path, bytes);
  }
  assert.equal(bytes.length, asset.size_bytes);
  const image = await (
    await fromArrayBuffer(
      bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
    )
  ).getImage();
  assert.equal(image.getGeoKeys().ProjectedCSTypeGeoKey, 32643);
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
  const [values] = await image.readRasters();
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
const tiles = {};
let valid = 0;
// Each sparse record is one local row-major index followed by three float32s.
for (let top = 0; top < g.height; top += edge)
  for (let left = 0; left < g.width; left += edge) {
    const data = Buffer.allocUnsafe(edge * edge * 16);
    let n = 0;
    for (let y = top; y < Math.min(top + edge, g.height); y++)
      for (let x = left; x < Math.min(left + edge, g.width); x++) {
        const idx = y * g.width + x;
        // In this release every masked-out pixel is NoData. Reject a different validity contract.
        if (m.values[idx] === 0 && !Number.isFinite(v.values[idx])) continue;
        if (m.values[idx] !== 1 || !Number.isFinite(v.values[idx]))
          throw Error("Inconsistent mask and velocity at index " + idx);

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
assert.equal(valid, meta.summary_stats.valid_pixel_count);
const index = {
  ...g,
  edge,
  valid,
  tiles,
  hashes: meta.release_assets.map((a) => a.sha256),
};
await writeFile(out + "/index.json", JSON.stringify(index));
console.log(
  "Verified Delhi B0:",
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
      meta.uncertainty_bins.findIndex(({ max }) => max === null || value < max)
    ],
);
await render("temporalCoherence", c, coherence);
await render("mask", m, () => validMask);
await writeFile(out + "/display.json", JSON.stringify(display));
