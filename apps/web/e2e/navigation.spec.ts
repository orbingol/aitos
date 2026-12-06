import { expect, test } from '@playwright/test';
import { gotoSection, openApp, sectionNames } from './helpers';

test('opens each section from the main navigation', async ({ page }) => {
	await openApp(page);
	const nav = page.getByRole('navigation', { name: 'Main' });

	for (const label of sectionNames) {
		await expect(nav.getByRole('link', { name: label, exact: true })).toBeVisible();
	}

	for (const label of sectionNames) {
		await gotoSection(page, label);
	}
});
