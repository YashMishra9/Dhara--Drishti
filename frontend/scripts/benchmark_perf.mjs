import { chromium } from "playwright";
import { execSync, spawn } from "node:child_process";

const PORT = 3165;
const BASE_URL = `http://127.0.0.1:${PORT}`;
const ROUTES = [
  "/",
  "/dashboard",
  "/deformation",
  "/compare",
  "/interferometry",
  "/experiments",
  "/processing",
  "/data",
  "/settings",
  "/about",
];

function startNextServer() {
  const proc = spawn("npx", ["next", "start", "-p", String(PORT)], {
    stdio: ["ignore", "pipe", "pipe"],
    shell: process.platform === "win32",
  });
  return new Promise((resolve, reject) => {
    const timer = setTimeout(
      () => reject(new Error("Next server startup timed out")),
      20000,
    );
    const check = async () => {
      try {
        const res = await fetch(BASE_URL);
        if (res.ok) {
          clearTimeout(timer);
          resolve(proc);
          return;
        }
      } catch {
        // Retry until ready
      }
      setTimeout(check, 250);
    };
    void check();
  });
}

async function measureProfile(browser, label, viewport, cpuRate) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  if (cpuRate > 1) {
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: cpuRate });
  }

  const results = [];
  for (const route of ROUTES) {
    const t0 = performance.now();
    await page.goto(`${BASE_URL}${route}`, { waitUntil: "domcontentloaded" });
    await page.waitForLoadState("networkidle").catch(() => {});
    if (route === "/deformation") {
      await page
        .locator(".lab-tools")
        .waitFor({ state: "visible", timeout: 25000 })
        .catch(() => {});
    }
    const navTiming = await page.evaluate(() => {
      const [nav] = performance.getEntriesByType("navigation");
      if (!nav) return null;
      return {
        ttfbMs: Math.round(nav.responseStart - nav.requestStart),
        domContentLoadedMs: Math.round(nav.domContentLoadedEventEnd),
        loadEventMs: Math.round(nav.loadEventEnd),
      };
    });
    const wallMs = Math.round(performance.now() - t0);
    results.push({
      profile: label,
      route,
      wallMs,
      ...(navTiming ?? {
        ttfbMs: null,
        domContentLoadedMs: null,
        loadEventMs: null,
      }),
    });
  }

  await context.close();
  return results;
}

async function main() {
  const server = await startNextServer();
  const browser = await chromium.launch({
    headless: true,
    args: ["--use-gl=angle", "--use-angle=swiftshader"],
  });
  try {
    const desktop = await measureProfile(
      browser,
      "desktop_1440x900_1x",
      { width: 1440, height: 900 },
      1,
    );
    const mobile = await measureProfile(
      browser,
      "mobile_390x844_4xCPU",
      { width: 390, height: 844 },
      4,
    );
    console.log(
      JSON.stringify(
        {
          measured_utc: new Date().toISOString(),
          environment: `chromium_swiftshader_${process.platform}`,
          runs: [...desktop, ...mobile],
        },
        null,
        2,
      ),
    );
  } finally {
    await browser.close();
    if (process.platform === "win32" && server.pid) {
      try {
        execSync(`taskkill /pid ${server.pid} /T /F`, { stdio: "ignore" });
      } catch {
        // Ignore if already exited
      }
    } else {
      server.kill("SIGTERM");
    }
  }
}

void main().then(() => process.exit(0));
