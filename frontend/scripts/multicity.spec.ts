// Run only in the temporary viewer created by test-city-release.mjs.
import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
for (const width of [1440, 390]) {
  test(
    "Synthetic releases remain isolated at " + width,
    async ({ page: p }) => {
      await p.setViewportSize({ width, height: 900 });
      const errors: string[] = [];
      p.on("pageerror", (e) => errors.push(e.message));
      await p.goto("/deformation?mode=advanced");
      const tool = (name: string) =>
        p.locator(".lab-tools").getByRole("button", { name, exact: true });
      const button = (name: string) =>
        p.getByRole("button", { name, exact: true });
      const panel = p.locator(".lab-panel");
      const field = p.getByLabel("Latitude, longitude", { exact: true });
      const city = p.getByLabel("Study region");
      async function switchCity(id: string) {
        const response = p.waitForResponse((r) =>
          r
            .url()
            .includes(
              "/native-b0/" + id + "/" + id + "-synthetic-test/display.json",
            ),
        );
        await city.selectOption(id);
        expect((await response).ok()).toBe(true);
        await expect(tool("Measure")).toBeVisible();
        await expect(button("Pin to compare")).toHaveCount(0);
      }
      await switchCity("kolkata");
      await button("Enter map fullscreen").click();
      await tool("Map").click();
      await button("Fit dataset").click();
      await tool("Measure").click();
      await field.fill("22.55,88.37");
      await button("Locate").click();
      await expect(panel).toContainText("-19.00");
      const dl = p.waitForEvent("download");
      await button("JSON").click();
      const data = JSON.parse(await readFile(await (await dl).path(), "utf8"));
      expect(data.provenance.cityId).toBe("kolkata");
      expect(data.provenance.nativeCRS).toBe("EPSG:32645");
      expect(data.rows[0].velocity.mean).toBe(-19);
      expect(data.history.series_mean_mm).toEqual([0, null, -3]);
      expect(JSON.stringify(data)).not.toContain("delhi_ncr");
      await button("Pin to compare").click();
      await tool("History").click();
      const timeline = p.getByLabel("Acquisition date", { exact: true });
      await expect(timeline).toHaveValue("2");
      await timeline.selectOption("1");
      await expect(p.locator(".historical-grid")).toBeAttached();
      await button("Exit map fullscreen").click();
      await switchCity("ahmedabad");
      await expect(p.locator(".historical-grid")).toHaveCount(0);
      await tool("History").click();
      await expect(panel).toContainText("History unavailable");
      await tool("Measure").click();
      await field.fill("22.55,88.37");
      await button("Locate").click();
      await expect(panel).toContainText("Outside raster");
      await field.fill("23.05,72.58");
      await button("Locate").click();
      await expect(panel).toContainText("13.00");
      await expect(panel).not.toContainText("Current − pinned");
      await expect(panel).not.toContainText("synthetic_kolkata");
      await city.selectOption("delhi_ncr");
      await expect(p.locator(".map-key")).toContainText("38.7");
      expect(errors).toEqual([]);
    },
  );
}
test("Synthetic catalogue, comparison, dashboard and bilingual evidence", async ({
  page,
  request,
}) => {
  for (const message of ["Kolkata B0", "कोलकाता में वेग"]) {
    const res = await request.post("/api/chat", { data: { message } });
    const { reply } = await res.json();
    expect(reply).toContain("synthetic_kolkata");
    expect(reply).not.toContain("Delhi");
  }
  await page.goto("/compare");
  await expect(page.getByText(/synthetic_ahmedabad/).first()).toBeVisible();
  await page.goto("/dashboard");
  await page.getByLabel("Study region").selectOption("kolkata");
  await expect(page.locator(".metrics")).toContainText("3");
  await expect(page.getByText("Delhi NCR · Processing record")).toHaveCount(0);
  await page.goto("/data");
  await page.getByLabel("Search catalogue").fill("kolkata-synthetic-test");
  await expect(page.getByText(/kolkata-synthetic-test/).first()).toBeVisible();
});
