import { cleanup, render, screen } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Layout from '../../routes/+layout.svelte';

vi.mock('$app/state', () => ({
	page: {
		url: new URL('http://localhost/reports')
	}
}));

vi.mock('$app/paths', () => ({
	resolve: (path: string) => path
}));

const labels = [
	'Dashboard',
	'New Analysis',
	'Analysis Reports',
	'Manage CV / Resume',
	'Manage JD',
	'Manage AI Models',
	'How to use'
];

function ensureMatchMedia(): void {
	if (typeof window.matchMedia === 'function') return;
	Object.defineProperty(window, 'matchMedia', {
		writable: true,
		configurable: true,
		value: (query: string) => ({
			matches: false,
			media: query,
			onchange: null,
			addListener: () => {},
			removeListener: () => {},
			addEventListener: () => {},
			removeEventListener: () => {},
			dispatchEvent: () => false
		})
	});
}

ensureMatchMedia();

describe('AppSidebar', () => {
	afterEach(() => {
		cleanup();
	});

	it('marks the link for the current page', () => {
		const children = createRawSnippet(() => ({
			render: () => '<p>Workspace</p>'
		}));
		render(Layout, { props: { children, data: {}, params: {} } });

		for (const label of labels) {
			expect(screen.getByRole('link', { name: label })).toBeTruthy();
		}

		const order = [...screen.getByRole('navigation', { name: 'Main' }).querySelectorAll('a')].map(
			(link) => link.textContent?.trim()
		);
		expect(order).toEqual(labels);
		expect(
			screen.getByRole('navigation', { name: 'Main' }).querySelector('[role="separator"]')
		).toBeTruthy();

		const reports = screen.getByRole('link', { name: 'Analysis Reports' });
		expect(reports.getAttribute('aria-current')).toBe('page');
		expect(reports.getAttribute('href')).toBe('/reports');
		expect(screen.getByRole('link', { name: 'How to use' }).getAttribute('href')).toBe('/usage');

		for (const label of labels) {
			if (label === 'Analysis Reports') continue;
			expect(screen.getByRole('link', { name: label }).getAttribute('aria-current')).toBeNull();
		}
	});
});
