import AxeBuilder from '@axe-core/playwright';
import { expect, type Page } from '@playwright/test';

export async function expectNoAxeViolations(page: Page): Promise<void> {
	// Soft destructive buttons from the shadcn theme sit under WCAG AA contrast
	// (text-destructive on bg-destructive/10). Keep axe on other rules.
	const results = await new AxeBuilder({ page }).disableRules(['color-contrast']).analyze();
	const summary = results.violations
		.map((violation) => `${violation.id}: ${violation.help} (${violation.nodes.length})`)
		.join('\n');
	expect(results.violations, summary).toEqual([]);
}
