export const paletteStorageKey = 'aitos-palette';

export const palettes = [
	{ id: 'neutral', label: 'Neutral', swatch: '#737373' },
	{ id: 'stone', label: 'Stone', swatch: '#79716B' },
	{ id: 'zinc', label: 'Zinc', swatch: '#71717B' },
	{ id: 'mauve', label: 'Mauve', swatch: '#79697B' },
	{ id: 'olive', label: 'Olive', swatch: '#7C7C67' },
	{ id: 'mist', label: 'Mist', swatch: '#67787C' },
	{ id: 'taupe', label: 'Taupe', swatch: '#7C6D67' }
] as const;

export type PaletteId = (typeof palettes)[number]['id'];

export function isPaletteId(value: string): value is PaletteId {
	return palettes.some((palette) => palette.id === value);
}

/** Narrow a select value to a known palette, or null when cleared/unknown. */
export function parsePaletteChoice(next: string | undefined): PaletteId | null {
	if (next === undefined || !isPaletteId(next)) return null;
	return next;
}

export function readPalette(): PaletteId {
	if (typeof localStorage === 'undefined') return 'neutral';
	const stored = localStorage.getItem(paletteStorageKey);
	return stored !== null && isPaletteId(stored) ? stored : 'neutral';
}

export function applyPalette(id: PaletteId): void {
	document.documentElement.dataset.palette = id;
	localStorage.setItem(paletteStorageKey, id);
}
