<script lang="ts">
	import { Badge } from '#lib/components/ui/badge';
	import { cn } from '#lib/utils/index.js';
	import { scoreLabel, scoreTone, scoreToneClasses } from '#lib/utils/score';

	let { score }: { score: number | null | undefined } = $props();

	const tone = $derived(score == null ? null : scoreTone(score));
	const accessibleName = $derived(
		score == null ? 'Score unavailable' : `${score}% ${scoreLabel(score)}`
	);
</script>

<Badge
	variant="outline"
	role="img"
	aria-label={accessibleName}
	data-tone={tone ?? 'none'}
	class={cn(tone ? scoreToneClasses[tone].badge : 'text-muted-foreground')}
>
	{score == null ? 'N/A' : `${score}%`}
</Badge>
