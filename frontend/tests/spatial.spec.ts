import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import {
  analyze,
  clusters,
  describe,
  lngLat,
  point,
  polygon,
  readCoordinates,
  readGeometry,
  rect,
  type Grid,
  type XY,
} from "../src/components/deformation/spatial";

const g: Grid = JSON.parse(readFileSync("public/native-b0/index.json", "utf8"));
const tile = async (key: string) => {
  const b = readFileSync("public/native-b0/" + g.tiles[key] + ".bin");
  return new Float32Array(b.buffer, b.byteOffset, b.byteLength / 4);
};
test("native sample records match four source bands and published hotspot rule", async () => {
  const { fromFile } = await import("geotiff");
  const field = new Float32Array(g.width * g.height).fill(NaN);
  const sample: number[][] = [];
  for (const key of Object.keys(g.tiles)) {
    const a = await tile(key),
      indices = new Uint32Array(a.buffer, a.byteOffset, a.length);
    const [u, v] = key.split("-").map(Number);
    for (let i = 0; i < a.length; i += 4) {
      const x = u * g.edge + (indices[i] % g.edge),
        y = v * g.edge + Math.floor(indices[i] / g.edge);
      field[y * g.width + x] = a[i + 1];
      if (!i) sample.push([x, y, ...a.slice(i + 1, i + 4), 1]);
    }
  }
  for (const [i, band] of [
    "velocity_los_mmyr",
    "velocity_std_mmyr",
    "temporal_coherence",
    "quality_mask",
  ].entries()) {
    const source = await fromFile(".prod03/" + band + ".tif");
    const [data] = await (await source.getImage()).readRasters();
    for (const row of sample)
      expect(row[2 + i]).toBe(data[row[1] * g.width + row[0]]);
    await source.close();
  }
  const groups = clusters(g, field, 11.4707, 25);
  expect(groups.length).toBe(49);
  expect(groups.filter((c) => c.sign < 0)).toHaveLength(24);
  const neg = groups.find((c) => c.sign < 0)!;
  expect(neg.count).toBe(1895);
  expect(neg.mean).toBeCloseTo(-38.47, 2);
  const peak = await analyze(g, point(neg.center), tile);
  expect(peak.velocity?.mean).toBe(neg.peak);
  expect(neg.center[0]).toBeCloseTo(77.073168318, 6);
  expect(neg.center[1]).toBeCloseTo(28.523099295, 6);
});
test("standalone native results match the API and report acceptance geometries", async () => {
  const peak = await analyze(g, point([77.07316832, 28.52309929]), tile);
  expect(peak.velocity?.mean).toBe(-83.9215087890625);
  const region = await analyze(
    g,
    polygon([
      [77.061, 28.515],
      [77.081, 28.526],
      [77.064, 28.53],
    ]),
    tile,
  );
  expect(region).toMatchObject({
    valid: 217,
    inside: 969,
    velocity: { mean: -43.24241941865139, median: -58.73765563964844 },
  });
});

test("synthetic equal weighting, masking, holes, zero, outside and distribution", async () => {
  const local = {
    ...g,
    width: 3,
    height: 3,
    edge: 3,
    tiles: { "0-0": "fixture" },
  };
  const at = (x: number, y: number) => lngLat(local, x, y);
  const data = new Float32Array(32),
    idx = new Uint32Array(data.buffer);
  [0, 1, 2, 3, 4, 5, 6, 7].forEach((i) => {
    idx[i * 4] = i;
    data[i * 4 + 1] = i;
  });
  const load = async () => data;
  const result = await analyze(local, rect(at(0, 0), at(3, 3)), load);
  expect(result.total).toBe(9);
  expect(result.coverage).toBeCloseTo(800 / 9);
  expect(result.velocity).toMatchObject({
    mean: 3.5,
    median: 3.5,
    min: 0,
    max: 7,
    p95: expect.closeTo(6.65),
    sd: expect.closeTo(Math.sqrt(5.25)),
  });
  expect(result.velocity?.histogram.reduce((a, b) => a + b)).toBe(8);
  const hole = readGeometry({
    type: "Polygon",
    coordinates: [
      ...rect(at(0, 0), at(3, 3)).coordinates,
      ...rect(at(1, 1), at(2, 2)).coordinates,
    ],
  });
  expect((await analyze(local, hole, load)).valid).toBe(7);
  expect((await analyze(local, point(at(0.5, 0.5)), load)).velocity?.mean).toBe(
    0,
  );
  expect((await analyze(local, point(at(2.5, 2.5)), load)).velocity).toBeNull();
  expect((await analyze(local, point(at(-1, 1)), load)).status).toBe(
    "Outside raster",
  );
  expect(describe([])).toBeNull();
});
test("input validation", () => {
  expect(readCoordinates("28.6, 77")).toEqual([77, 28.6]);
  for (const s of ["", ",", "90,77", "1,Infinity", "28,200"])
    expect(() => readCoordinates(s)).toThrow();
  for (const v of [
    { type: "FeatureCollection", features: [] },
    polygon([
      [77, 28],
      [77.1, 28.1],
      [77, 28.1],
      [77.1, 28],
    ] as XY[]),
    { ...point([77, 28]), crs: {} },
  ])
    expect(() => readGeometry(v)).toThrow();
});
