import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
const releases = JSON.parse(
  readFileSync("src/data/verified/city_releases.json", "utf8"),
);
const btn = (p, name) => p.getByRole("button", { name, exact: true });
const errors = new Set();
test.beforeEach(({ page }) => {
  errors.clear();
  page.on("pageerror", (e) => errors.add(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.add(m.text().slice(0, 150));
  });
  page.on("response", (r) => {
    if (r.status() >= 400) errors.add(r.status() + " " + r.url());
  });
});
test.afterEach(() => expect([...errors].slice(0, 4)).toEqual([]));
test("navigation and persistence", async ({ page: p }) => {
  await p.goto("/");
  await p.getByRole("link", { name: "Open dashboard" }).click();
  await btn(p, "Collapse sidebar").click();
  await btn(p, "advanced").click();
  await btn(p, "Use light theme").click();
  await p.reload();
  await expect(btn(p, "Expand sidebar")).toBeVisible();
  await expect(btn(p, "advanced")).toHaveAttribute("aria-pressed", "true");
  await expect(btn(p, "Use dark theme")).toBeVisible();
  await p.setViewportSize({ width: 360, height: 800 });
  await btn(p, "Open navigation").click();
  await p.getByRole("link", { name: "Data catalogue" }).click();
  await expect(p).toHaveURL(/data/);
  await btn(p, "Open navigation").click();
  await p.keyboard.press("Escape");
  await expect(p.getByRole("dialog")).toHaveCount(0);
});
test("map controls, location lookup, CSV and coverage", async ({ page: p }) => {
  await p.goto("/dashboard");
  await expect(p.locator(".area-link")).toBeVisible();
  await p.locator(".maplibregl-canvas").hover({ position: { x: 300, y: 240 } });
  await expect(p.locator(".maplibregl-ctrl-scale")).toHaveText(/m/);
  const layer = p.getByRole("button", { name: /Measurement uncertainty/ });
  await layer.click();
  await expect(layer).toHaveAttribute("aria-pressed", "true");
  await p.getByLabel("Raster layer opacity").press("ArrowLeft");
  await expect(p.getByLabel("Raster layer opacity")).toHaveValue("84");
  await btn(p, "Legend").click();
  await expect(p.getByText(/Ground Movement Rate along/)).toBeVisible();
  await btn(p, "Details").click();
  await expect(p.getByText("Verified Downloads")).toBeVisible();
  for (const name of [
    "Zoom in map",
    "Zoom out map",
    "Reset map center",
    "Enter map fullscreen",
  ])
    await btn(p, name).click();
  await expect(p.locator(".map-expanded")).toBeVisible();
  await p.keyboard.press("Escape");
  await expect(p.locator(".map-expanded")).toHaveCount(0);
  const csv = p.waitForEvent("download");
  await btn(p, "Download 61-Date CSV").click();
  expect(
    (await readFile(await (await csv).path(), "utf8"))
      .split("\n")
      .filter((line) => /^\d+,/.test(line)),
  ).toHaveLength(61);
  await p.evaluate(() => window.scrollTo(0, 0));
  const search = p.getByLabel(/Search Delhi NCR/);
  await search.fill("impossible-lookup");
  await expect(p.getByText("No matching locality.")).toBeVisible();
  await search.fill("28.5231, 77.0732");
  await p.getByRole("button", { name: /Jump to coordinate 28\.5231/ }).click();
  await expect(p.locator(".area-link")).toBeVisible();
  await search.fill("Dwarka");
  await p
    .locator("button")
    .filter({ hasText: /Dwarka/i })
    .first()
    .click();
  await expect(p.locator(".area-link")).toContainText("Dwarka");
  for (const city of ["kolkata", "ahmedabad"]) {
    await p.getByLabel("Study region").selectOption(city);
    if (releases[city]) {
      await expect(p.locator(".map-key")).toContainText(
        releases[city].meta.posting_m.toFixed(1) + " m",
      );
      await expect(p.getByText(/Processed velocity GeoTIFFs/)).toHaveCount(0);
    } else {
      await expect(p.getByText(/Processed velocity GeoTIFFs/)).toBeVisible();
      await expect(p.locator(".map-key")).toHaveCount(0);
    }
  }
  await p.getByLabel("Study region").selectOption("delhi_ncr");
  await expect(p.locator(".map-key")).toBeVisible();
});
test("phase divider, zoom, pan, fullscreen and keyboard pair inspection", async ({
  page: p,
}) => {
  await p.goto("/interferometry");
  await p.waitForLoadState("networkidle");
  const split = p.getByRole("slider", { name: "Compare split divider slider" });
  await expect(split).toBeVisible();
  await split.focus();
  await split.press("ArrowRight");
  await expect(split).toHaveValue("51");
  await p.getByLabel("Primary radar layer").selectOption("coherence");
  await btn(p, "Zoom in").click();
  await expect(p.locator("output")).toHaveText("1.5×");
  const rect = await p.locator(".phase-view img").first().boundingBox();
  await p.mouse.move(rect.x + rect.width * 0.4, rect.y + rect.height * 0.5);
  await p.mouse.down();
  await p.mouse.move(
    rect.x + rect.width * 0.4 + 18,
    rect.y + rect.height * 0.5,
  );
  await p.mouse.up();
  const transforms = await p
    .locator(".phase-view img")
    .evaluateAll((els) => els.map((el) => el.style.transform));
  expect(transforms[0]).toEqual(transforms[1]);
  expect(transforms[0]).toContain("18px");
  await btn(p, "Reset view").click();
  await btn(p, "Fullscreen viewer").click();
  await expect(p.getByRole("dialog")).toBeVisible();
  await p.keyboard.press("Escape");
  await btn(p, "Toggle side-by-side comparison").click();
  await expect(split).toHaveCount(0);
  await p.locator("#pair-filter").fill("20210115");
  await p.locator("tr[aria-selected=false]").first().press("Enter");
  await expect(p.locator("tr[aria-selected=true]")).toHaveCount(1);
});
test("experiment gate inspection, filtering, sorting and export", async ({
  page: p,
}) => {
  await p.goto("/experiments");
  await p.getByLabel("Experiment scope").selectOption("PH-07 D3 Sweep");
  const rows = p
    .getByRole("region", { name: "Filtered experiment results" })
    .locator("tbody tr");
  await expect(rows).toHaveCount(9);
  await p.getByLabel("Sort experiments").selectOption("time");
  await p.getByLabel("Search experiments").fill("D3-009");
  await expect(rows).toHaveCount(1);
  await rows.locator("button").click();
  await expect(p.getByRole("dialog")).toContainText("FAIL");
  await p.keyboard.press("Escape");
  const download = p.waitForEvent("download");
  await btn(p, "Export JSON").click();
  const files = JSON.parse(
    await readFile(await (await download).path(), "utf8"),
  );
  expect(files.results).toHaveLength(1);
  expect(files.results[0].gateVerdict).toBe("FAIL");
});
test("catalogue checksums, dates and filters", async ({ page: p }) => {
  await p.goto("/data");
  const search = p.getByLabel("Search catalogue");
  await search.fill(".pdf");
  await btn(p, "Check").click();
  await expect(
    p.getByRole("region", { name: "Download inventory" }),
  ).toContainText("Verified");
  await p.getByRole("button", { name: /Observations/ }).click();
  await expect(p.locator("tbody tr")).toHaveCount(
    61 + Object.values(releases).reduce((n, r) => n + r.dates.length, 0),
  );
  await expect(
    p.locator("tbody tr").filter({ hasText: "Delhi NCR" }),
  ).toHaveCount(61);
  const first = p.locator("tbody tr").first();
  const before = await first.innerText();
  await btn(p, "Change catalogue order").click();
  expect(await first.innerText()).not.toEqual(before);
  await search.fill("invalid-date");
  await expect(p.getByText(/No observation dates match/)).toBeVisible();
  await p.getByRole("button", { name: /Archives/ }).click();
  await p.getByLabel("Filter by city").selectOption({ index: 1 });
  await expect(first).toBeVisible();
});
test("Ask Dhara and confirmation", async ({ page: p }) => {
  await p.goto("/about");
  await btn(p, "Ask Dhara").click();
  const question = p.getByTestId("ask-dhara-input");
  await question.fill("How many dates are in the Delhi baseline?");
  const response = p.waitForResponse(
    (r) => r.url().endsWith("/api/chat") && r.request().method() === "POST",
  );
  await question.press("Enter");
  expect((await response).ok()).toBe(true);
  await expect(p.getByRole("log")).toContainText("61");
  await btn(p, "Clear conversation").click();
  await btn(p, "Cancel").click();
  await expect(p.getByRole("log")).toContainText("61");
  await btn(p, "Clear conversation").click();
  await btn(p, "Clear messages").click();
  await expect(p.getByRole("log")).not.toContainText(
    "How many dates are in the Delhi baseline?",
  );

  // Switch assistant language to Hindi and verify grounded citation output
  await p.getByLabel("Switch assistant language to Hindi").click();
  await question.fill("दिल्ली में क्या मिला?");
  const hiRes = p.waitForResponse(
    (r) => r.url().endsWith("/api/chat") && r.request().method() === "POST",
  );
  await question.press("Enter");
  expect((await hiRes).ok()).toBe(true);
  await expect(p.getByRole("log")).toContainText(/स्रोत|2021-01-03/);
});

