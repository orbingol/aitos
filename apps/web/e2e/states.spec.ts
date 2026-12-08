import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';
import { ReportPage } from './pages/reports';

test('shows empty lists and a rejected upload', async ({ page }) => {
	const suffix = uniqueId();
	const app = new AppPage(page);
	const cvs = new CvPage(app);
	const jobs = new JobPage(app);
	const reports = new ReportPage(app);

	await app.open();
	await cvs.search(`missing-cv-${suffix}`);
	await expect(
		page.getByRole('heading', { name: /No CVs (uploaded yet|match your search)/ })
	).toBeVisible();

	await jobs.search(`missing-role-${suffix}`);
	await expect(
		page.getByRole('heading', {
			name: /No job descriptions (created yet|match your search)/
		})
	).toBeVisible();

	await reports.search(`missing-report-${suffix}`);
	await expect(
		page.getByRole('heading', { name: /No reports (available yet|match your filters)/ })
	).toBeVisible();

	await cvs.uploadUnsupported(`e2e-notes-${suffix}.bin`);
	await expect(page.getByText(/Extraction produced no text|Unsupported file/i)).toBeVisible();
});

test('shows the error page for a missing CV, job, and report', async ({ page }) => {
	const app = new AppPage(page);
	const missing = '00000000-0000-0000-0000-000000000099';

	await page.goto(`/cvs/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(page.getByRole('paragraph')).toContainText(/not found/i);
	await app.reload();
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(page.getByRole('paragraph')).toContainText(/not found/i);

	await page.goto(`/jds/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(page.getByRole('paragraph')).toContainText(/not found/i);

	await page.goto(`/reports/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(page.getByRole('paragraph')).toContainText(/not found/i);
	await page.getByRole('link', { name: 'Back to dashboard' }).click();
	await expect(app.heading('Dashboard')).toBeVisible();
});
