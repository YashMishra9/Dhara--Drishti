import { analyze, clusters, type Grid, type Shape } from "./spatial";
import { nativeRoot, releaseFor, type Release } from "../../lib/data/releases";
let release: Release;
async function sha256(buf: ArrayBuffer) {
  const digest = Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", buf)),
    (x) => x.toString(16).padStart(2, "0"),
  ).join("");
  return digest;
}
let grid: Grid | undefined;
const cache = new Map<string, Float32Array>();
async function fetchGrid() {
  if (grid) return grid;
  const res = await fetch(nativeRoot(release) + "index.json");
  if (!res.ok) throw Error("Missing index");
  const bytes = await res.arrayBuffer();
  if ((await sha256(bytes)) !== release.indexHash)
    throw Error("Unverified tile index");
  const info: Grid = JSON.parse(new TextDecoder().decode(bytes));
  if (
    (info.epsg ?? 32643) !== release.meta.source_crs_epsg ||
    info.hashes.join() !==
      release.meta.release_assets.map((a) => a.sha256).join()
  )
    throw Error("Stale release");
  return (grid = info);
}
async function getTile(key: string) {
  const g = await fetchGrid();
  const hash = g.tiles[key];
  const cached = cache.get(hash);
  if (cached) return cached;
  const res = await fetch(nativeRoot(release) + hash + ".bin", {
    cache: "force-cache",
  });
  if (!res.ok) throw Error("Tile missing");
  const buf = await res.arrayBuffer();
  const digest = await sha256(buf);
  if (digest !== hash || buf.byteLength % 16)
    throw Error("Tile digest mismatch");
  const data = new Float32Array(buf);
  cache.set(hash, data);
  return data;
}
async function identify(g: Grid, threshold: number, minimum: number) {
  const field = new Float32Array(g.width * g.height).fill(NaN);
  const keys = Object.keys(g.tiles);
  await Promise.all(
    Array.from({ length: 4 }, async () => {
      while (keys.length) {
        const key = keys.pop()!;
        const data = await getTile(key),
          idx = new Uint32Array(data.buffer);
        const [tx, ty] = key.split("-").map(Number);
        for (let i = 0; i < data.length; i += 4) {
          const x = tx * g.edge + (idx[i] % g.edge),
            y = ty * g.edge + Math.floor(idx[i] / g.edge);
          field[y * g.width + x] = data[i + 1];
        }
      }
    }),
  );
  return clusters(g, field, threshold, minimum);
}
self.onmessage = async ({
  data,
}: {
  data: {
    city: string;
    id: number;
    geometry?: Shape;
    threshold: number;
    minimum: number;
  };
}) => {
  try {
    const requested = releaseFor(data.city);
    if (!requested || (release && requested !== release))
      throw Error("Wrong release");
    release = requested;
    const g = await fetchGrid();
    const result = data.geometry
      ? await analyze(g, data.geometry, getTile)
      : await identify(g, data.threshold, data.minimum);
    self.postMessage({ id: data.id, result });
  } catch {
    self.postMessage({
      id: data.id,
      error: "Verified native data unavailable. Check connectivity and retry.",
    });
  }
};
