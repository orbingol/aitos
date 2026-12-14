import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import { appVersion } from '#lib/version';
import AppFooter from './AppFooter.svelte';

describe('AppFooter', () => {
	afterEach(() => {
		cleanup();
	});

	it('renders the product credit with the app version', () => {
		render(AppFooter);

		expect(
			screen.getByText(`AiToS - AI-assisted resume analysis system · v${appVersion}`)
		).toBeTruthy();
	});
});
