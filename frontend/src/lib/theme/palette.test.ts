import { afterEach, describe, expect, it } from 'vitest';
import { applyPalette, readPalette } from './palette';

describe('palette', () => {
	afterEach(() => {
		localStorage.clear();
		delete document.documentElement.dataset.palette;
	});

	it('keeps neutral when nothing is stored', () => {
		expect(readPalette()).toBe('neutral');
	});

	it('ignores an unknown stored value', () => {
		localStorage.setItem('aitos-palette', 'mauvee');
		expect(readPalette()).toBe('neutral');
	});

	it('applies a palette to the document and stores it', () => {
		applyPalette('mauve');
		expect(document.documentElement.dataset.palette).toBe('mauve');
		expect(readPalette()).toBe('mauve');
	});
});
