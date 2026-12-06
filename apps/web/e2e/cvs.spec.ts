import { expect, test } from '@playwright/test';
import { openApp, uniqueId, uploadCv } from './helpers';

test('uploads a CV and opens it', async ({ page }) => {
	const filename = `e2e-resume-${uniqueId()}.pdf`;

	await openApp(page);
	await uploadCv(page, filename);

	await page.getByRole('link', { name: filename }).click();
	await expect(page).toHaveURL(/\/cvs\/[0-9a-f-]{36}$/i);
	await expect(page.getByRole('heading', { level: 1, name: filename, exact: true })).toBeVisible();
});
