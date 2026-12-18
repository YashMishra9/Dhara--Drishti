import { test, expect } from "@playwright/test";
for (const route of [
  "",
  "dashboard",
  "deformation",
  "compare",
  "interferometry",
  "experiments",
  "processing",
  "data",
  "settings",
  "about",
])
  test("responsive " + (route || "home"), async ({ page }) => {
    const errors = new Set();
    page.on("pageerror", (e) => errors.add(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.add(m.text().slice(0, 150));
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.add(r.status() + " " + r.url());
    });
    page.on("requestfailed", (r) => {
      if (!r.failure().errorText.includes("ERR_ABORTED"))
        errors.add(r.failure().errorText + " " + r.url());
    });
    await page.goto("/" + route);
    await expect(page.locator("main")).toBeVisible();
    if (["dashboard", "deformation"].includes(route)) {
      await expect(page.locator(".maplibregl-canvas")).toBeVisible();
      await expect(page.locator(".area-link")).toBeVisible();
      await page.waitForTimeout(1200);
    }
    for (const theme of ["dark", "light"]) {
      if (theme === "light") await page.getByLabel("Use light theme").click();
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      for (const width of [360, 390, 768, 1024, 1280, 1440, 1920]) {
        await page.setViewportSize({ width, height: width < 700 ? 844 : 900 });
        await page.evaluate(() => document.fonts.ready);
        await page.waitForTimeout(180);
        const dims = await page.evaluate(() => ({
          width: document.documentElement.scrollWidth,
          overflow: Array.from(document.querySelectorAll("main *"))
            .filter(
              (el) =>
                el.getBoundingClientRect().right > window.innerWidth + 1 &&
                !el.closest(".overflow-auto,.overflow-x-auto,.maplibregl-map"),
            )
            .slice(0, 3)
            .map((el) => el.className),
        }));
        expect
          .soft(dims.width, JSON.stringify({ route, theme, width, ...dims }))
          .toBe(width);
        if (
          process.env.CAPTURE &&
          (width === 1440 || (width === 390 && theme === "light"))
        ) {
          await page.waitForTimeout(700);
          const name =
            width === 390 ? "mobile-" : theme === "light" ? "light-" : "after-";
          await page.screenshot({
            path: "../docs/frontend/" + name + (route || "home") + ".jpg",
            quality: 84,
          });
        }
      }
    }
    expect([...errors].slice(0, 5)).toEqual([]);
  });
