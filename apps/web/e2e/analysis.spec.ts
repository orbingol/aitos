import { expect, test } from '@playwright/test';
import { AnalyzePage } from './pages/analyze';
import { AppPage } from './pages/app';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';
import { ReportPage } from './pages/reports';

test('analyzes a CV, reloads the report, and deletes it', async ({ page }) => {
	test.setTimeout(240_000);

	const suffix = uniqueId();
	const filename = `e2e-resume-${suffix}.pdf`;
	const title = `E2E Role ${suffix}`;
	const description = `Build services for ${suffix}.`;
	const model = 'gemma3:latest';
	const app = new AppPage(page);
	const cvs = new CvPage(app);
	const jobs = new JobPage(app);
	const analyze = new AnalyzePage(app);
	const reports = new ReportPage(app);

	await app.open();
	await cvs.upload(filename);
	await jobs.create(title, description);
	await analyze.open();

	await expect(analyze.modelPicker()).toContainText(model);
	await expect(analyze.startButton()).toBeDisabled();
	await expect(page.getByRole('definition').filter({ hasText: 'None selected' })).toHaveCount(2);

	await analyze.chooseModel(model);
	await expect(analyze.startButton()).toBeDisabled();

	await analyze.selectCv(filename);
	await expect(analyze.startButton()).toBeDisabled();

	await analyze.selectJob(title);
	await expect(page.getByRole('definition').filter({ hasText: 'None selected' })).toHaveCount(0);
	await expect(page.getByRole('definition').filter({ hasText: filename })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: title })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: model })).toBeVisible();

	await analyze.start();
	await expect(page.getByRole('img', { name: '85% Excellent', exact: true })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: filename })).toBeVisible();
	await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: model })).toBeVisible();

	const humanTab = page.getByRole('tab', { name: 'Human report' });
	const jsonTab = page.getByRole('tab', { name: 'JSON report' });
	await expect(humanTab).toHaveAttribute('aria-selected', 'true');
	await expect(
		page.getByRole('tabpanel').filter({ hasText: 'the resume is readable' })
	).toBeVisible();

	await jsonTab.click();
	await expect(jsonTab).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('tabpanel').filter({ hasText: 'overall_score' })).toBeVisible();
	await expect(page.getByRole('tabpanel').filter({ hasText: 'Kubernetes' })).toBeVisible();

	await humanTab.click();
	await expect(humanTab).toHaveAttribute('aria-selected', 'true');
	await expect(
		page.getByRole('tabpanel').filter({ hasText: 'the resume is readable' })
	).toBeVisible();

	await reports.reanalyze();
	await reports.reload();
	await expect(page.getByRole('img', { name: '85% Excellent', exact: true })).toBeVisible();
	await expect(
		page.getByRole('tabpanel').filter({ hasText: 'the resume is readable' })
	).toBeVisible();
	await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);

	await reports.delete();
	await expect(page.getByRole('link', { name: filename, exact: true })).toHaveCount(0);
	await expect(page.getByText(title, { exact: true })).toHaveCount(0);
});

test('confirms a cloud model and shows provider ollama on the report', async ({ page }) => {
	test.setTimeout(240_000);

	const suffix = uniqueId();
	const filename = `e2e-cloud-${suffix}.pdf`;
	const title = `E2E Cloud Role ${suffix}`;
	const description = `Cloud scoring for ${suffix}.`;
	const model = 'gemma3:cloud';
	const app = new AppPage(page);
	const analyze = new AnalyzePage(app);
	const analyzePosts: unknown[] = [];
	page.on('request', (request) => {
		if (request.method() !== 'POST' || !request.url().includes('/api/analyze')) return;
		analyzePosts.push(request.postDataJSON());
	});

	await app.open();
	await new CvPage(app).upload(filename);
	await new JobPage(app).create(title, description);
	await analyze.open();

	await analyze.chooseModel(model);
	await analyze.selectCv(filename);
	await analyze.selectJob(title);

	await expect(analyze.startButton()).toBeEnabled();
	await analyze.startButton().click();

	const dialog = page.getByRole('alertdialog', { name: 'Send this resume to Ollama?' });
	await expect(dialog).toBeVisible();
	await expect(dialog).toContainText('Ollama');
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	expect(analyzePosts).toEqual([]);
	await expect(app.heading('Start a New Analysis')).toBeVisible();

	await analyze.start({ confirmProvider: 'Ollama' });
	expect(analyzePosts).toEqual([expect.objectContaining({ model, provider: 'ollama' })]);
	await expect(page.getByRole('definition').filter({ hasText: model })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: /^ollama$/ })).toBeVisible();
});
