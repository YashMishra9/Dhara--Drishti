import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const open = (p: Page, name: string) =>
  p.locator(".lab-tools").getByRole("button", { name, exact: true }).click();
const field = (p: Page) => p.getByLabel("Latitude, longitude", { exact: true });
async function shot(p: Page, name: string) {
  if (!process.env.PROD03_CAPTURE) return;
  await p.waitForTimeout(550);
  await p.screenshot({ path: "../docs/prod03/" + name + ".jpg", quality: 83 });
}
const errors: string[] = [];
test.beforeEach(async ({ page: p }) => {
  errors.length = 0;
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") console.log("console", m.text().slice(0, 120));
  });
  p.on("response", (r) => {
    if (r.status() >= 400)
      console.log("HTTP", r.status(), r.url().slice(0, 95));
  });
  await p.goto("/deformation?mode=advanced");
  await expect(p.locator(".lab-tools")).toBeVisible({ timeout: 25000 });
});
test.afterEach(() => expect(errors).toEqual([]));
test("native measurements, mask bounds, compare, edit, draw, import, download, URL", async ({
  page: p,
}) => {
  await open(p, "Measure");
  await field(p).fill("28,190");
  await button(p, "Locate").click();
  const panel = p.locator(".lab-panel");
  await expect(panel).toContainText("decimal degrees");
  await field(p).fill("28.52309929,77.07316832");
  await button(p, "Locate").click();
  await expect(panel).toContainText("-83.92");
  await button(p, "Pin to compare").click();
  await field(p).fill("28.61864281,77.03276062");
  await button(p, "Locate").click();
  await expect(panel).toContainText("Current − pinned");
  await button(p, "Clear").click();
  await field(p).fill("28,77");
  await button(p, "Locate").click();
  await expect(panel).toContainText("Outside raster");
  await button(p, "Polygon").click();
  for (const v of ["28.515,77.061", "28.525,77.081", "28.53,77.064"]) {
    await field(p).fill(v);
    await field(p).press("Enter");
  }
  await button(p, "Finish polygon").click();
  await expect(p.locator(".bins")).toBeVisible();
  await p.getByLabel("Edit vertex").selectOption("1");
  await field(p).fill("28.526,77.081");
  await field(p).press("Enter");
  await expect(p.locator(".bins")).toBeVisible();
  const file = p.waitForEvent("download");
  await button(p, "GeoJSON").click();
  const path = await (await file).path();
  const selected = JSON.parse(await readFile(path, "utf8"));
  expect(selected.geometry.coordinates[0][1]).toEqual([77.081, 28.526]);
  expect(selected.properties.valid).toBeGreaterThan(0);
  await button(p, "Clear").click();
  await p.getByLabel("Import GeoJSON").setInputFiles(path);
  await expect(p.locator(".bins")).toBeVisible();
  await p.locator(".bins").scrollIntoViewIfNeeded();
  await shot(p, "region");
  await open(p, "Share");
  await button(p, "Bookmark").click();
  await button(p, "Copy map link").click();
  const url = await p.getByLabel("Map link", { exact: true }).inputValue();
  await p.goto(url);
  await expect(p.locator(".bins")).toBeVisible({ timeout: 20000 });
  await open(p, "Share");
  await button(p, "Switch to export grid").click();
  await p.waitForTimeout(800);
  const png = p.waitForEvent("download", { timeout: 6000 });
  await button(p, "Save map PNG").click();
  expect((await readFile(await (await png).path())).length).toBeGreaterThan(
    10000,
  );
});
test("history playback, swipe, reference series and clusters", async ({
  page: p,
}) => {
  await button(p, "Temporal Coherence (≤0.70–1)").click();
  await expect(p.locator(".map-key")).toContainText("≤ 0.70 to 1.00");
  await open(p, "History");
  await expect(p.locator(".historical-grid")).toBeAttached();
  await p.getByLabel("Left date").selectOption("0");
  await p.getByLabel("Swipe boundary").fill("64");
  await p.getByLabel("Acquisition date", { exact: true }).selectOption("25");
  await p.getByLabel("Acquisitions per second").selectOption("4");
  await button(p, "Play").click();
  await expect(p.getByLabel("Epoch", { exact: true })).not.toHaveValue("25");
  await button(p, "Pause").click();
  await p.locator(".lab-content svg").hover();
  await expect(p.locator(".lab-content output")).toContainText("mm vs left");
  await shot(p, "history");
  await button(p, "Show annual layers").click();
  await expect(p.locator(".historical-grid")).toHaveCount(0);
  await button(p, "B0 LOS Velocity").click();
  await open(p, "Clusters");
  await button(p, "Find clusters").click();
  await expect(p.getByLabel("Inspect cluster").locator("option")).toHaveCount(
    49,
    { timeout: 15000 },
  );
  const boundary = p.waitForEvent("download");
  await button(p, "Export boundary").click();
  const exported = JSON.parse(
    await readFile(await (await boundary).path(), "utf8"),
  );
  expect(exported.geometry.type).toBe("MultiLineString");
  expect(exported.geometry.coordinates.length).toBeGreaterThan(0);
  expect(exported.properties.count).toBeGreaterThanOrEqual(25);
  expect(exported.properties.run).toBe("delhi_ncr_B0_stage3");
  for (const line of exported.geometry.coordinates) {
    expect(line.length).toBeGreaterThanOrEqual(2);
    for (const [lon, lat] of line) {
      expect(lon > 76 && lon < 78 && lat > 28 && lat < 30).toBe(true);
    }
  }
  await button(p, "Zoom to peak").click();
  await shot(p, "clusters");
  await p.getByLabel("Threshold · mm/yr").fill("95");
  await button(p, "Find clusters").click();
  await expect(p.locator(".lab-panel")).toContainText("0 clusters");
});

