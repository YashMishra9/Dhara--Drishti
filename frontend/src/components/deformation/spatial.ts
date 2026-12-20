import { booleanPointInPolygon } from "@turf/boolean-point-in-polygon";
import proj4 from "proj4";
import { area } from "@turf/area";
import { distance } from "@turf/distance";
import { kinks } from "@turf/kinks";
import { booleanValid } from "@turf/boolean-valid";
import type { Point, Polygon } from "geojson";

export type XY = [number, number];
export type Shape = Point | Polygon;
export type Grid = {
  epsg?: number; // Absent only in the pinned legacy Delhi grid.
  x: number;
  y: number;
  step: number;
  width: number;
  height: number;
  edge: number;
  tiles: Record<string, string>;
  hashes: string[];
};
export type Record3 = [number, number, number];
const projections = new Map<number, proj4.Converter>();
function projection({ epsg = 32643 }: Pick<Grid, "epsg">) {
  if (!Number.isInteger(epsg) || epsg < 32601 || epsg > 32660)
    throw Error("Unsupported grid CRS");
  if (!projections.has(epsg))
    projections.set(
      epsg,
      proj4(
        "EPSG:4326",
        "+proj=utm +zone=" + (epsg - 32600) + " +datum=WGS84 +units=m +no_defs",
      ),
    );
  return projections.get(epsg)!;
}
export function pixel(
  g: Pick<Grid, "x" | "y" | "step" | "epsg">,
  location: number[],
): XY {
  const [x, y] = projection(g).forward(location.slice());
  return [(x - g.x) / g.step, (g.y - y) / g.step];
}
export function lngLat(
  g: Pick<Grid, "x" | "y" | "step" | "epsg">,
  x: number,
  y: number,
): XY {
  return projection(g).inverse([g.x + x * g.step, g.y - y * g.step]) as XY;
}
export function point(c: XY): Point {
  return { type: "Point", coordinates: c };
}
export function polygon(c: XY[]): Polygon {
  return { type: "Polygon", coordinates: [[...c, c[0]]] };
}
export function rect([a, b]: XY, [x, y]: XY) {
  return polygon([
    [a, b],
    [x, b],
    [x, y],
    [a, y],
  ]);
}
export function validCoords(x: unknown): x is XY {
  return (
    Array.isArray(x) &&
    x.length === 2 &&
    x.every(Number.isFinite) &&
    Math.abs(x[0]) <= 180 &&
    Math.abs(x[1]) <= 85
  );
}
export function readCoordinates(s: string): XY {
  const parts = s.trim().split(/\s*,\s*|\s+/);
  const c = [Number(parts[1]), Number(parts[0])];
  if (
    parts.length !== 2 ||
    !parts.every((n) => /^[+-]?(?:\d+\.?\d*|\.\d+)$/.test(n)) ||
    !validCoords(c)
  )
    throw Error("Enter latitude (±85), longitude (±180) in decimal degrees.");
  return c;
}
export function readGeometry(raw: unknown): Shape {
  if (!raw || typeof raw !== "object" || "crs" in raw)
    throw Error("Use a WGS84 GeoJSON point or polygon.");
  if (
    "type" in raw &&
    raw.type === "FeatureCollection" &&
    "features" in raw &&
    Array.isArray(raw.features) &&
    raw.features.length === 1
  )
    return readGeometry(raw.features[0]);
  if ("type" in raw && raw.type === "Feature" && "geometry" in raw)
    return readGeometry(raw.geometry);
  const g = raw as Shape;
  if (g.type === "Point" && validCoords(g.coordinates))
    return point(g.coordinates);
  if (
    g.type !== "Polygon" ||
    !Array.isArray(g.coordinates) ||
    !g.coordinates.length ||
    !g.coordinates.every(
      (r) => Array.isArray(r) && r.length >= 4 && r.every(validCoords),
    ) ||
    g.coordinates.flat().length > 1500
  )
    throw Error(
      "Select one 2D point or closed polygon with at most 1,500 coordinates.",
    );
  const clean: Polygon = { type: "Polygon", coordinates: g.coordinates };
  const holes = clean.coordinates.slice(1);
  if (
    holes.some(
      (ring, i) =>
        !booleanPointInPolygon(
          ring[0],
          { type: "Polygon", coordinates: [clean.coordinates[0]] },
          { ignoreBoundary: true },
        ) ||
        holes.some(
          (other, j) =>
            i !== j &&
            booleanPointInPolygon(ring[0], {
              type: "Polygon",
              coordinates: [other],
            }),
        ),
    )
  )
    throw Error("Holes must lie inside the polygon without nesting.");
  if (!booleanValid(clean) || kinks(clean).features.length || !area(clean))
    throw Error("Close each ring and remove self-intersections.");
  const [origin] = clean.coordinates[0];
  if (clean.coordinates.flat().some((p) => distance(origin, p) > 180))
    throw Error("Use a study region within 180 km of its first vertex.");
  return clean;
}
export function lengthKm(c: XY[]) {
  return c.slice(1).reduce((sum, p, i) => sum + distance(c[i], p), 0);
}
export function describe(data: number[]) {
  if (!data.length) return null;
  const sorted = Float64Array.from(data).sort();
  const mean = data.reduce((a, b) => a + b, 0) / data.length;
  const q = (p: number) => {
    const x = (data.length - 1) * p;
    const lo = Math.floor(x);
    return sorted[lo] + (sorted[Math.ceil(x)] - sorted[lo]) * (x - lo);
  };
  const min = sorted[0],
    max = sorted[sorted.length - 1];
  const histogram = Array.from({ length: max === min ? 1 : 10 }, () => 0);
  for (const v of data)
    histogram[
      max === min ? 0 : Math.min(9, Math.floor(((v - min) * 10) / (max - min)))
    ]++;
  return {
    min,
    max,
    mean,
    p05: q(0.05),
    p10: q(0.1),
    median: q(0.5),
    p90: q(0.9),
    p95: q(0.95),
    sd: Math.sqrt(data.reduce((a, v) => a + (v - mean) ** 2, 0) / data.length),
    histogram,
  };
}
export type ReadTile = (key: string) => Promise<Float32Array>;
export async function analyze(g: Grid, geom: Shape, load: ReadTile) {
  const coords =
    geom.type === "Point" ? [geom.coordinates] : geom.coordinates.flat();
  const areaM2 = geom.type === "Polygon" ? area(geom) : 0;
  const length =
    geom.type === "Polygon" ? lengthKm(geom.coordinates[0] as XY[]) : 0;
  const values: number[] = [],
    sigma: number[] = [],
    coh: number[] = [];
  let total = 0,
    inside = 0;
  const positions = new Map<string, number[]>();
  // Each row uses centre inclusion and half-open edges. Count outside centres too.
  function span(y: number, start: number, end: number) {
    total += Math.max(0, end - start);
    if (y < 0 || y >= g.height) return;
    for (let x = Math.max(0, start); x < Math.min(end, g.width);) {
      const key = Math.floor(x / g.edge) + "-" + Math.floor(y / g.edge);
      const last = Math.min(end, g.width, x + g.edge - (x % g.edge));
      inside += last - x;
      const offset = (y % g.edge) * g.edge + (x % g.edge);
      const list = positions.get(key) ?? [];
      list.push(offset, offset + last - x);
      positions.set(key, list);
      x = last;
    }
  }
  // Reject remote geometries before projecting near a UTM singularity.
  const [lon, lat] = lngLat(g, g.width / 2, g.height / 2);
  const far = coords.some(
    ([x, y]) => Math.abs(x - lon) > 6 || Math.abs(y - lat) > 6,
  );
  if (!far && geom.type === "Point") {
    const [x, y] = pixel(g, geom.coordinates).map(Math.floor);
    span(y, x, x + 1);
  } else if (!far && geom.type === "Polygon") {
    const rings = geom.coordinates.map((r) => r.map((p) => pixel(g, p)));
    const ys = rings.flat().map((p) => p[1]);
    for (
      let row = Math.ceil(Math.min(...ys) - 0.5);
      row < Math.max(...ys) - 0.5;
      row++
    ) {
      const y = row + 0.5,
        xs: number[] = [];
      for (const ring of rings)
        for (let i = 1; i < ring.length; i++) {
          const [x0, y0] = ring[i - 1],
            [x1, y1] = ring[i];
          if (y0 > y !== y1 > y)
            xs.push(x0 + ((y - y0) * (x1 - x0)) / (y1 - y0));
        }
      xs.sort((a, b) => a - b);
      for (let i = 0; i + 1 < xs.length; i += 2)
        span(row, Math.ceil(xs[i] - 0.5), Math.ceil(xs[i + 1] - 0.5));
    }
  }
  for (const [key, runs] of positions) {
    if (!g.tiles[key]) continue;
    const tile = await load(key);
    const index = new Uint32Array(tile.buffer, tile.byteOffset, tile.length);
    let j = 0;
    for (let k = 0; k < runs.length; k += 2) {
      while (j < tile.length && index[j] < runs[k]) j += 4;
      while (j < tile.length && index[j] < runs[k + 1]) {
        if (Number.isFinite(tile[j + 1])) {
          values.push(tile[j + 1]);
          if (Number.isFinite(tile[j + 2])) sigma.push(tile[j + 2]);
          if (Number.isFinite(tile[j + 3])) coh.push(tile[j + 3]);
        }
        j += 4;
      }
    }
  }
  const status =
    far || (!inside && total > 0)
      ? "Outside raster"
      : !total
        ? "No pixel centres"
        : !values.length
          ? "NoData / quality mask"
          : "Measured";
  return {
    geometry: geom,
    areaM2,
    perimeterKm: length,
    status,
    total: far ? (geom.type === "Point" ? 1 : null) : total,
    inside,
    valid: values.length,
    coverage: far ? 0 : total ? (100 * values.length) / total : null,
    velocity: describe(values),
    uncertainty: describe(sigma)?.median ?? null,
    coherence: describe(coh)?.median ?? null,
  };
}
export type Measurement = Awaited<ReturnType<typeof analyze>>;

