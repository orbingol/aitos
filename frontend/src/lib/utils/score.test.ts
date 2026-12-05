import { describe, expect, it } from 'vitest';
import { scoreLabel, scoreTone } from './score';

describe('score', () => {
	it.each([
		[80, 'excellent', 'Excellent'],
		[79, 'good', 'Good'],
		[60, 'good', 'Good'],
		[59, 'fair', 'Fair'],
		[40, 'fair', 'Fair'],
		[39, 'poor', 'Poor'],
		[0, 'poor', 'Poor']
	] as const)('maps %s to %s / %s', (score, tone, label) => {
		expect(scoreTone(score)).toBe(tone);
		expect(scoreLabel(score)).toBe(label);
	});
});
