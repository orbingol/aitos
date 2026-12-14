import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import Page from './+page.svelte';

describe('manage hub', () => {
	it('links to the three manage sections', () => {
		render(Page);

		expect(screen.getByRole('heading', { level: 1, name: 'Manage' })).toBeTruthy();
		expect(screen.getByRole('link', { name: /CV \/ Resume/i }).getAttribute('href')).toBe(
			'/manage/cv'
		);
		expect(screen.getByRole('link', { name: /Job description/i }).getAttribute('href')).toBe(
			'/manage/job-description'
		);
		expect(screen.getByRole('link', { name: /AI model/i }).getAttribute('href')).toBe(
			'/manage/ai-model'
		);
	});
});
