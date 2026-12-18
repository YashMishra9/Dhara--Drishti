import { test, expect } from "@playwright/test";

test("non-OK area data shows a retry while the map stays available", async ({
  page,
}) => {
  await page.route(
    "**/data/delhi_ncr_localities.json",
    (r) => r.fulfill({ status: 503, body: "unavailable" }),
    { times: 1 },
  );
  await page.goto("/deformation");
  await expect(page.getByText(/Area data incomplete/)).toBeVisible();
  await expect(page.locator(".maplibregl-canvas")).toBeVisible();
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText(/Area data incomplete/)).toHaveCount(0);
  await page.getByLabel(/Search Delhi NCR/).fill("Dwarka");
  await expect(
    page.getByRole("button", { name: /Dwarka.*Sector/ }).first(),
  ).toBeVisible();
});
test("advanced ledger and quick jumps retain measured units", async ({
  page,
}) => {
  await page.goto("/dashboard?mode=advanced");
  const coords = page.getByLabel("Map coordinates");
  await expect(coords).toBeVisible();
  const initial = await coords.innerText();
  await page
    .locator(".maplibregl-canvas")
    .hover({ position: { x: 280, y: 230 } });
  await expect(coords).not.toHaveText(initial);
  await page.getByRole("button", { name: "Dwarka Uplift (POS-01)" }).click();
  await expect(page.locator("#area-inspector h2")).toContainText(
    /Dwarka|POS-01/,
  );
  await page.getByRole("button", { name: /View timings for all/ }).click();
  await expect(
    page.getByRole("columnheader", { name: "CPU Time" }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "Unavailable", exact: true }),
  ).toHaveCount(2);
});
test("served local catalogue links resolve, altered file is reported", async ({
  page,
  request,
}) => {
  await page.goto("/data?mode=advanced");
  await expect(page.getByRole("button", { name: "advanced" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  const paths = await page
    .locator('main a[href^="/"]')
    .evaluateAll((a) => [...new Set(a.map((el) => el.getAttribute("href")))]);
  expect(paths.length).toBeGreaterThan(8);
  for (const path of paths)
    expect((await request.head(path)).ok(), path).toBe(true);
  await page.route("**/downloads/*.pdf", (r) =>
    r.fulfill({
      status: 200,
      body: "test fixture with deliberately different bytes",
    }),
  );
  await page.getByLabel("Search catalogue").fill(".pdf");
  await page.getByRole("button", { name: "Check", exact: true }).click();
  await expect(page.getByText("Mismatch", { exact: true })).toBeVisible();
});

test("archived area survives a missing grid and history stays unavailable", async ({
  page,
}) => {
  await page.route("**/data/delhi_b0_grid_stats.json", (r) =>
    r.fulfill({ status: 503 }),
  );
  await page.goto("/deformation");
  await expect(page.locator(".area-link")).toContainText("NEG-01");
  await page.locator(".lab-tools").getByText("History").click();
  await expect(page.locator(".lab-panel")).toContainText("History unavailable");
  await expect(page.locator(".historical-grid")).toHaveCount(0);
});