test("processing centre CLI planner and selection brief HTML export", async ({
  page: p,
}) => {
  await p.goto("/processing");
  await expect(
    p.getByRole("heading", { name: "CPU Processing Centre" }),
  ).toBeVisible();
  await p
    .getByLabel("Experiment configuration")
    .selectOption("d3_009_tophu_icu");
  await expect(p.locator("pre")).toContainText("d3_009_tophu_icu.yaml");
  await expect(p.getByText(/Remote execution is disabled/)).toBeVisible();
  for (const city of ["ahmedabad", "kolkata"]) {
    await p.getByLabel("City configuration").selectOption(city);
    await expect(p.locator("pre")).toContainText(
      "configs/cities/" + city + ".yaml",
    );
    await expect(p.locator("pre")).toContainText(
      "--input-manifest tmp/processing-inputs/" + city + "/staged.json",
    );
  }

  await p.goto("/deformation");
  await expect(p.locator(".lab-tools")).toBeVisible({ timeout: 25000 });
  await p
    .locator(".lab-tools")
    .getByRole("button", { name: "Measure", exact: true })
    .click();
  const field = p.getByLabel("Latitude, longitude", { exact: true });
  await field.fill("28.52309929,77.07316832");
  await btn(p, "Locate").click();
  await expect(p.locator(".lab-panel")).toContainText("-83.92");
  const briefDl = p.waitForEvent("download");
  await btn(p, "HTML Brief").click();
  const briefHtml = await readFile(await (await briefDl).path(), "utf8");
  expect(briefHtml).toContain("Dhara-Drishti Selection Brief");
  expect(briefHtml).toContain("-83.92");
  expect(briefHtml).toContain("3.8236");

  const pdfDl = p.waitForEvent("download");
  await btn(p, "PDF Brief").click();
  const pdfBytes = await readFile(await (await pdfDl).path(), "latin1");
  expect(pdfBytes.startsWith("%PDF-1.4")).toBe(true);
  expect(pdfBytes).toContain("-83.92");

  // Save location in Inspector watch-list and verify /compare & /settings routes
  await btn(p, "Save location").click();
  await expect(
    p.getByRole("button", { name: /Saved to watch-list/ }),
  ).toBeVisible();

  await p.goto("/settings");
  await expect(
    p.getByRole("heading", { name: /Settings, Preferences/ }),
  ).toBeVisible();
  await expect(p.getByText(/Kapashera/)).toBeVisible();

  await p.goto("/compare");
  await expect(
    p.getByRole("heading", { name: /City Readiness Matrix/ }),
  ).toBeVisible();
  await expect(p.getByText(/Released B0 · ph08-b0-ahmedabad-v1/)).toBeVisible();
  await expect(p.getByText(/Released B0 · ph08-b0-kolkata-v1/)).toBeVisible();

  // Chart text alternative accessibility check on /experiments
  await p.goto("/experiments");
  await expect(
    p.getByText("View chart data table (text alternative)").first(),
  ).toBeVisible();
});

test("X2 transit proximity toggle, hydromet screening context, and data attributions", async ({
  page: p,
}) => {
  await p.goto("/dashboard");
  const transitToggle = p.getByRole("button", {
    name: /Metro & Rail Lines|Transit & Rail Proximity/,
  });
  await transitToggle.click();
  await expect(transitToggle).toHaveAttribute("aria-pressed", "true");

  const x2Summary = p.locator("details summary", {
    hasText: /Rainfall, CGWB & Transit Screening Context/,
  });
  await expect(x2Summary).toBeVisible();
  await x2Summary.click();
  await expect(p.getByText(/1543\.5 mm/)).toBeVisible();
  await expect(
    p.getByText(/clipped OpenStreetMap rail & metro corridors/),
  ).toBeVisible();

  await p.goto("/data?mode=advanced");
  await expect(
    p.getByRole("link", { name: /Delhi NCR Rail & Metro Proximity Screening/ }),
  ).toBeVisible();
  await expect(
    p.getByRole("link", {
      name: /Delhi NCR 2021-2022 Rainfall & CGWB Context/,
    }),
  ).toBeVisible();
});
