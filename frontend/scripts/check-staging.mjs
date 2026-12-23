// Run with a Next production build configured for the isolated API origin.
import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

function origin(value) {
  const url = new URL(value);
  assert.equal(
    url.origin,
    value,
    "Use a bare origin without credentials, paths or query parameters",
  );
  assert(
    url.protocol === "https:" ||
      (url.protocol === "http:" &&
        ["localhost", "127.0.0.1"].includes(url.hostname)),
  );
  return value;
}
const viewer = origin(process.env.VIEWER ?? "http://127.0.0.1:3000");
const api = origin(process.env.ORIGIN ?? process.env.NEXT_PUBLIC_DHARA_API_URL);
const browser = await chromium.launch({
  args: ["--enable-unsafe-swiftshader"],
});
try {
  for (const width of [1440, 390]) {
    const p = await browser.newPage({
      viewport: { width, height: 900 },
      hasTouch: width === 390,
    });
    const failures = [];
    p.on("pageerror", (e) => failures.push(e.message));
    await p.goto(viewer + "/deformation");
    assert.equal(
      new URL(p.url()).origin,
      viewer,
      "Viewer requires authorized access",
    );
    if (width === 1440) {
      const endpoint = api + "/api/v1/";
      const options = { maxRedirects: 0 };
      const ready = await p.request.get(endpoint + "ready", {
        ...options,
        headers: { Origin: viewer },
      });
      assert.equal(ready.status(), 200);
      assert.equal((await ready.json()).status, "ready");
      assert.equal(ready.headers()["access-control-allow-origin"], viewer);
      const denied = await p.request.fetch(endpoint + "jobs", {
        ...options,
        method: "OPTIONS",
        headers: {
          Origin: "https://invalid.example",
          "Access-Control-Request-Method": "POST",
        },
      });
      assert.equal(denied.status(), 400);
      assert(!denied.headers()["access-control-allow-origin"]);
      assert.equal(
        (await p.request.get(endpoint + "jobs", options)).status(),
        403,
      );
      assert.equal(
        (
          await p.request.post(endpoint + "jobs", {
            ...options,
            data: { dry_run: true },
          })
        ).status(),
        403,
      );
      assert.equal(
        (
          await p.request.post(endpoint + "area-analysis", {
            ...options,
            data: { geometry: { type: "Polygon", coordinates: [] } },
          })
        ).status(),
        422,
      );
    }
    const panel = p.locator(".lab-panel");
    await p.locator(".lab-tools").getByText("Measure").click();
    const field = p.getByLabel("Latitude, longitude", { exact: true });
    const measure = async (value) => {
      await field.fill(value);
      const reply = p.waitForResponse(
        (r) =>
          r.url() === api + "/api/v1/area-analysis" &&
          r.request().method() === "POST",
      );
      await field.press("Enter");
      const response = await reply;
      assert.equal(response.status(), 200);
      return response.json();
    };
    const pt = await measure("28.52309929,77.07316832");
    assert.equal(pt.velocity.mean, -83.9215087890625);
    await panel
      .getByText(/-83.92/)
      .first()
      .waitFor();
    await panel.getByText("Computed via live FastAPI spatial index").waitFor();
    const geometry = {
      type: "Polygon",
      coordinates: [
        [
          [77.061, 28.515],
          [77.081, 28.526],
          [77.064, 28.53],
          [77.061, 28.515],
        ],
      ],
    };
    await p.getByLabel("Import GeoJSON").setInputFiles({
      name: "region.geojson",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(geometry)),
    });
    await p.locator(".bins").waitFor();
    const download = p.waitForEvent("download");
    await panel.getByRole("button", { name: "JSON", exact: true }).click();
    const result = JSON.parse(
      await readFile(await (await download).path(), "utf8"),
    );
    assert.equal(result.rows[0].valid, 217);
    assert.equal(result.rows[0].inside, 969);
    assert.equal(result.rows[0].velocity.mean, -43.24241941865139);
    const response = await p.request.post(api + "/api/v1/reports", {
      data: { geometry },
    });
    assert.equal(response.status(), 200);
    const report = await response.json();
    assert.equal(report.provenance.run_id, result.provenance.run);
    assert.deepEqual(report.provenance.period, result.provenance.period);
    for (const key of [
      "velocity",
      "valid",
      "inside",
      "total",
      "uncertainty",
      "coherence",
      "coverage",
      "geometry",
    ])
      assert.deepEqual(report.summary[key], result.rows[0][key]);
    await p.getByRole("button", { name: "Ask Dhara", exact: true }).click();
    const query = p.getByTestId("ask-dhara-input");
    await query.fill("Explain this selected polygon");
    await query.press("Enter");
    await p
      .getByRole("log")
      .getByText(/-43.2424/)
      .first()
      .waitFor();
    await p.keyboard.press("Escape");
    const masked = await measure("28.78085697,76.61473405");
    assert.equal(masked.status, "masked_out");
    await panel.getByText("Computed via live FastAPI spatial index").waitFor();
    for (const invalid of [
      null,
      pt,
      { ...pt, velocity: null },
      { ...pt, units: "m" },
      { ...pt, valid: 0 },
    ]) {
      await p.route(
        "**/area-analysis",
        (route) =>
          route.fulfill({
            contentType: "application/json",
            body: JSON.stringify(invalid),
          }),
        { times: 1 },
      );
      await measure(invalid === pt ? "28.52,77.07" : "28.52309929,77.07316832");
      await panel.getByText(/Native API measurement unavailable/).waitFor();
      assert.equal(await panel.locator(".report-title").count(), 0);
    }
    await p.route("**/area-analysis", (route) => route.abort());
    await field.fill("28.52,77.07");
    await field.press("Enter");
    await panel.getByText(/Native API measurement unavailable/).waitFor();
    assert.equal(await panel.locator(".report-title").count(), 0);
    await p.unroute("**/area-analysis");
    const registry = JSON.parse(
      await readFile("src/data/verified/city_releases.json", "utf8"),
    );
    for (const [city, release] of Object.entries(registry)) {
      await p.getByLabel("Study region").selectOption(city);
      await p.locator(".lab-tools").getByText("Measure").click();
      const response = await measure(release.meta.reference_latlon.join(","));
      assert.equal(response.dataset, release.dataset);
      assert.equal(response.valid, 1);
      await panel
        .getByText("Computed via live FastAPI spatial index")
        .waitFor();
      const file = p.waitForEvent("download");
      await panel.getByRole("button", { name: "JSON", exact: true }).click();
      const exported = JSON.parse(
        await readFile(await (await file).path(), "utf8"),
      );
      assert.equal(exported.provenance.run, response.run_id);
      const brief = await p.request.post(api + "/api/v1/reports", {
        maxRedirects: 0,
        data: { city_id: city, geometry: response.geometry },
      });
      assert.equal(brief.status(), 200);
      const summary = await brief.json();
      assert.equal(summary.provenance.run_id, response.run_id);
      assert.deepEqual(summary.provenance.period, exported.provenance.period);
      for (const key of [
        "geometry",
        "velocity",
        "coherence",
        "uncertainty",
        "total",
        "inside",
        "valid",
        "coverage",
      ]) {
        assert.deepEqual(exported.rows[0][key], response[key]);
        assert.deepEqual(summary.summary[key], response[key]);
      }
      assert.match(
        exported.provenance.validation,
        /B1 literature check failed/,
      );
    }
    assert.deepEqual(failures, []);
    console.log(
      width,
      "three live city exports, reports, invalid responses and outage passed",
    );
    await p.close();
  }
} finally {
  await browser.close();
}
