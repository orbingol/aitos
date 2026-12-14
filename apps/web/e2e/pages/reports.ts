import { expect } from '@playwright/test';
import type { AppPage } from './app';
import { analysisTimeoutMs } from './files';

export class ReportPage {
	constructor(private readonly app: AppPage) {}

	private get page() {
		return this.app.page;
	}

	async search(term: string): Promise<void> {
		await this.app.gotoSection('Analysis Reports');
		await this.page.getByRole('searchbox', { name: 'Search reports' }).fill(term);
	}

	async reanalyze(): Promise<void> {
		const reanalyzed = this.page.waitForResponse(
			(response) =>
				response.request().method() === 'POST' &&
				response.url().includes('/reanalyze') &&
				response.ok(),
			{ timeout: analysisTimeoutMs }
		);
		await this.page.getByRole('button', { name: 'Reanalyze' }).click();
		await reanalyzed;
		await expect(this.page.getByRole('button', { name: 'Reanalyze' })).toBeEnabled();
		await expect(this.page.getByRole('button', { name: 'Delete report' })).toBeEnabled();
	}

	async reload(): Promise<void> {
		const reportPath = new URL(this.page.url()).pathname;
		await this.page.goto(reportPath);
		await expect(this.page).toHaveURL(new RegExp(`${escapePath(reportPath)}$`));
		await expect(this.page.getByRole('heading', { level: 1, name: /Report/ })).toBeVisible();
	}

	async delete(): Promise<void> {
		const reportPath = new URL(this.page.url()).pathname;
		await this.page.getByRole('button', { name: 'Delete report' }).click();
		const dialog = this.page.getByRole('alertdialog', { name: 'Delete report' });
		await expect(dialog).toBeVisible();
		await expect(dialog).toContainText('Are you sure you want to delete this report?');
		await dialog.getByRole('button', { name: 'Cancel' }).click();
		await expect(dialog).toBeHidden();
		await expect(this.page).toHaveURL(new RegExp(`${escapePath(reportPath)}$`));

		await this.page.getByRole('button', { name: 'Delete report' }).click();
		await expect(dialog).toBeVisible();
		await dialog.getByRole('button', { name: 'Delete', exact: true }).click();
		await expect(this.page).toHaveURL(/\/reports$/);
		await expect(this.app.heading('Analysis Reports')).toBeVisible();
	}
}

function escapePath(pathname: string): string {
	return pathname.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
