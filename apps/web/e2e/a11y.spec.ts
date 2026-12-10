import { test } from '@playwright/test';
import { AnalyzePage } from './pages/analyze';
import { AppPage, sectionNames } from './pages/app';
import { expectNoAxeViolations } from './pages/axe';
import { CvPage } from './pages/cvs';
import { uniqueId } from './pages/files';
import { JobPage } from './pages/jobs';

test('has no axe violations on every page in light and dark theme', async ({ page }) => {
	test.setTimeout(360_000);

	const suffix = uniqueId();
	const filename = `e2e-axe-${suffix}.pdf`;
	const title = `E2E Axe ${suffix}`;
	const app = new AppPage(page);
	const cvs = new CvPage(app);
	const jobs = new JobPage(app);
	const analyze = new AnalyzePage(app);

	await app.open();
	for (const theme of ['light', 'dark'] as const) {
		await app.setTheme(theme);
		for (const label of sectionNames) {
			await app.gotoSection(label);
			await expectNoAxeViolations(page);
		}
	}

	await app.setTheme('light');
	await cvs.upload(filename);
	await cvs.open(filename);
	await expectNoAxeViolations(page);
	await app.setTheme('dark');
	await expectNoAxeViolations(page);

	await jobs.create(title, `Accessibility for ${suffix}.`);
	await jobs.open(title);
	await expectNoAxeViolations(page);
	await app.setTheme('light');
	await expectNoAxeViolations(page);

	await analyze.open();
	await analyze.chooseModel('gemma3:latest');
	await analyze.selectCv(filename);
	await analyze.selectJob(title);
	await analyze.start();
	await expectNoAxeViolations(page);
	await app.setTheme('dark');
	await expectNoAxeViolations(page);
});
