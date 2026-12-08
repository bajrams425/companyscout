import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 120000,
  use: {
    baseURL: process.env.SCOUT_TEST_URL || "http://localhost:3101",
    headless: true,
  },
  workers: 1,
  reporter: "list",
});
