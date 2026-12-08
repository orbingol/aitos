import { expect, test } from '@playwright/test';
import { AnalyzePage } from './pages/analyze';
import { AppPage, sectionNames } from './pages/app';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';

test('reloads each section and a CV or job opened by its url', async ({ page }) => {
	const suffix = uniqueId();
	const filename = `e2e-link-${suffix}.pdf`;
	const title = `E2E Link ${suffix}`;
	const app = new AppPage(page);
	const cvs = new CvPage(app);
	const jobs = new JobPage(app);

	await app.open();
	for (const label of sectionNames) {
		await app.openPath(label);
		await app.reload();
		await app.gotoSection(label);
	}

	await cvs.upload(filename);
	await cvs.open(filename);
	const cvPath = new URL(page.url()).pathname;
	await page.goto(cvPath);
	await app.reload();
	await expect(app.heading(filename)).toBeVisible();

	await jobs.create(title, `Deep link for ${suffix}.`);
	await jobs.open(title);
	const jobPath = new URL(page.url()).pathname;
	await page.goto(jobPath);
	await app.reload();
	await expect(app.heading(title)).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(suffix);
});