test("map controls, context, seven widths, themes and missing tiles", async ({
  page: p,
}) => {
  await open(p, "Map");
  const base = p.getByLabel("Basemap", { exact: true });
  for (const name of ["Satellite", "Street", "Terrain", "Grid"]) {
    await base.selectOption(name);
    await p.waitForTimeout(process.env.PROD03_CAPTURE ? 2100 : 250);
    await expect(base).toHaveValue(name);
    await expect(p.locator(".map-field")).not.toContainText("Dark Basemap");
    await expect(p.locator(".map-field")).toContainText("WGS84");

    if (name === "Satellite") await shot(p, "satellite");
  }
  await button(p, "Rotate east").click();
  await button(p, "North").click();
  await button(p, "Fit dataset").click();
  await button(p, "CGWB wells").click();
  await button(p, "Water").click();
  await button(p, "Buildings · z14+").click();
  await button(p, "Railways").click();
  await button(p, "Roads").click();
  await p.waitForTimeout(900);
  for (const light of [false, true]) {
    if (light) await p.getByLabel("Use light theme").click();
    for (const width of [360, 390, 768, 1024, 1280, 1440, 1920]) {
      await p.setViewportSize({ width, height: 860 });
      await p.waitForTimeout(160);
      expect(await p.evaluate(() => document.documentElement.scrollWidth)).toBe(
        width,
      );
      expect(
        await p
          .locator(".lab-content")
          .evaluate((e) => e.scrollWidth - e.clientWidth),
      ).toBeLessThan(2);
      const credit = await p.locator(".source-credit").boundingBox();
      const xy = await p.getByLabel("Map coordinates").boundingBox();
      expect(credit!.y).toBeGreaterThan(xy!.y + xy!.height);
      if (width === 390 && light) await shot(p, "mobile");
    }
  }
  await p.route("**/native-b0/*.bin", (r) => r.fulfill({ status: 503 }));
  await open(p, "Measure");
  await field(p).fill("28.52309929,77.07316832");
  await field(p).press("Enter");
  await expect(p.locator(".lab-panel")).toContainText("unavailable");
  await p.unroute("**/native-b0/*.bin");
  await button(p, "Retry measurement").click();
  await expect(p.locator(".lab-panel")).toContainText("-83.92");
  await button(p, "Rectangle").click();
  for (const x of [780, 860])
    await p
      .locator(".maplibregl-canvas")
      .click({ position: { x, y: x - 500 } });
  await expect(p.locator(".bins")).toBeVisible();
});

test.describe("touch mapping", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
  test("touch selection, masked data, comparison camera and guarded links", async ({
    page: p,
  }) => {
    await p.locator(".lab-tools").getByText("Measure").tap();
    await button(p, "Point").tap();
    await p.locator(".maplibregl-canvas").tap({ position: { x: 147, y: 414 } });
    await expect(p.locator(".report-title")).toBeVisible();
    await field(p).fill("28.27,76.59");
    await field(p).press("Enter");
    await expect(p.locator(".report-title")).toContainText("Outside raster");
    // Source mask at native row 50, column 50 is zero.
    await field(p).fill("28.78085697,76.61473405");
    await field(p).press("Enter");
    await expect(p.locator(".report-title")).toContainText("NoData");
    await button(p, "Clear").tap();
    await open(p, "History");
    await p.getByLabel("Left date").selectOption("3");
    await p.getByLabel("Swipe boundary").fill("30");
    await open(p, "Share");
    await button(p, "Copy map link").tap();
    const link = await p.getByLabel("Map link", { exact: true }).inputValue();
    await p.goto(link);
    await expect(p.getByLabel("Swipe boundary")).toHaveValue("30", {
      timeout: 20000,
    });
    await expect(p.getByLabel("Left date")).toHaveValue("3");
    await p.goto("/deformation?view=%7B%7D");
    await expect(p.locator(".map-warning")).toContainText(
      "Invalid shared view",
      { timeout: 20000 },
    );
  });
});
