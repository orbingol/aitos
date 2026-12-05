import { describe, expect, it } from 'vitest';
import { matchesSearch } from './filter';

type Report = {
	id: number;
	name: string;
	notes?: string | null;
	active?: boolean;
};

describe('matchesSearch', () => {
	const report: Report = { id: 42, name: 'Ada Lovelace', notes: null, active: true };

	it('matches everything when the term is empty or whitespace', () => {
		expect(matchesSearch(report, '', ['name'])).toBe(true);
		expect(matchesSearch(report, '   ', ['name'])).toBe(true);
	});

	it('matches a field case-insensitively and misses when nothing matches', () => {
		expect(matchesSearch(report, 'LOVELACE', ['name'])).toBe(true);
		expect(matchesSearch(report, 'grace', ['name', 'notes'])).toBe(false);
	});

	it('skips missing, null, and non-string fields, and can match numeric ids', () => {
		expect(matchesSearch(report, 'note', ['notes'])).toBe(false);
		const unnamed: Report = { id: 7, name: 'Ada' };
		expect(matchesSearch(unnamed, 'ada', ['notes'])).toBe(false);
		expect(matchesSearch(report, 'true', ['active'])).toBe(false);
		expect(matchesSearch(report, '42', ['id', 'name'])).toBe(true);
	});
});
