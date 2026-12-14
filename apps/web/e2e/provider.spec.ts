import { expect, test } from '@playwright/test';
import { AnalyzePage } from './pages/analyze';
import { AppPage } from './pages/app';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';

test('switches the analysis from Ollama to the OpenAI-compatible provider', async ({ page }) => {
	test.setTimeout(240_000);

	const suffix = uniqueId();
	const filename = `e2e-provider-${suffix}.pdf`;
	const title = `E2E Provider ${suffix}`;
	const description = `Provider switch for ${suffix}.`;
	const app = new AppPage(page);
	const analyze = new AnalyzePage(app);
	const posts: unknown[] = [];
	page.on('request', (request) => {
		if (request.method() !== 'POST' || !request.url().includes('/api/analyze')) return;
		posts.push(request.postDataJSON());
	});

	await app.open();
	await new CvPage(app).upload(filename);
	await new JobPage(app).create(title, description);
	await analyze.open();

	await expect(analyze.modelPicker()).toContainText('gemma3:latest');
	await analyze.chooseModel('mock-compat');
	await analyze.selectCv(filename);
	await analyze.selectJob(title);
	await expect(page.getByRole('definition').filter({ hasText: 'mock-compat' })).toBeVisible();

	await analyze.startButton().click();
	const dialog = page.getByRole('alertdialog', {
		name: 'Send this resume to OpenAI-compatible?'
	});
	await expect(dialog).toBeVisible();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
	expect(posts).toEqual([]);

	await analyze.start({ confirmProvider: 'OpenAI-compatible' });
	expect(posts).toEqual([
		expect.objectContaining({ model: 'mock-compat', provider: 'openai-compatible' })
	]);
	await expect(page.getByRole('definition').filter({ hasText: 'mock-compat' })).toBeVisible();
	await expect(
		page.getByRole('definition').filter({ hasText: /^openai-compatible$/ })
	).toBeVisible();

	const reportPath = new URL(page.url()).pathname;
	await page.goto(reportPath);
	await expect(page.getByRole('heading', { level: 1, name: /Report/ })).toBeVisible();
	await expect(
		page.getByRole('definition').filter({ hasText: /^openai-compatible$/ })
	).toBeVisible();
});
