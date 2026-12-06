import { cleanup, render, screen } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it } from 'vitest';
import PageHeader from './PageHeader.svelte';

describe('PageHeader', () => {
	afterEach(() => {
		cleanup();
	});

	it('renders the title, description, and actions', () => {
		const actions = createRawSnippet(() => ({
			render: () => '<button type="button">New report</button>'
		}));

		render(PageHeader, {
			props: {
				title: 'Reports',
				description: 'Saved analyses',
				actions
			}
		});

		expect(screen.getByRole('heading', { level: 1, name: 'Reports' })).toBeTruthy();
		expect(screen.getByText('Saved analyses')).toBeTruthy();
		expect(screen.getByRole('button', { name: 'New report' })).toBeTruthy();
	});
});
