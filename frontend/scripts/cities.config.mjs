import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: ".",
  testMatch: "multicity.spec.ts",
  workers: 1,
  timeout: 90000,
  use: {
    baseURL: "http://127.0.0.1:3185",
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
    reducedMotion: "reduce",
  },
  webServer: {
    cwd: process.cwd(),
    command:
      "node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3185",
    url: "http://127.0.0.1:3185",
    reuseExistingServer: false,
  },
});
