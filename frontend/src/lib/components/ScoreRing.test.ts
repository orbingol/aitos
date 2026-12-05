import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it } from 'vitest';
import ScoreRing from './ScoreRing.svelte';

describe('ScoreRing', () => {
	afterEach(() => {
		cleanup();
	});

	it.each([
		[80, 'excellent', 'stroke-emerald-600', 'Excellent'],
		[79, 'good', 'stroke-emerald-500', 'Good'],
		[60, 'good', 'stroke-emerald-500', 'Good'],
		[59, 'fair', 'stroke-amber-500', 'Fair'],
		[40, 'fair', 'stroke-amber-500', 'Fair'],
		[39, 'poor', 'stroke-destructive', 'Poor'],
		[0, 'poor', 'stroke-destructive', 'Poor']
	] as const)('draws %s%% as %s', (score, tone, token, label) => {
		render(ScoreRing, { props: { score } });

		const ring = screen.getByRole('img', { name: `${score}% ${label}` });
		expect(ring.getAttribute('data-tone')).toBe(tone);
		expect(ring.querySelectorAll('circle')[1]?.getAttribute('class')).toContain(token);
		expect(screen.getByText(`${score}%`)).toBeTruthy();
	});

	it('uses an 80px ring unless a size is provided', () => {
		const view = render(ScoreRing, { props: { score: 80 } });
		const ring = screen.getByRole('img', { name: '80% Excellent' });
		expect((ring as HTMLElement).style.width).toBe('80px');
		expect((ring as HTMLElement).style.height).toBe('80px');
		view.unmount();

		render(ScoreRing, { props: { score: 80, size: 120 } });
		const sized = screen.getByRole('img', { name: '80% Excellent' });
		expect((sized as HTMLElement).style.width).toBe('120px');
	});
});
