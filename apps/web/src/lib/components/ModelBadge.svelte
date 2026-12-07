<script lang="ts">
	import { Badge } from '#lib/components/ui/badge';

	let {
		remote = false,
		decorative = false
	}: {
		remote?: boolean;
		decorative?: boolean;
	} = $props();
</script>

{#if remote}
	<Badge variant="secondary" aria-hidden={decorative ? 'true' : undefined}>Cloud</Badge>
{/if}
