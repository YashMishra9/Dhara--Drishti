import { test, expect } from "@playwright/test";
import Axe from "@axe-core/playwright";

for (const route of [
  "",
  "dashboard",
  "deformation",
  "compare",
  "interferometry",
  "experiments",
  "processing",
  "about",
  "data",
  "settings",
]) {
  test(
    "Advanced layout and accessibility " + (route || "home"),
    async ({ page }) => {
      await page.goto("/" + route + "?mode=advanced");
      if (route)
        await expect(
          page.getByRole("button", { name: "advanced", exact: true }),
        ).toHaveAttribute("aria-pressed", "true");
      if (route === "dashboard" || route === "deformation")
        await expect(page.locator(".area-link")).toBeVisible();
      for (const theme of ["dark", "light"]) {
        if (theme === "light") await page.getByLabel("Use light theme").click();
        await page.evaluate(() => document.fonts.ready);
        for (const width of [360, 390, 768, 1024, 1280, 1440, 1920]) {
          await page.setViewportSize({
            width,
            height: width < 700 ? 844 : 900,
          });
          await page.waitForTimeout(160);
          expect
            .soft(
              await page.evaluate(() => document.documentElement.scrollWidth),
              theme + " " + width,
            )
            .toBe(width);
        }
        await page.setViewportSize({ width: 1280, height: 850 });
        await page.waitForTimeout(450);
        const results = await new Axe({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
          .analyze();
        expect
          .soft(
            results.violations.map((v) => [
              theme,
              v.id,
              v.nodes[0].html.slice(0, 150),
              v.nodes[0].failureSummary,
            ]),
          )
          .toEqual([]);
      }
    },
  );
}
test.describe("touch map", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
  test("full-screen and touch area inspection", async ({ page }) => {
    await page.goto("/deformation");
    await expect(page.locator(".area-link")).toBeVisible();
    await page.getByLabel("Enter map fullscreen").tap();
    await page
      .locator(".maplibregl-canvas")
      .tap({ position: { x: 150, y: 330 } });
    await page.getByLabel("Exit map fullscreen").tap();
    await page.getByRole("button", { name: "Legend", exact: true }).tap();
    await expect(page.getByText(/Ground Movement Rate along/)).toBeVisible();
    await page.getByLabel("Open navigation").tap();
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "advanced" })
      .tap();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Layers", exact: true }).tap();
    await page.getByRole("button", { name: /Temporal Coherence/ }).tap();
    await expect(
      page.getByRole("button", { name: /Temporal Coherence/ }),
    ).toHaveAttribute("aria-pressed", "true");
  });
});
