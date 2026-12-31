import { defineConfig } from "@playwright/test";
export default defineConfig({
  timeout: 12000,
  testDir: "tests",
  workers: 1,
  use: {
    baseURL: process.env.APP_URL || "http://127.0.0.1:5173",
    launchOptions: { executablePath: process.env.CHROME_BIN },
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 940 } } },
    {
      name: "mobile",
      use: {
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
});