export function clusters(
  g: Grid,
  field: Float32Array,
  threshold: number,
  minimum: number,
) {
  if (
    !Number.isFinite(threshold) ||
    threshold < 1 ||
    threshold > 100 ||
    !Number.isInteger(minimum) ||
    minimum < 25
  )
    throw Error("Choose 1–100 mm/yr and at least 25 pixels.");
  const seen = new Uint8Array(field.length),
    queue = new Int32Array(field.length);
  const groups = [];
  for (let start = 0; start < field.length; start++) {
    if (seen[start] || !(Math.abs(field[start]) > threshold)) continue;
    const sign = Math.sign(field[start]);
    let n = 1;
    queue[0] = start;
    seen[start] = 1;
    for (let i = 0; i < n; i++) {
      const cell = queue[i],
        x = cell % g.width,
        y = Math.floor(cell / g.width);
      for (
        let row = Math.max(0, y - 1);
        row <= Math.min(g.height - 1, y + 1);
        row++
      )
        for (
          let col = Math.max(0, x - 1);
          col <= Math.min(g.width - 1, x + 1);
          col++
        ) {
          const j = row * g.width + col;
          if (!seen[j] && field[j] * sign > threshold) {
            seen[j] = 1;
            queue[n++] = j;
          }
        }
    }
    if (n < minimum) continue;
    const lines: XY[][] = [],
      values: number[] = [];
    let peak = start;
    for (let i = 0; i < n; i++) {
      const cell = queue[i],
        x = cell % g.width,
        y = Math.floor(cell / g.width);
      values.push(field[cell]);
      if (sign * field[cell] > sign * field[peak]) peak = cell;
      for (const [dx, dy] of [
        [0, -1],
        [0, 1],
        [1, 0],
        [-1, 0],
      ]) {
        if (
          x + dx >= 0 &&
          x + dx < g.width &&
          field[cell + dy * g.width + dx] * sign > threshold
        )
          continue;
        const a = x + Number(dx === 1),
          b = y + Number(dy === 1);
        lines.push([
          lngLat(g, a, b),
          lngLat(g, a + Math.abs(dy), b + Math.abs(dx)),
        ]);
      }
    }
    const stats = describe(values)!;
    groups.push({
      id: groups.length + 1,
      sign,
      count: n,
      areaKm2: (n * g.step * g.step) / 1e6,
      peak: field[peak],
      center: lngLat(
        g,
        (peak % g.width) + 0.5,
        Math.floor(peak / g.width) + 0.5,
      ),
      mean: stats.mean,
      median: stats.median,
      threshold,
      minimum,
      geometry: { type: "MultiLineString" as const, coordinates: lines },
    });
  }
  return groups.sort((a, b) => b.count - a.count);
}
export type Cluster = ReturnType<typeof clusters>[number];
