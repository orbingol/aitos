<script lang="ts">
	import { scoreLabel, scoreTone, scoreToneClasses } from '#lib/utils/score';

	let { score, size = 80 }: { score: number; size?: number } = $props();

	const tone = $derived(scoreTone(score));
	const styles = $derived(scoreToneClasses[tone]);
	const progress = $derived(Math.min(100, Math.max(0, score)));
	const frameStyle = $derived(`width: ${size}px; height: ${size}px`);
	const valueStyle = $derived(`font-size: ${Math.max(11, Math.round(size * 0.22))}px`);
</script>

<div
	class="relative inline-flex items-center justify-center"
	style={frameStyle}
	role="img"
	aria-label={`${score}% ${scoreLabel(score)}`}
	data-tone={tone}
>
	<svg viewBox="0 0 36 36" class="absolute inset-0 size-full -rotate-90" aria-hidden="true">
		<circle cx="18" cy="18" r="15.5" fill="none" class="stroke-muted" stroke-width="3" />
		<circle
			cx="18"
			cy="18"
			r="15.5"
			fill="none"
			class="{styles.ring} transition-all"
			stroke-width="3"
			stroke-linecap="round"
			stroke-dasharray="{progress} 100"
			pathLength="100"
		/>
	</svg>
	<span class="font-semibold tabular-nums {styles.value}" style={valueStyle}>
		{score}%
	</span>
</div>
