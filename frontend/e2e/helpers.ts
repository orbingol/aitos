import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, type Page } from '@playwright/test';

export const uploadTimeoutMs = 30_000;
export const analysisTimeoutMs = 60_000;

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

const resumePdf = readFileSync(
	path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures', 'resume.pdf')
);

export function uniqueId(): string {
	return randomUUID().slice(0, 8);
}

export function resumeFile(filename: string): {
	name: string;
	mimeType: string;
	buffer: Buffer;
} {
	return {
		name: filename,
		mimeType: 'application/pdf',
		buffer: resumePdf
	};
}

export async function openApp(page: Page): Promise<void> {
	await page.goto('/');
	await expect(
		page.getByRole('heading', { level: 1, name: 'Dashboard', exact: true })
	).toBeVisible();
}

export async function gotoSection(page: Page, label: SectionName): Promise<void> {
	await page
		.getByRole('navigation', { name: 'Main' })
		.getByRole('link', { name: label, exact: true })
		.click();
	await expect(
		page.getByRole('heading', { level: 1, name: headings[label], exact: true })
	).toBeVisible();
}

export async function uploadCv(page: Page, filename: string): Promise<void> {
	await gotoSection(page, 'Manage CV / Resume');
	const input = page.getByLabel('Upload CV');
	await expect(input).toHaveAttribute('accept', '.pdf,.docx,.doc');
	await input.setInputFiles(resumeFile(filename));
	await expect(page.getByRole('link', { name: filename })).toBeVisible({
		timeout: uploadTimeoutMs
	});
}

export async function createJob(page: Page, title: string, description: string): Promise<void> {
	await gotoSection(page, 'Manage JD');
	await page.getByRole('button', { name: 'Create New JD' }).click();
	const dialog = page.getByRole('dialog');
	await expect(
		dialog.getByRole('heading', { name: 'Create New Job Description' })
	).toBeVisible();
	const submit = dialog.getByRole('button', { name: 'Create JD' });
	await expect(submit).toBeDisabled();
	await dialog.getByLabel('Job title').fill(title);
	await expect(submit).toBeDisabled();
	await dialog.getByLabel('Job description').fill(description);
	await expect(submit).toBeEnabled();
	await submit.click();
	await expect(dialog).toBeHidden();
	await expect(page.getByRole('link', { name: title })).toBeVisible();
}

export async function chooseModel(page: Page, model: string): Promise<void> {
	const picker = page.getByRole('combobox', { name: 'AI Model', exact: true });
	await picker.click();
	const option = page.getByRole('option', { name: model, exact: true });
	await option.click();
	await page.keyboard.press('Escape');
	await expect(option).toBeHidden();
	await expect(picker).toContainText(model);
}
