import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:4173/EA-Nature-Guide/', ...devices['Desktop Chrome'] },
  webServer: { command: 'npm run preview -- --host 127.0.0.1', url: 'http://127.0.0.1:4173/EA-Nature-Guide/', reuseExistingServer: !process.env.CI, timeout: 30_000 }
});
