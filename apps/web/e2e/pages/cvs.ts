import { expect } from '@playwright/test';
import type { AppPage } from './app';
import { resumeFile, unsupportedFile, uploadTimeoutMs } from './files';

export class CvPage {
	constructor(private readonly app: AppPage) {}

	private get page() {
		return this.app.page;
	}

	async upload(filename: string): Promise<void> {
		await this.app.gotoSection('Manage CV / Resume');
		const input = this.page.getByLabel('Upload CV');
		await expect(input).toHaveAttribute('accept', '.pdf,.docx,.doc');
		await input.setInputFiles(resumeFile(filename));
		await expect(this.page.getByRole('link', { name: filename })).toBeVisible({
			timeout: uploadTimeoutMs
		});
	}

	async uploadUnsupported(filename: string): Promise<void> {
		await this.app.gotoSection('Manage CV / Resume');
		await this.page.getByLabel('Upload CV').setInputFiles(unsupportedFile(filename));
		await expect(this.page.locator('[data-sonner-toast]')).toBeVisible({
			timeout: uploadTimeoutMs
		});
	}

	async open(filename: string): Promise<void> {
		await this.page.getByRole('link', { name: filename }).click();
		await expect(this.page).toHaveURL(/\/manage\/cv\/[0-9a-f-]{36}$/i);
		await expect(this.app.heading(filename)).toBeVisible();
	}

	async search(term: string): Promise<void> {
		await this.app.gotoSection('Manage CV / Resume');
		await this.page.getByLabel('Search CVs').fill(term);
	}
}
