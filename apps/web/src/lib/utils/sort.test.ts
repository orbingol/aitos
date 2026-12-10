import { describe, expect, it } from 'vitest';
import { compareBy } from './sort';

describe('compareBy', () => {
	it('returns 0 for ties and keeps equal strings in place', () => {
		const rows = [
			{ name: 'a', id: 1 },
			{ name: 'c', id: 2 },
			{ name: 'b', id: 3 },
			{ name: 'a', id: 4 }
		];

		expect(compareBy<{ name: string }>('name')({ name: 'Ada' }, { name: 'Ada' })).toBe(0);
		expect([...rows].sort(compareBy('name')).map((row) => row.id)).toEqual([1, 4, 3, 2]);
		expect([...rows].sort(compareBy('name', 'desc')).map((row) => row.id)).toEqual([2, 3, 1, 4]);
	});

	it('compares strings with localeCompare, including numeric-looking text', () => {
		const compare = compareBy<{ value: string }>('value');
		expect(compare({ value: 'a' }, { value: 'b' })).toBeLessThan(0);
		expect(compare({ value: 'b' }, { value: 'a' })).toBeGreaterThan(0);
		expect(compare({ value: '10' }, { value: '2' })).toBeLessThan(0);
	});

	it('compares numbers numerically and flips descending order', () => {
		const rows = [
			{ n: 2, id: 1 },
			{ n: 10, id: 2 },
			{ n: 2, id: 3 }
		];

		expect(compareBy<{ n: number }>('n')({ n: 2 }, { n: 2 })).toBe(0);
		expect([...rows].sort(compareBy('n')).map((row) => row.id)).toEqual([1, 3, 2]);
		expect([...rows].sort(compareBy('n', 'desc')).map((row) => row.id)).toEqual([2, 1, 3]);
	});

	it('compares date strings and Date objects by timestamp', () => {
		const compare = compareBy<{ at: string }>('at');
		expect(compare({ at: '2020-01-01T00:00:00.000Z' }, { at: '2020-01-01T00:00:00Z' })).toBe(0);
		expect(
			compare({ at: '2020-01-03T00:00:00Z' }, { at: '2020-01-01T00:00:00.000Z' })
		).toBeGreaterThan(0);
		expect(
			compareBy<{ at: string }>('at', 'desc')({ at: '2020-01-01' }, { at: '2021-06-15' })
		).toBeGreaterThan(0);

		const early = new Date('2019-01-01T00:00:00.000Z');
		const later = new Date('2019-06-01T00:00:00.000Z');
		const same = new Date(early.getTime());
		const byDate = compareBy<{ when: Date }>('when');
		const byDateDesc = compareBy<{ when: Date }>('when', 'desc');

		expect(byDate({ when: early }, { when: later })).toBeLessThan(0);
		expect(byDateDesc({ when: early }, { when: later })).toBeGreaterThan(0);
		expect(byDate({ when: early }, { when: same })).toBe(0);
		expect(byDateDesc({ when: early }, { when: same })).toBe(0);
	});

	it('treats NaN, mixed types, and unusable dates as ties', () => {
		const byNumber = compareBy<{ n: number }>('n');
		expect(byNumber({ n: Number.NaN }, { n: 1 })).toBe(0);
		expect(byNumber({ n: 1 }, { n: Number.NaN })).toBe(0);
		expect(byNumber({ n: Number.NaN }, { n: Number.NaN })).toBe(0);

		const byValue = compareBy<{ value: unknown }>('value');
		expect(byValue({ value: 2 }, { value: '2' })).toBe(0);
		expect(byValue({ value: '2020-01-01' }, { value: 1 })).toBe(0);

		const invalid = new Date(Number.NaN);
		const valid = new Date('2020-01-01T00:00:00.000Z');
		const byDate = compareBy<{ when: Date }>('when');
		expect(byDate({ when: invalid }, { when: valid })).toBe(0);
		expect(byDate({ when: valid }, { when: invalid })).toBe(0);

		const byText = compareBy<{ at: string }>('at');
		expect(byText({ at: '2020-01-01 00:00:00Z' }, { at: '2020-01-01T00:00:00Z' })).toBe(0);
		expect(byText({ at: '2020-01-01T00:00+00:00' }, { at: '2020-01-01T01:00+01:00' })).toBe(0);
	});
});
