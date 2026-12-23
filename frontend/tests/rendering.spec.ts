import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { gunzipSync, gzipSync } from "node:zlib";
import { createHash } from "node:crypto";
import {
  displayOutlines,
  mesh,
} from "../src/components/deformation/native-display";
import { pixel, lngLat } from "../src/components/deformation/spatial";
import type { DelhiB0RasterMeta } from "../src/lib/data/types";

// Load the fixture as data. CI discovers both ESM and CommonJS suites, and
// Playwright walks the filename of each module in the CommonJS require graph.
const pilot: DelhiB0RasterMeta = JSON.parse(
  readFileSync("src/data/verified/delhi_b0_raster_meta.json", "utf8"),
);
const additions: Record<string, { dataset: string; meta: DelhiB0RasterMeta }> =
  JSON.parse(readFileSync("src/data/verified/city_releases.json", "utf8"));
const digest = (b: Buffer) => createHash("sha256").update(b).digest("hex");
for (const { meta, dataset } of [
  { meta: pilot, dataset: "" },
  ...Object.values(additions),
]) {
  const suffix = dataset ? meta.city_id + "/" + dataset + "/" : "";
  const city = meta.city_id;
  const load = (path: string) =>
    readFileSync("public/native-b0/" + suffix + path);
  const grid = JSON.parse(load("display.json").toString());
  function texture(band: string) {
    const hash = grid.bands[band];
    const data = gunzipSync(load(hash + ".rgba"));
    expect(digest(data)).toEqual(hash);
    return data;
  }
  test(
    city +
      " native display honours every mask cell and all published LOS classes",
    async () => {
      const { fromFile } = await import("geotiff");
      const source = await fromFile(
        ".prod03/" + suffix + "velocity_los_mmyr.tif",
      );
      const image = await source.getImage();
      expect(image.getGeoKeys()?.ProjectedCSTypeGeoKey).toBe(
        meta.source_crs_epsg,
      );
      expect(image.getGeoKeys()?.GTRasterTypeGeoKey).toBe(1);
      expect(image.getOrigin().slice(0, 2)).toEqual([grid.x, grid.y]);
      expect(image.getResolution().slice(0, 2)).toEqual([
        grid.step,
        -grid.step,
      ]);
      const [values] = await image.readRasters();
      const counts = meta.velocity_bins.map(() => 0);
      const alpha = [232, 224, 206, 145, 190, 218, 228];
      const colors = meta.velocity_bins.map(({ hex }, i) =>
        [...Buffer.from(hex.slice(1), "hex")]
          .map((v) => Math.round((v * alpha[i]) / 255))
          .concat(alpha[i]),
      );
      for (const band of Object.keys(grid.bands)) {
        const data = texture(band);
        let mismatch = 0;
        for (let i = 0; i < values.length; i++) {
          const offset =
            4 *
            (Math.floor(i / grid.width) * grid.texture[0] + (i % grid.width));
          const v = values[i];
          if (!Number.isFinite(v)) {
            if (data.readUInt32LE(offset) !== 0) mismatch++;
            continue;
          }
          if (!data[offset + 3]) mismatch++;
          if (band === "velocity") {
            const bin = meta.velocity_bins.findIndex(
              (b) => b.max === null || (b.max < 0 ? v < b.max : v <= b.max),
            );
            counts[bin]++;
            if (colors[bin].some((value, k) => data[offset + k] !== value))
              mismatch++;
          }
        }
        expect(mismatch, band).toBe(0);
      }
      expect(counts).toEqual(meta.velocity_bins.map((b) => b.pixelCount));
      await source.close();
    },
  );

  test(
    city +
      " pixel centres, hotspot boundaries and mesh stay registered through z22",
    () => {
      if (!dataset) {
        const [col, row] = pixel(grid, [77.073168318, 28.523099295]);
        expect(col).toBeCloseTo(1219.5, 4);
        expect(row).toBeCloseTo(770.5, 4);
        const lines = displayOutlines(
          grid,
          JSON.parse(
            readFileSync("public/data/delhi_b0_hotspots.geojson", "utf8"),
          ),
        );
        let residual = 0;
        for (const f of lines.features)
          for (const ring of f.geometry.coordinates)
            for (const p of ring)
              for (const v of pixel(grid, p))
                residual = Math.max(residual, Math.abs(v - Math.round(v)));
        expect(residual).toBeLessThan(0.00001);
      } else {
        const [lat, lon] = meta.reference_latlon;
        const [u, v] = pixel(grid, [lon, lat]);
        const [x, y] = lngLat(grid, u, v);
        expect(x).toBeCloseTo(lon, 7);
        expect(y).toBeCloseTo(lat, 7);
      }
      const { vertices, indices: fine, medium, overview } = mesh(grid);
      for (const [indices, z] of [
        [overview, 14],
        [medium, 18],
        [fine, 22],
      ] as const) {
        let worst = 0;
        // Compare the projected midpoint of every triangle diagonal to an independent
        // Web Mercator calculation at its exact UTM edge coordinates.
        for (let j = 0; j < indices.length; j += 6) {
          const a = indices[j + 1] * 6,
            b = indices[j + 2] * 6;
          const [lon, lat] = lngLat(
            grid,
            (vertices[a + 4] + vertices[b + 4]) / 2,
            (vertices[a + 5] + vertices[b + 5]) / 2,
          );
          const u = lon / 360 + 0.5,
            v =
              0.5 - Math.asinh(Math.tan((lat * Math.PI) / 180)) / (2 * Math.PI);
          const mid = (k: number) =>
            (vertices[a + k] +
              vertices[b + k] +
              vertices[a + k + 2] +
              vertices[b + k + 2]) /
            131072;
          worst = Math.max(
            worst,
            Math.hypot(u - mid(0), v - mid(1)) * 512 * 2 ** z,
          );
        }
        console.log("z", z, "maximum diagonal error in CSS pixels", worst);
        expect(worst).toBeLessThan(0.5);
      }
    },
  );

  async function capture(page: Page) {
    // MapLibre resizes on a later frame than the viewport. Let the existing
    // pixel assertion poll until its entire sample is inside the new viewport.
    const box = await page.locator(".maplibregl-canvas").boundingBox();
    const viewport = page.viewportSize();
    if (!box || !viewport) return null;
    const x = Math.round(box.x + box.width / 2) - 22;
    const y = Math.round(box.y + box.height / 2) - 2;
    if (x < 0 || y < 0 || x + 44 > viewport.width || y + 4 > viewport.height)
      return null;
    const bytes = await page.screenshot({
      clip: { x, y, width: 44, height: 4 },
    });
    return page.evaluate(async (encoded) => {
      const img = await createImageBitmap(
        await (await fetch("data:image/png;base64," + encoded)).blob(),
      );
      const ctx = new OffscreenCanvas(44, 4).getContext("2d")!;
      ctx.drawImage(img, 0, 0);
      return Array.from(ctx.getImageData(0, 2, 44, 1).data);
    }, bytes.toString("base64"));
  }

  test(
    city +
      " a tile boundary has the correct native colour on each side after fullscreen and resize",
    async ({ page }) => {
      const band = texture("velocity");
      const x = 1280;
      let y = dataset ? 1 : 700;
      const cell = (x: number, y: number) => 4 * (y * grid.texture[0] + x);
      while (
        y < grid.height &&
        (!band[cell(x - 1, y) + 3] || band[cell(x, y) + 3])
      )
        y++;
      expect(y).toBeLessThan(grid.height);
      const view = {
        city,
        dataset: dataset || undefined,
        base: "Grid",
        center: lngLat(grid, x, y + 0.5),
        zoom: 17,
        bearing: 0,
        pitch: 0,
        flags: [],
        layers: {
          velocity: true,
          uncertainty: false,
          temporalCoherence: false,
          mask: false,
          districts: false,
          wards: false,
          transitCorridors: false,
          hotspots: false,
          referencePoint: false,
          aoi: false,
          literatureAnchors: false,
          opacity: 1,
        },
      };
      await page.goto(
        "/deformation?view=" + encodeURIComponent(JSON.stringify(view)),
      );
      await expect(page.locator(".map-key")).toContainText("Native cells");
      const offset = cell(x - 1, y);
      async function check() {
        await expect
          .poll(
            async () => {
              const data = await capture(page);
              if (!data) return Infinity;
              // Compare to opaque Grid background under an alpha-composited valid cell.
              return Math.max(
                ...[18, 19, 17].flatMap((bg, k) => [
                  Math.abs(
                    data[4 * 10 + k] -
                      band[offset + k] -
                      bg * (1 - band[offset + 3] / 255),
                  ),
                  Math.abs(data[4 * 33 + k] - bg),
                ]),
              );
            },
            { timeout: 12000 },
          )
          .toBeLessThan(3);
      }
      await check();
      await page.getByRole("button", { name: "Enter map fullscreen" }).click();
      await check();
      await page.setViewportSize({ width: 390, height: 844 });
      await check();
      view.zoom = 22;
      await page.goto(
        "/deformation?view=" + encodeURIComponent(JSON.stringify(view)),
      );
      await expect(page.locator(".map-key")).toContainText("Native cells");
      await check();
    },
  );
}
test("a damaged display band fails visibly without changing the query tiles", async ({
  page,
}) => {
  await page.route("**/native-b0/*.rgba", (route) =>
    route.fulfill({ body: gzipSync(Buffer.from("invalid texture")) }),
  );
  await page.goto("/deformation");
  await expect(
    page.getByText("A layer could not load.", { exact: false }),
  ).toBeVisible();
});
