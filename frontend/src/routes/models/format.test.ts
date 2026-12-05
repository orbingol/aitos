import { describe, expect, it } from 'vitest';
import { formatBytes, formatModified } from './format';

describe('formatBytes', () => {
	it('formats bytes, KB, MB, and GB', () => {
		expect(formatBytes(0)).toBe('0 bytes');
		expect(formatBytes(-1)).toBe('0 bytes');
		expect(formatBytes(Number.NaN)).toBe('0 bytes');
		expect(formatBytes(1)).toBe('1 byte');
		expect(formatBytes(512)).toBe('512 bytes');
		expect(formatBytes(1024)).toBe('1 KB');
		expect(formatBytes(1536)).toBe('1.5 KB');
		expect(formatBytes(1024 ** 2)).toBe('1 MB');
		expect(formatBytes(1.5 * 1024 ** 3)).toBe('1.5 GB');
		expect(formatBytes(1024 ** 4)).toBe('1024 GB');
	});
});

describe('formatModified', () => {
	it('formats a UTC date and leaves invalid values unchanged', () => {
		const formatted = formatModified('2026-01-15T18:30:00.000Z');
		expect(formatted).toContain('Jan');
		expect(formatted).toContain('15');
		expect(formatted).toContain('2026');
		expect(formatted).not.toBe('2026-01-15T18:30:00.000Z');
		expect(formatModified('not-a-date')).toBe('not-a-date');
	});
});
