import { expect, test } from '@playwright/test';
import { createJob, openApp, uniqueId } from './helpers';

test('creates a job description and edits the title', async ({ page }) => {
	const suffix = uniqueId();
	const title = `E2E Role ${suffix}`;
	const edited = `Edited role ${suffix}`;
	const description = `Build services for ${suffix}.`;

	await openApp(page);
	await createJob(page, title, description);

	await page.getByRole('link', { name: title }).click();
	await expect(page).toHaveURL(/\/jds\/[0-9a-f-]{36}$/i);
	await expect(page.getByRole('heading', { level: 1, name: title, exact: true })).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);

	await page.getByRole('button', { name: 'Edit' }).click();
	await page.getByLabel('Job title').fill(edited);
	await page.getByRole('button', { name: 'Save' }).click();

	await expect(page.getByRole('heading', { level: 1, name: edited, exact: true })).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);
});
