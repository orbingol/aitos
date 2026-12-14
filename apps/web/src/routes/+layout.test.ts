import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Layout from './+layout.svelte';

vi.mock('$app/state', () => ({
	page: {
		url: new URL('http://localhost/')
	}
}));

vi.mock('$app/paths', () => ({
	resolve: (path: string) => path
}));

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

const labels = [
	'Dashboard',
	'New Analysis',
	'Analysis Reports',
	'Manage CV / Resume',
	'Manage JD',
	'Manage AI Models',
	'How to use'
];

describe('app layout', () => {
	afterEach(() => {
		cleanup();
	});

	it('renders navigation, the sidebar trigger, and the theme toggle', () => {
		const children = createRawSnippet(() => ({
			render: () => '<p>Workspace</p>'
		}));

		render(Layout, { props: { children, data: {}, params: {} } });

		for (const label of labels) {
			expect(screen.getByRole('link', { name: label })).toBeTruthy();
		}

		expect(screen.getByRole('link', { name: 'Dashboard' }).getAttribute('aria-current')).toBe(
			'page'
		);
		expect(screen.getByRole('button', { name: 'Toggle Sidebar' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Toggle color theme' })).toBeTruthy();
		expect(screen.getByText(/AiToS - AI-assisted resume analysis system · v/)).toBeTruthy();
		expect(screen.getByRole('combobox', { name: 'Color palette' })).toBeTruthy();
		expect(screen.getByText('Workspace')).toBeTruthy();
	});

	it('switches the theme icon when dark mode is toggled', async () => {
		const children = createRawSnippet(() => ({
			render: () => '<p>Workspace</p>'
		}));

		render(Layout, { props: { children, data: {}, params: {} } });
		const before = document.documentElement.classList.contains('dark');
		await fireEvent.click(screen.getByRole('button', { name: 'Toggle color theme' }));
		await tick();
		expect(document.documentElement.classList.contains('dark')).toBe(!before);

		await fireEvent.click(screen.getByRole('button', { name: 'Toggle color theme' }));
		await tick();
		expect(document.documentElement.classList.contains('dark')).toBe(before);
	});
});
