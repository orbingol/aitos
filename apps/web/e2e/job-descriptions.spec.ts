import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';

test('creates a job description and edits the title', async ({ page }) => {
	const suffix = uniqueId();
	const title = `E2E Role ${suffix}`;
	const edited = `Edited role ${suffix}`;
	const description = `Build services for ${suffix}.`;
	const app = new AppPage(page);
	const jobs = new JobPage(app);

	await app.open();
	await jobs.create(title, description);
	await jobs.open(title);
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);

	await page.getByRole('button', { name: 'Edit' }).click();
	await page.getByLabel('Job title').fill(edited);
	await page.getByRole('button', { name: 'Save' }).click();

	await expect(app.heading(edited)).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);
	await app.reload();
	await expect(app.heading(edited)).toBeVisible();
});
