import { expect, test, type Page } from '@playwright/test';
import { openApp } from './helpers';

function isDark(page: Page): Promise<boolean> {
	return page.evaluate(() => document.documentElement.classList.contains('dark'));
}

test('dark mode persists across reload', async ({ page }) => {
	await openApp(page);
	const toggle = page.getByRole('button', { name: 'Toggle color theme' });
	await expect(toggle).toBeVisible();
	await expect.poll(() => isDark(page)).toBe(false);

	await toggle.click();
	await expect.poll(() => isDark(page)).toBe(true);

	await page.reload();
	await expect(
		page.getByRole('heading', { level: 1, name: 'Dashboard', exact: true })
	).toBeVisible();
	await expect.poll(() => isDark(page)).toBe(true);
});
