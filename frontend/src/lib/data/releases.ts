import pilot from "../../data/verified/delhi_b0_raster_meta.json";
import reviews from "../../data/verified/release_reviews.json";
import registered from "../../data/verified/city_releases.json";
import type { DelhiB0RasterMeta, ReleaseAssetDef } from "./types";

export type Release = {
  meta: DelhiB0RasterMeta;
  dataset: string;
  indexHash: string;
  config_hash?: string;
  manifest_sha256?: string;
  displayHash: string;
  pair_count: number;
  dates?: string[];
  supplements?: (Pick<
    ReleaseAssetDef,
    "filename" | "url" | "size_bytes" | "sha256" | "license"
  > & { label?: string })[];
};
// prepare-native verifies the manifest before build. JSON imports widen coordinate tuples to number[].
// Review decisions apply to an exact release. Keep the published source metadata unchanged.
export const additions = Object.fromEntries(
  Object.entries(registered as unknown as Record<string, Release>).map(
    ([city, release]) => {
      const review = (reviews as Record<string, string>)[release.dataset];
      return [
        city,
        review
          ? {
              ...release,
              meta: {
                ...release.meta,
                validation_disclaimer:
                  review + " " + release.meta.validation_disclaimer,
              },
            }
          : release,
      ];
    },
  ),
) as Record<string, Release>;
export const delhiRelease: Release = {
  meta: pilot as DelhiB0RasterMeta,
  dataset: "ph04-b0-delhi-v1",
  pair_count: 230,
  indexHash: "c189d6cb6c2c4a0d48248376c1915c99c448b2a6ed3274002b4364539691b28c",
  displayHash:
    "2f27292e06b9de913f95d138ae786e3960abb89af6f24f66ebfb567ee733801f",
};
export function releaseFor(city?: string): Release | undefined {
  if (city === pilot.city_id) return delhiRelease;
  if (city && Object.hasOwn(additions, city)) return additions[city];
}
export { nativeRoot, supplement, checkedJson } from "./release-assets";
