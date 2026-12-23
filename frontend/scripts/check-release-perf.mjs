import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { setTimeout as wait } from "node:timers/promises";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const url = "http://127.0.0.1:3166";
const server = spawn(
  process.execPath,
  ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3166"],
  { stdio: ["ignore", "ignore", "inherit"] },
);
const browser = await chromium.launch({
  args: ["--enable-unsafe-swiftshader"],
});
try {
  for (let i = 0; i < 60; i++) {
    if (server.exitCode !== null) throw Error("Failed to start");
    if (
      await fetch(url)
        .then((r) => r.ok)
        .catch(() => false)
    )
      break;
    await wait(300);
  }
  const p = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
  });
  const cdp = await p.context().newCDPSession(p);
  await cdp.send("Network.enable");
  await cdp.send("Network.setBlockedURLs", {
    urls: [
      "*://*.arcgisonline.com/*",
      "*://*.openstreetmap.org/*",
      "*://*.arcgis.com/*",
    ],
  });
  const info = JSON.parse(readFileSync("src/data/verified/city_releases.json"));
  const pilot = JSON.parse(
    readFileSync("src/data/verified/delhi_b0_raster_meta.json"),
  );
  info[pilot.city_id] = { meta: pilot };
  const choose = p.getByLabel("Study region");
  const camera = p.locator(".map-key");
  const btn = (name) => p.getByRole("button", { name, exact: true });
  for (const [i, city] of [
    "delhi_ncr",
    "ahmedabad",
    "kolkata",
    "delhi_ncr",
    "ahmedabad",
    "kolkata",
    "delhi_ncr",
  ].entries()) {
    const t = performance.now();
    const band = p.waitForResponse(
      (r) =>
        r.url().endsWith(".rgba") &&
        r.ok() &&
        (i === 0 ||
          r
            .url()
            .includes(
              city === "delhi_ncr"
                ? "/native-b0/" + r.url().split("/").at(-1)
                : "/" + city + "/",
            )),
    );
    if (!i)
      await p.goto(url + "/deformation?mode=advanced", {
        waitUntil: "domcontentloaded",
      });
    else await choose.selectOption(city);
    await (await band).finished();
    await camera.waitFor({ state: "visible" });
    const layerMs = Math.round(performance.now() - t);
    const [lat, lon] = info[city].meta.reference_latlon;
    await p
      .locator(".lab-tools")
      .getByRole("button", { name: "Measure" })
      .click();
    await p
      .getByLabel("Latitude, longitude", { exact: true })
      .fill(lat + "," + lon);
    const q = performance.now();
    await btn("Locate").click();
    await btn("Pin to compare").waitFor({ state: "visible" });
    const measureMs = Math.round(performance.now() - q);
    await cdp.send("HeapProfiler.collectGarbage");
    const heap = await cdp.send("Runtime.getHeapUsage");
    const data = await p.evaluate(() => {
      const entries = performance
        .getEntriesByType("resource")
        .filter((e) => /native-b0|\/data\//.test(e.name));
      const stats = {
        transferred: entries.reduce((n, e) => n + e.transferSize, 0),
        requests: entries.length,
        network: entries.filter((e) => e.transferSize > 0).length,
        canvas: document.querySelectorAll(".maplibregl-canvas").length,
      };
      performance.clearResourceTimings();
      return stats;
    });
    assert.equal(data.canvas, 1);
    console.log(
      JSON.stringify({
        city,
        layerMs,
        measureMs,
        heapMiB: Math.round(heap.usedSize / 1048576),
        ...data,
      }),
    );
  }
} finally {
  await browser.close();
  server.kill();
}
