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
		expect(screen.getByRole('heading', { name: '1. Upload a CV' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: '2. Add a job description' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: '3. Install a local model' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: '4. Run an analysis' })).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Manage CV / Resume' }).getAttribute('href')).toBe(
			'/cvs'
		);
		expect(screen.getByRole('link', { name: 'Manage JD' }).getAttribute('href')).toBe('/jds');
		expect(screen.getByRole('link', { name: 'Manage AI Models' }).getAttribute('href')).toBe(
			'/models'
		);
		expect(screen.getByRole('link', { name: 'New Analysis' }).getAttribute('href')).toBe(
			'/analyze'
		);
		expect(screen.getByRole('link', { name: 'Analysis Reports' }).getAttribute('href')).toBe(
			'/reports'
		);
	});
});
