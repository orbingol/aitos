import { expect, test } from '@playwright/test';
import { gotoSection, openApp } from './helpers';

test('lists the mock Ollama models', async ({ page }) => {
	await openApp(page);
	await gotoSection(page, 'Manage AI Models');

	await expect(page.getByRole('heading', { name: 'Installed models' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'gemma3:latest', exact: true })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'qwen3:latest', exact: true })).toBeVisible();
});
