import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { mkdir, readFile, writeFile } from "node:fs/promises";

const metadata = (file) =>
  JSON.parse(readFileSync("src/data/verified/" + file + ".json", "utf8"));
const releases = {
  delhi_ncr: {
    meta: metadata("delhi_b0_raster_meta"),
    dataset: "ph04-b0-delhi-v1",
  },
  ...metadata("city_releases"),
};
const captures = process.env.DHARA_CITY_EVIDENCE;
const cities = Object.entries(releases);
test("workspace navigation retains the selected release and drops slow previous layers", async ({
  page,
}) => {
  test.setTimeout(150000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/dashboard?mode=advanced");
  const selector = page.getByLabel("Study region");
  for (const [city, release] of cities) {
    await selector.selectOption(city);
    for (const route of [
      "compare",
      "interferometry",
      "experiments",
      "processing",
      "data",
      "settings",
      "about",
      "dashboard",
      "deformation",
    ]) {
      const link = page.locator('aside a[href="/' + route + '"]').first();
      await link.focus();
      await page.keyboard.press("Enter");
      await expect(page).toHaveURL(new RegExp("/" + route + "(?:[?#]|$)"));
      await expect(page.getByRole("main")).toBeVisible();
      if (["dashboard", "deformation"].includes(route))
        await expect(selector).toHaveValue(city);
    }
    await expect(page.locator(".map-key")).toContainText(
      release.meta.posting_m.toFixed(1),
    );
  }
  await page.setViewportSize({ width: 768, height: 960 });
  const pattern = "**/ahmedabad/**/display.json*";
  let release;
  const delay = new Promise((resolve) => {
    release = resolve;
  });
  await page.route(pattern, async (route) => {
    await delay;
    await route.continue();
  });
  const pending = page.waitForRequest(pattern);
  await selector.selectOption("ahmedabad");
  await pending;
  const current = page.waitForResponse("**/kolkata/**/*.rgba");
  await selector.selectOption("kolkata");
  release();
  expect((await current).ok()).toBeTruthy();
  await expect(selector).toHaveValue("kolkata");
  await expect(page.locator(".maplibregl-canvas")).toHaveCount(1);
  expect(errors).toEqual([]);
});

for (const width of [1440, 390]) {
  test(
    "Published native releases, history and exports at " + width,
    async ({ page: p }) => {
      test.setTimeout(180000);
      const errors = [];
      p.on("pageerror", (e) => errors.push(e.message));
      p.on("response", (r) => {
        if (r.url().includes("/native-b0/") && !r.ok()) errors.push(r.url());
      });
      await p.setViewportSize({ width, height: width === 390 ? 844 : 900 });
      await p.goto("/deformation?mode=advanced");
      const tool = (name) =>
        p.locator(".lab-tools").getByRole("button", { name, exact: true });
      const button = (name) => p.getByRole("button", { name, exact: true });
      const panel = p.locator(".lab-panel");
      async function download(name) {
        const event = p.waitForEvent("download");
        await button(name).click();
        return readFile(await (await event).path(), "utf8");
      }
      if (captures) await mkdir(captures, { recursive: true });
      for (const [id, { meta: m, dataset }] of cities) {
        const key = p.locator(".map-key");
        await p.getByLabel("Study region").selectOption(id);
        await expect(key).toContainText(m.posting_m.toFixed(1), {
          timeout: 20000,
        });
        await expect(tool("Measure")).toBeVisible();
        await expect(button("Pin to compare")).toHaveCount(0);
        await expect(p.locator(".historical-grid")).toHaveCount(0);
        await button("Enter map fullscreen").click();
        if (captures) {
          await p.waitForTimeout(2500);
          await p.screenshot({
            path: captures + "/" + id + "-" + width + ".jpg",
            quality: 86,
          });
        }
        await tool("Measure").click();
        const [lat, lon] = m.reference_latlon;
        await p
          .getByLabel("Latitude, longitude", { exact: true })
          .fill(lat + "," + lon);
        await button("Locate").click();
        await expect(button("Pin to compare")).toBeVisible({ timeout: 15000 });
        const point = JSON.parse(await download("JSON"));
        expect(point.provenance.cityId).toEqual(id);
        expect(point.provenance.run).toEqual(m.run_id);
        expect(point.provenance.nativeCRS).toEqual("EPSG:" + m.source_crs_epsg);
        expect(point.rows[0].valid).toBe(1);
        expect(point.rows[0].geometry.coordinates).toEqual([lon, lat]);
        expect(point.history?.dates.length).toBe(m.epoch_count);
        if (id !== "delhi_ncr") {
          expect(JSON.stringify(point)).not.toContain("delhi_ncr");
          expect(point.provenance.validation).toContain(
            "B1 literature check failed",
          );
        }
        await button("Pin to compare").click();
        const geometry = {
          type: "Polygon",
          coordinates: [
            [
              [lon - 0.002, lat - 0.002],
              [lon + 0.002, lat - 0.002],
              [lon + 0.002, lat + 0.002],
              [lon - 0.002, lat + 0.002],
              [lon - 0.002, lat - 0.002],
            ],
          ],
        };
        await p.getByLabel("Import GeoJSON").setInputFiles({
          name: "region.geojson",
          mimeType: "application/geo+json",
          buffer: Buffer.from(JSON.stringify(geometry)),
        });
        await expect(panel).toContainText("Current − pinned");
        const region = JSON.parse(await download("GeoJSON"));
        expect(region.properties.dataset).toEqual(dataset);
        expect(region.properties.valid).toBeGreaterThan(0);
        expect(region.properties.total).toBeGreaterThan(
          region.properties.valid,
        );
        expect(await download("CSV")).toContain(dataset);
        if (captures)
          await writeFile(
            captures + "/" + id + "-" + width + ".json",
            JSON.stringify({ point, region }),
          );
        await tool("History").click();
        const dates = p.getByLabel("Acquisition date", { exact: true });
        await expect(dates.locator("option")).toHaveCount(m.epoch_count);
        await dates.selectOption("0");
        await expect(dates.locator("option").first()).toContainText(
          m.epoch_start,
        );
        await expect(dates.locator("option").last()).toContainText(m.epoch_end);
        await expect(p.locator(".historical-grid")).toBeAttached();
        await button("Show annual layers").click();
        if (width === 1440 && id !== "delhi_ncr") {
          await tool("Clusters").click();
          await button("Find clusters").click();
          await expect(p.getByText(/clusters found/).first()).toBeVisible({
            timeout: 25000,
          });
          if (await button("Export boundary").count()) {
            const cluster = JSON.parse(await download("Export boundary"));
            expect(cluster.properties.dataset).toBe(dataset);
            expect(cluster.geometry.type).toEqual("MultiLineString");
          }
        }
        await button("Exit map fullscreen").click();
        expect(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
      }
      expect(errors).toEqual([]);
    },
  );
}
test("Published dashboards, comparison and Ask Dhara reference the same releases", async ({
  page,
  request,
}) => {
  await page.goto("/dashboard");
  for (const [id, { meta: m }] of cities) {
    await page.getByLabel("Study region").selectOption(id);
    await expect(page.locator(".metrics")).toContainText(String(m.epoch_count));
    if (id === "delhi_ncr") continue;
    await expect(page.locator(".overview")).toContainText(
      "No independent WS-C review",
    );
    const resp = await request.post("/api/chat", {
      data: { message: id + " B0 validation" },
    });
    const { reply } = await resp.json();
    expect(reply).toContain(m.run_id);
    expect(reply).toContain("Grade C");
    expect(reply).toContain("B1 literature check failed");
    expect(reply).not.toContain("Delhi");
  }
  await page.goto("/compare");
  await expect(page.locator("main")).not.toContainText("screening epochs only");
  for (const [id, { dataset }] of cities.slice(1)) {
    const row = page.getByRole("row").filter({ hasText: dataset });
    await expect(row).toContainText("B1 literature check failed");
    await expect(row).toContainText(id);
  }
});

test("shared Kolkata block restores its own archived series", async ({
  page,
}) => {
  const { dataset, meta } = releases.kolkata;
  const { cells } = JSON.parse(
    readFileSync("public/native-b0/kolkata/" + dataset + "/grid.json", "utf8"),
  );
  const [lon, lat] = cells[0];
  const view = {
    city: "kolkata",
    dataset,
    areaId: "CELL_" + lat.toFixed(4) + "_" + lon.toFixed(4),
    center: [lon, lat],
    base: "Grid",
    zoom: 14,
    bearing: 0,
    pitch: 0,
    flags: [],
    layers: {
      velocity: true,
      uncertainty: false,
      mask: false,
      temporalCoherence: false,
      districts: false,
      wards: false,
      transitCorridors: false,
      hotspots: false,
      referencePoint: true,
      aoi: true,
      literatureAnchors: false,
      opacity: 0.8,
    },
  };
  await page.goto(
    "/deformation?mode=advanced&view=" +
      encodeURIComponent(JSON.stringify(view)),
  );
  await expect(
    page.getByText("Open History for this block’s displacement series."),
  ).toBeVisible({ timeout: 25000 });
  await expect(page.locator('a[href="#area-inspector"]:visible')).toHaveCount(
    0,
  );
  await page
    .locator(".lab-tools")
    .getByRole("button", { name: "History" })
    .click();
  await expect(page.locator(".lab-panel")).toContainText(meta.run_id);
  await expect(page.locator(".lab-panel")).toContainText(lat.toFixed(4));
});
