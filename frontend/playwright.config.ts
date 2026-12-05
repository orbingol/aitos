import { defineConfig, devices } from '@playwright/test';

const baseURL = process.env.E2E_BASE_URL ?? 'http://frontend:3001';

export default defineConfig({
	testDir: 'e2e',
	// Relative to this file (frontend/), so the host sees frontend/artifacts/e2e.
	outputDir: 'artifacts/e2e',
	fullyParallel: false,
	workers: 1,
	forbidOnly: Boolean(process.env.CI),
	retries: 0,
	timeout: 120_000,
	expect: {
		timeout: 10_000
	},
	preserveOutput: 'failures-only',
	reporter: [['list'], ['html', { open: 'never' }]],
	use: {
		baseURL,
		actionTimeout: 15_000,
		navigationTimeout: 45_000,
		trace: 'retain-on-failure',
		screenshot: 'only-on-failure',
		colorScheme: 'light'
	},
	projects: [
		{
			name: 'chromium',
			use: {
				...devices['Desktop Chrome'],
				colorScheme: 'light'
			}
		}
	]
});
