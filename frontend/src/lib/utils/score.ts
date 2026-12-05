export const SCORE_EXCELLENT = 80;
export const SCORE_GOOD = 60;
export const SCORE_FAIR = 40;

export type ScoreTone = 'excellent' | 'good' | 'fair' | 'poor';

const labels: Record<ScoreTone, string> = {
	excellent: 'Excellent',
	good: 'Good',
	fair: 'Fair',
	poor: 'Poor'
};

export function scoreTone(score: number): ScoreTone {
	if (score >= SCORE_EXCELLENT) return 'excellent';
	if (score >= SCORE_GOOD) return 'good';
	if (score >= SCORE_FAIR) return 'fair';
	return 'poor';
}

export function scoreLabel(score: number): string {
	return labels[scoreTone(score)];
}

export const scoreToneClasses: Record<ScoreTone, { badge: string; ring: string; value: string }> = {
	excellent: {
		badge: 'border-emerald-600/40 bg-emerald-600/15 text-emerald-700 dark:text-emerald-300',
		ring: 'stroke-emerald-600',
		value: 'text-emerald-700 dark:text-emerald-300'
	},
	good: {
		badge: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-600 dark:text-emerald-400',
		ring: 'stroke-emerald-500',
		value: 'text-emerald-600 dark:text-emerald-400'
	},
	fair: {
		badge: 'border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300',
		ring: 'stroke-amber-500',
		value: 'text-amber-700 dark:text-amber-300'
	},
	poor: {
		badge: 'border-destructive/40 bg-destructive/10 text-destructive',
		ring: 'stroke-destructive',
		value: 'text-destructive'
	}
};
