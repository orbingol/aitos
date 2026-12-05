import { cleanup, render, screen } from '@testing-library/svelte';
import FileText from '@lucide/svelte/icons/file-text';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it } from 'vitest';
import EmptyState from './EmptyState.svelte';

describe('EmptyState', () => {
	afterEach(() => {
		cleanup();
	});

	it('renders the title and description', () => {
		render(EmptyState, {
			props: {
				icon: FileText,
				title: 'No reports yet',
				description: 'Analyze a CV to create a report.'
			}
		});

		expect(screen.getByRole('heading', { level: 2, name: 'No reports yet' })).toBeTruthy();
		expect(screen.getByText('Analyze a CV to create a report.')).toBeTruthy();
	});

	it('omits the description and renders optional children', () => {
		const children = createRawSnippet(() => ({
			render: () => '<button type="button">Add a CV</button>'
		}));

		const view = render(EmptyState, {
			props: {
				icon: FileText,
				title: 'No CVs',
				children
			}
		});

		expect(screen.getByRole('heading', { name: 'No CVs' })).toBeTruthy();
		expect(view.container.querySelector('p')).toBeNull();
		expect(screen.getByRole('button', { name: 'Add a CV' })).toBeTruthy();
	});
});
