import { expect } from '@playwright/test';
import type { AppPage } from './app';

export class JobPage {
	constructor(private readonly app: AppPage) {}

	private get page() {
		return this.app.page;
	}

	async create(title: string, description: string): Promise<void> {
		await this.app.gotoSection('Manage JD');
		await this.page.getByRole('button', { name: 'Create New JD' }).click();
		const dialog = this.page.getByRole('dialog');
		await expect(dialog.getByRole('heading', { name: 'Create New Job Description' })).toBeVisible();
		const submit = dialog.getByRole('button', { name: 'Create JD' });
		await expect(submit).toBeDisabled();
		await dialog.getByLabel('Job title').fill(title);
		await expect(submit).toBeDisabled();
		await dialog.getByLabel('Job description').fill(description);
		await expect(submit).toBeEnabled();
		await submit.click();
		await expect(dialog).toBeHidden();
		await expect(this.page.getByRole('link', { name: title })).toBeVisible();
	}

	async open(title: string): Promise<void> {
		await this.page.getByRole('link', { name: title }).click();
		await expect(this.page).toHaveURL(/\/jds\/[0-9a-f-]{36}$/i);
		await expect(this.app.heading(title)).toBeVisible();
	}

	async search(term: string): Promise<void> {
		await this.app.gotoSection('Manage JD');
		await this.page.getByLabel('Search job descriptions').fill(term);
	}
}
