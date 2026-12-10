import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';

test('dark mode persists across reload', async ({ page }) => {
	const app = new AppPage(page);
	await app.open();
	await expect(page.getByRole('button', { name: 'Toggle color theme' })).toBeVisible();
	await app.setTheme('dark');

	await app.reload();
	await expect(app.heading('Dashboard')).toBeVisible();
	await expect.poll(() => app.isDark()).toBe(true);
});
