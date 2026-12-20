import type { Release } from "./releases";
export function nativeRoot(release: Release) {
  return release.meta.city_id === "delhi_ncr"
    ? "/native-b0/"
    : "/native-b0/" + release.meta.city_id + "/" + release.dataset + "/";
}
export function supplement(release: Release | undefined, name: string) {
  return release?.supplements?.find((a) => a.filename === name);
}
export async function checkedJson(response: Response, expected?: string) {
  if (!response.ok) throw Error("Missing product");
  const bytes = await response.arrayBuffer();
  if (
    expected &&
    Array.from(
      new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
      (n) => n.toString(16).padStart(2, "0"),
    ).join("") !== expected
  )
    throw Error("Invalid product digest");
  return JSON.parse(new TextDecoder().decode(bytes));
}
