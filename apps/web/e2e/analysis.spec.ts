import { expect, test } from '@playwright/test';
import {
	analysisTimeoutMs,
	chooseModel,
	createJob,
	gotoSection,
	openApp,
	uniqueId,
	uploadCv
} from './helpers';

const reportPathPattern = /^\/reports\/[0-9a-f-]{36}$/i;

function urlEndingWith(pathname: string): RegExp {
	return new RegExp(`${pathname.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`);
}

test('analyzes a CV, reloads the report, and deletes it', async ({ page }) => {
	test.setTimeout(240_000);

	const suffix = uniqueId();
	const filename = `e2e-resume-${suffix}.pdf`;
	const title = `E2E Role ${suffix}`;
	const description = `Build services for ${suffix}.`;
	const model = 'gemma3:latest';

	await openApp(page);
	await uploadCv(page, filename);
	await createJob(page, title, description);
	await gotoSection(page, 'New Analysis');

	const start = page.getByRole('button', { name: 'Start Analysis' });
	await expect(page.getByRole('combobox', { name: 'AI Model', exact: true })).toContainText(model);
	await expect(start).toBeDisabled();
	await expect(page.getByRole('definition').filter({ hasText: 'None selected' })).toHaveCount(2);

	await chooseModel(page, model);
	await expect(start).toBeDisabled();

	await page
		.getByRole('radiogroup', { name: 'Select CV' })
		.getByRole('radio', { name: filename, exact: true })
		.check();
	await expect(start).toBeDisabled();

	await page
		.getByRole('radiogroup', { name: 'Select Job Description' })
		.getByRole('radio', { name: title, exact: true })
		.check();
	await expect(page.getByRole('definition').filter({ hasText: 'None selected' })).toHaveCount(0);
	await expect(page.getByRole('definition').filter({ hasText: filename })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: title })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: model })).toBeVisible();
	await expect(start).toBeEnabled();

	await start.click();
	await expect(page).toHaveURL(/\/reports\/[0-9a-f-]{36}$/i, { timeout: analysisTimeoutMs });
	await expect(page.getByRole('heading', { level: 1, name: 'Report', exact: true })).toBeVisible();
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

	const reanalyzed = page.waitForResponse(
		(response) =>
			response.request().method() === 'POST' &&
			response.url().includes('/reanalyze') &&
			response.ok(),
		{ timeout: analysisTimeoutMs }
	);
	await page.getByRole('button', { name: 'Reanalyze' }).click();
	await reanalyzed;
	await expect(page.getByRole('button', { name: 'Reanalyze' })).toBeEnabled();
	await expect(page.getByRole('button', { name: 'Delete report' })).toBeEnabled();

	const reportPath = new URL(page.url()).pathname;
	expect(reportPath).toMatch(reportPathPattern);
	await page.goto(reportPath);
	await expect(page).toHaveURL(urlEndingWith(reportPath));
	await expect(page.getByRole('heading', { level: 1, name: 'Report', exact: true })).toBeVisible();
	await expect(page.getByRole('img', { name: '85% Excellent', exact: true })).toBeVisible();
	await expect(
		page.getByRole('tabpanel').filter({ hasText: 'the resume is readable' })
	).toBeVisible();
	await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
	await expect(page.getByRole('region', { name: 'Job description' })).toContainText(description);

	await page.getByRole('button', { name: 'Delete report' }).click();
	const dialog = page.getByRole('alertdialog', { name: 'Delete report' });
	await expect(dialog).toBeVisible();
	await expect(dialog).toContainText('Are you sure you want to delete this report?');
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	await expect(page).toHaveURL(urlEndingWith(reportPath));
	await expect(page.getByRole('heading', { level: 1, name: 'Report', exact: true })).toBeVisible();

	await page.getByRole('button', { name: 'Delete report' }).click();
	await expect(dialog).toBeVisible();
	await dialog.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(page).toHaveURL(/\/reports$/);
	await expect(
		page.getByRole('heading', { level: 1, name: 'Analysis Reports', exact: true })
	).toBeVisible();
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
	const analyzePosts: unknown[] = [];
	page.on('request', (request) => {
		if (request.method() !== 'POST' || !request.url().includes('/api/analyze')) return;
		analyzePosts.push(request.postDataJSON());
	});

	await openApp(page);
	await uploadCv(page, filename);
	await createJob(page, title, description);
	await gotoSection(page, 'New Analysis');

	await chooseModel(page, model);
	await page
		.getByRole('radiogroup', { name: 'Select CV' })
		.getByRole('radio', { name: filename, exact: true })
		.check();
	await page
		.getByRole('radiogroup', { name: 'Select Job Description' })
		.getByRole('radio', { name: title, exact: true })
		.check();

	const start = page.getByRole('button', { name: 'Start Analysis' });
	await expect(start).toBeEnabled();
	await start.click();

	const dialog = page.getByRole('alertdialog', { name: 'Send this resume to Ollama?' });
	await expect(dialog).toBeVisible();
	await expect(dialog).toContainText('Ollama');
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	expect(analyzePosts).toEqual([]);
	await expect(
		page.getByRole('heading', { level: 1, name: 'Start a New Analysis', exact: true })
	).toBeVisible();

	await start.click();
	await expect(dialog).toBeVisible();
	await dialog.getByRole('button', { name: 'Continue' }).click();
	await expect(page).toHaveURL(/\/reports\/[0-9a-f-]{36}$/i, { timeout: analysisTimeoutMs });
	expect(analyzePosts).toEqual([expect.objectContaining({ model, provider: 'ollama' })]);
	await expect(page.getByRole('heading', { level: 1, name: 'Report', exact: true })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: model })).toBeVisible();
	await expect(page.getByRole('definition').filter({ hasText: /^ollama$/ })).toBeVisible();
});
