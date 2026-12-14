import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Page from './+page.svelte';

vi.mock('$app/paths', () => ({
	resolve: (path: string) => path
}));

describe('how to page', () => {
	afterEach(() => {
		cleanup();
	});

	it('explains the four steps and links each section', () => {
		render(Page, { props: { data: {}, params: {} } });

		expect(screen.getByRole('heading', { level: 1, name: 'How to use' })).toBeTruthy();
		expect(
			screen.getByText('Score a resume against a job with a model that runs on this machine.')
		).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Upload a CV' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Add a job description' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Install a local model' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Run an analysis' })).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Manage CV / Resume' }).getAttribute('href')).toBe(
			'/manage/cv'
		);
		expect(screen.getByRole('link', { name: 'Manage JD' }).getAttribute('href')).toBe(
			'/manage/job-description'
		);
		expect(screen.getByRole('link', { name: 'Manage AI Models' }).getAttribute('href')).toBe(
			'/manage/ai-model'
		);
		expect(screen.getByRole('link', { name: 'New Analysis' }).getAttribute('href')).toBe(
			'/analyze'
		);
		expect(screen.getByRole('link', { name: 'Analysis Reports' }).getAttribute('href')).toBe(
			'/reports'
		);
	});
});
