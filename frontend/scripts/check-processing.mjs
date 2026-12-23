// Exercise the real local API. Run only with scripts/check_processing.py.
import { chromium, expect } from "@playwright/test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

const token = process.env.DHARA_RUNNER_TOKEN;
assert(token && process.env.DHARA_TEST_MANIFEST);
const browser = await chromium.launch();
try {
  for (const width of [1440, 390]) {
    const p = await browser.newPage({
      viewport: { width, height: 900 },
      hasTouch: width === 390,
    });
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.name));
    p.on("response", (r) => {
      if (r.status() >= 400 && r.url().includes("/jobs"))
        errors.push(r.status());
    });
    await p.goto("http://127.0.0.1:3161/processing", {
      waitUntil: "networkidle",
    });
    const button = (name) => p.getByRole("button", { name, exact: true });
    const row = p.locator("article[aria-label^=job_]").first();
    const auth = p.getByLabel("Authorised runner Bearer token");
    const manifest = p.getByLabel("Offline manifest path");
    await p.getByLabel("City configuration").selectOption("kolkata");
    await auth.fill(token);
    await manifest.fill("tmp/processing-inputs/absent-kolkata-acceptance.json");
    await button("Preflight check").click();
    await expect(
      p.getByText(/Pre-flight recorded missing prerequisites/),
    ).toBeVisible();
    await expect(button("Submit CPU job")).toHaveCount(0);
    await p.getByLabel("City configuration").selectOption("synthetic");
    await expect(manifest).toHaveValue("");
    await manifest.fill(process.env.DHARA_TEST_MANIFEST);
    await auth.fill(token);
    await auth.press("Tab");
    await expect(button("Preflight check")).toBeFocused();
    await p.keyboard.press("Enter");
    await expect(p.getByText(/Pre-flight passed/)).toBeVisible();
    await button("Submit dry run").click();
    await expect(row).toContainText("Dry run only");
    await p.getByLabel("Pre-flight dry run only").uncheck();
    const submit = button("Submit CPU job");
    await submit.click();
    await expect(row).toContainText("RUNNING");
    await row.getByRole("button", { name: "Cancel" }).click();
    await expect(row).toContainText("CANCELLED");
    await row.getByRole("button", { name: /Resume/ }).click();
    await expect(row).toContainText("RUNNING");
    await expect(row).toContainText(/Worker · Wall [0-9]/, { timeout: 10000 });
    await expect(row).toContainText("Verified", { timeout: 30000 });
    await row.locator("summary").click();
    await expect(row).toContainText("estimate_deformation · completed");
    const download = async (name) => {
      const event = p.waitForEvent("download");
      await row.getByRole("button", { name }).click();
      return readFile(await (await event).path());
    };
    const receipt = JSON.parse(await download("Export receipt"));
    const arrays = await download("Download LOS arrays");
    assert.equal(
      receipt.result.artifacts.arrays_npz.sha256,
      createHash("sha256").update(arrays).digest("hex"),
    );
    assert(!JSON.stringify(receipt).includes(token));
    await manifest.fill(process.env.DHARA_TEST_FAILURE);
    await expect(submit).toBeDisabled();
    await button("Preflight check").click();
    await submit.click();
    await expect(row).toContainText("FAILED", { timeout: 30000 });
    await expect(row).toContainText("interferometry_and_unwrap");
    assert(
      await p.evaluate(
        (t) =>
          !JSON.stringify([
            localStorage,
            sessionStorage,
            location.href,
          ]).includes(t),
        token,
      ),
    );
    await p.reload({ waitUntil: "networkidle" });
    assert((await auth.inputValue()).length === 0);
    await auth.fill(token);
    await button("Refresh jobs").click();
    await expect(
      p.locator("article[aria-label=" + receipt.job_id + "]"),
    ).toContainText("Verified");
    assert(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    console.log(
      width,
      receipt.job_id,
      receipt.result.valid_pixels,
      "valid synthetic pixels, lifecycle and digest OK",
    );
    await p.close();
  }
} finally {
  await browser.close();
}
