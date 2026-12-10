import { expect, test } from '@playwright/test';
import { AppPage } from './pages/app';

test('lists models for Ollama and the OpenAI-compatible provider', async ({ page }) => {
	const app = new AppPage(page);
	await app.open();
	await app.gotoSection('Manage AI Models');

	const ollama = page.getByRole('region', { name: 'Ollama' });
	await expect(ollama.getByRole('heading', { name: 'gemma3:latest', exact: true })).toBeVisible();
	await expect(ollama.getByRole('heading', { name: 'qwen3:latest', exact: true })).toBeVisible();

	const compatible = page.getByRole('region', { name: 'OpenAI-compatible' });
	await expect(compatible.getByRole('heading', { name: 'mock-compat', exact: true })).toBeVisible();
	await expect(compatible.getByRole('button', { name: 'Install', exact: true })).toHaveCount(0);
	await expect(compatible.getByRole('button', { name: /^Delete / })).toHaveCount(0);
});
