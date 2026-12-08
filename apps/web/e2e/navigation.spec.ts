import { expect, test } from '@playwright/test';
import { AppPage, sectionNames } from './pages/app';

test('opens each section from the main navigation', async ({ page }) => {
	const app = new AppPage(page);
	await app.open();
	const nav = page.getByRole('navigation', { name: 'Main' });

	for (const label of sectionNames) {
		await expect(nav.getByRole('link', { name: label, exact: true })).toBeVisible();
	}

	for (const label of sectionNames) {
		await app.gotoSection(label);
	}
});
