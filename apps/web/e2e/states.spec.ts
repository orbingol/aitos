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

	const rejected = `e2e-notes-${suffix}.pdf`;
	await cvs.uploadUnsupported(rejected);
	await expect(page.locator('[data-sonner-toast]')).toContainText(
		/Extraction produced no text|Unsupported|Could not upload/i
	);
	await expect(page.getByRole('link', { name: rejected })).toHaveCount(0);
});

test('shows the error page for a missing CV, job, and report', async ({ page }) => {
	const app = new AppPage(page);
	const missing = '00000000-0000-0000-0000-000000000099';
	const main = page.getByRole('main');

	await page.goto(`/manage/cv/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(main.getByText(/CV not found/i)).toBeVisible();
	await app.reload();
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(main.getByText(/CV not found/i)).toBeVisible();

	await page.goto(`/manage/job-description/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(main.getByText(/Job Description not found/i)).toBeVisible();

	await page.goto(`/reports/${missing}`);
	await expect(app.heading('This page failed')).toBeVisible();
	await expect(main.getByText(/Report not found/i)).toBeVisible();
	await page.getByRole('link', { name: 'Back to dashboard' }).click();
	await expect(app.heading('Dashboard')).toBeVisible();
});
