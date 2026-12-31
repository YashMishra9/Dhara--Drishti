import type { Measurement } from "../../components/deformation/spatial";

export function coordinates(text: string) {
  const match = text.match(
    /(?:^|\s|\()(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)(?!\d)/,
  );
  if (!match) return;
  const lat = Number(match[1]),
    lon = Number(match[2]);
  if (Math.abs(lat) > 90 || Math.abs(lon) > 180) throw Error("coordinates");
  return [lon, lat];
}
export async function lookup(
  city: string,
  point: number[],
  signal: AbortSignal,
) {
  const worker = new Worker(
    new URL("../../components/deformation/native.worker.ts", import.meta.url),
  );
  const deadline = AbortSignal.any([signal, AbortSignal.timeout(15000)]);
  try {
    return await new Promise<Measurement>((resolve, reject) => {
      deadline.throwIfAborted();
      deadline.onabort = () => reject(Error("lookup"));
      worker.onerror = () => reject(Error("lookup"));
      worker.onmessage = ({ data }) =>
        data.error ? reject(Error("lookup")) : resolve(data.result);
      worker.postMessage({
        city,
        id: 1,
        geometry: { type: "Point", coordinates: point },
      });
    });
  } finally {
    deadline.onabort = null;
    worker.terminate();
  }
}
