import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import ScoreBadge from './ScoreBadge.svelte';

describe('ScoreBadge', () => {
	afterEach(() => {
		cleanup();
	});

	it.each([
		[80, 'excellent', 'emerald-600', 'Excellent'],
		[79, 'good', 'emerald-500', 'Good'],
		[60, 'good', 'emerald-500', 'Good'],
		[59, 'fair', 'amber-500', 'Fair'],
		[40, 'fair', 'amber-500', 'Fair'],
		[39, 'poor', 'destructive', 'Poor'],
		[0, 'poor', 'destructive', 'Poor']
	] as const)('shows %s%% as %s', (score, tone, token, label) => {
		render(ScoreBadge, { props: { score } });

		const badge = screen.getByRole('img', { name: `${score}% ${label}` });
		expect(badge.getAttribute('data-tone')).toBe(tone);
		expect(badge.getAttribute('class')).toContain(token);
		expect(screen.getByText(`${score}%`)).toBeTruthy();
	});

	it.each([null, undefined] as const)('shows N/A when the score is %s', (score) => {
		render(ScoreBadge, { props: { score } });

		const badge = screen.getByRole('img', { name: 'Score unavailable' });
		expect(badge.getAttribute('data-tone')).toBe('none');
		expect(screen.getByText('N/A')).toBeTruthy();
	});
});
