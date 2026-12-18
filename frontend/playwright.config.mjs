import { defineConfig } from "@playwright/test";
const baseURL = "http://localhost:3160";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 90000,
  use: {
    baseURL,
    launchOptions: { args: ["--enable-unsafe-swiftshader"] },
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: "npm run start -- --port 3160",
    url: baseURL,
    reuseExistingServer: true,
    timeout: 60000,
  },
});
