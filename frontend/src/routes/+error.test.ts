import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ErrorPage from './+error.svelte';

vi.mock('$app/paths', () => ({
	resolve: (path: string) => path
}));

describe('error page', () => {
	afterEach(() => {
		cleanup();
	});

	it('shows the error message and a link back to the dashboard', () => {
		render(ErrorPage, {
			props: {
				error: { message: 'The report could not be loaded' }
			}
		});

		expect(screen.getByRole('heading', { level: 1, name: 'This page failed' })).toBeTruthy();
		expect(screen.getByText('The report could not be loaded')).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Back to dashboard' }).getAttribute('href')).toBe('/');
	});

	it('omits the message when the error has none', () => {
		render(ErrorPage, { props: { error: { message: '' } } });

		expect(screen.getByRole('heading', { level: 1, name: 'This page failed' })).toBeTruthy();
		expect(screen.queryByRole('paragraph')).toBeNull();
		expect(screen.getByRole('link', { name: 'Back to dashboard' })).toBeTruthy();
	});
});
