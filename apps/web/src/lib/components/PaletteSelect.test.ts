import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, describe, expect, it } from 'vitest';
import { paletteStorageKey } from '#lib/theme/palette';
import PaletteSelect from './PaletteSelect.svelte';

describe('PaletteSelect', () => {
	afterEach(() => {
		cleanup();
		localStorage.clear();
		delete document.documentElement.dataset.palette;
	});

	it('shows the stored palette and applies another one', async () => {
		localStorage.setItem(paletteStorageKey, 'olive');
		render(PaletteSelect);

		expect(screen.getByRole('combobox', { name: 'Color palette' }).textContent).toContain('Olive');
		await fireEvent.click(screen.getByRole('combobox', { name: 'Color palette' }));
		const option = await screen.findByRole('option', { name: 'Mauve' });
		const pointer = {
			pointerId: 1,
			pointerType: 'mouse',
			button: 0,
			clientX: 1,
			clientY: 1
		};
		await fireEvent.pointerDown(option, pointer);
		await fireEvent.pointerUp(option, pointer);
		await tick();

		expect(document.documentElement.dataset.palette).toBe('mauve');
		expect(localStorage.getItem(paletteStorageKey)).toBe('mauve');
		expect(screen.getByRole('combobox', { name: 'Color palette' }).textContent).toContain('Mauve');
	});

	it('falls back to neutral when the stored id is not a palette', () => {
		localStorage.setItem(paletteStorageKey, 'nope');
		render(PaletteSelect);

		expect(screen.getByRole('combobox', { name: 'Color palette' }).textContent).toContain(
			'Neutral'
		);
	});
});
