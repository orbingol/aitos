import { expect, type Page } from '@playwright/test';

export const sectionNames = [
	'Dashboard',
	'New Analysis',
	'Analysis Reports',
	'Manage CV / Resume',
	'Manage JD',
	'Manage AI Models',
	'How to use'
] as const;

export type SectionName = (typeof sectionNames)[number];

const headings: Record<SectionName, string> = {
	Dashboard: 'Dashboard',
	'New Analysis': 'Start a New Analysis',
	'Analysis Reports': 'Analysis Reports',
	'Manage CV / Resume': 'Manage CVs and Resumes',
	'Manage JD': 'Manage Job Descriptions',
	'Manage AI Models': 'Manage AI Models',
	'How to use': 'How to use'
};

const paths: Record<SectionName, string> = {
	Dashboard: '/',
	'New Analysis': '/analyze',
	'Analysis Reports': '/reports',
	'Manage CV / Resume': '/manage/cv',
	'Manage JD': '/manage/job-description',
	'Manage AI Models': '/manage/ai-model',
	'How to use': '/usage'
};

export class AppPage {
	constructor(readonly page: Page) {}

	heading(name: string) {
		return this.page.getByRole('heading', { level: 1, name, exact: true });
	}

	async open(): Promise<void> {
		await this.page.goto('/');
		await expect(this.heading('Dashboard')).toBeVisible();
	}

	async gotoSection(label: SectionName): Promise<void> {
		await this.page
			.getByRole('navigation', { name: 'Main' })
			.getByRole('link', { name: label, exact: true })
			.click();
		await expect(this.heading(headings[label])).toBeVisible();
	}

	async openPath(label: SectionName): Promise<void> {
		await this.page.goto(paths[label]);
		await expect(this.heading(headings[label])).toBeVisible();
	}

	async reload(): Promise<void> {
		await this.page.reload();
	}

	async isDark(): Promise<boolean> {
		return this.page.evaluate(() => document.documentElement.classList.contains('dark'));
	}

	async setTheme(theme: 'light' | 'dark'): Promise<void> {
		const dark = await this.isDark();
		if (dark !== (theme === 'dark')) {
			await this.page.getByRole('button', { name: 'Toggle color theme' }).click();
		}
		await expect.poll(() => this.isDark()).toBe(theme === 'dark');
	}
}
