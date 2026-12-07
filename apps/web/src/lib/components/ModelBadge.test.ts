import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import ModelBadge from './ModelBadge.svelte';

describe('ModelBadge', () => {
	afterEach(() => {
		cleanup();
	});

	it('shows Cloud when the model is remote', () => {
		render(ModelBadge, { props: { remote: true } });

		const badge = screen.getByText('Cloud');
		expect(badge.getAttribute('aria-hidden')).toBeNull();
	});

	it('renders nothing for a local model', () => {
		render(ModelBadge, { props: { remote: false } });
		expect(screen.queryByText('Cloud')).toBeNull();
	});

	it('hides the badge from the accessible name when it is decorative', () => {
		render(ModelBadge, { props: { remote: true, decorative: true } });

		const badge = screen.getByText('Cloud');
		expect(badge.getAttribute('aria-hidden')).toBe('true');
	});
});
