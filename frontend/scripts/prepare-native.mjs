// Build only from the published, masked B0 release. Never fetch raw SAR.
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
