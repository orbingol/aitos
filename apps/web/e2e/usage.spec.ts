import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';

test('explains the workflow and reloads the same page', async ({ page }) => {
	const app = new AppPage(page);
	await app.openPath('How to use');

	await expect(page.getByRole('heading', { name: '1. Upload a CV' })).toBeVisible();
	await expect(page.getByRole('heading', { name: '2. Add a job description' })).toBeVisible();
	await expect(page.getByRole('heading', { name: '3. Install a local model' })).toBeVisible();
	await expect(page.getByRole('heading', { name: '4. Run an analysis' })).toBeVisible();
	const main = page.getByRole('main');
	await expect(main.getByRole('link', { name: 'Manage CV / Resume' })).toHaveAttribute(
		'href',
		'/cvs'
	);
	await expect(main.getByRole('link', { name: 'Manage JD' })).toHaveAttribute('href', '/jds');
	await expect(main.getByRole('link', { name: 'Manage AI Models' })).toHaveAttribute(
		'href',
		'/models'
	);
	await expect(main.getByRole('link', { name: 'New Analysis' })).toHaveAttribute(
		'href',
		'/analyze'
	);
	await expect(main.getByRole('link', { name: 'Analysis Reports' })).toHaveAttribute(
		'href',
		'/reports'
	);

	await app.reload();
	await expect(app.heading('How to use')).toBeVisible();
	await expect(page).toHaveURL(/\/usage$/);
});
