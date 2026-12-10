import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';

test('uploads a CV and opens it', async ({ page }) => {
	const filename = `e2e-resume-${uniqueId()}.pdf`;
	const app = new AppPage(page);
	const cvs = new CvPage(app);

	await app.open();
	await cvs.upload(filename);
	await cvs.open(filename);
	await app.reload();
	await expect(app.heading(filename)).toBeVisible();
});
