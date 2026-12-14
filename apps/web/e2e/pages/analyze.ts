import { expect } from '@playwright/test';
import type { AppPage } from './app';
import { analysisTimeoutMs } from './files';

export class AnalyzePage {
	constructor(private readonly app: AppPage) {}

	private get page() {
		return this.app.page;
	}

	startButton() {
		return this.page.getByRole('button', { name: 'Start Analysis' });
	}

	modelPicker() {
		return this.page.getByRole('combobox', { name: 'AI Model', exact: true });
	}

	async open(): Promise<void> {
		await this.app.gotoSection('New Analysis');
	}

	async chooseModel(model: string): Promise<void> {
		const picker = this.modelPicker();
		await picker.click();
		const option = this.page.getByRole('option', { name: model, exact: true });
		await option.click();
		await this.page.keyboard.press('Escape');
		await expect(option).toBeHidden();
		await expect(picker).toContainText(model);
	}

	async selectCv(filename: string): Promise<void> {
		await this.page
			.getByRole('radiogroup', { name: 'Select CV' })
			.getByRole('radio', { name: filename, exact: true })
			.check();
	}

	async selectJob(title: string): Promise<void> {
		await this.page
			.getByRole('radiogroup', { name: 'Select Job Description' })
			.getByRole('radio', { name: title, exact: true })
			.check();
	}

	async start(options?: { confirmProvider?: string }): Promise<void> {
		await expect(this.startButton()).toBeEnabled();
		await this.startButton().click();
		if (options?.confirmProvider) {
			const dialog = this.page.getByRole('alertdialog', {
				name: `Send this resume to ${options.confirmProvider}?`
			});
			await expect(dialog).toBeVisible();
			await dialog.getByRole('button', { name: 'Continue' }).click();
		}
		await expect(this.page).toHaveURL(/\/reports\/[0-9a-f-]{36}$/i, {
			timeout: analysisTimeoutMs
		});
		await expect(this.page.getByRole('heading', { level: 1, name: /Report/ })).toBeVisible();
	}
}
