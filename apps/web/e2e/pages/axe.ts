import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';

export async function expectNoAxeViolations(page: Page): Promise<void> {
	const results = await new AxeBuilder({ page }).analyze();
	const summary = results.violations
		.map((violation) => `${violation.id}: ${violation.help} (${violation.nodes.length})`)
		.join('\n');
	expect(results.violations, summary).toEqual([]);
}
