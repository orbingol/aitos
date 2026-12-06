<script lang="ts">
	import type { Component, Snippet } from 'svelte';

	let {
		icon: Icon,
		title,
		description,
		children
	}: {
		icon: Component;
		title: string;
		description?: string;
		children?: Snippet;
	} = $props();
</script>

<div class="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
	<div
		class="bg-muted text-muted-foreground flex size-12 items-center justify-center rounded-full [&_svg]:size-6"
	>
		<Icon />
	</div>
	<div class="max-w-sm space-y-1">
		<h2 class="text-lg font-semibold tracking-tight">{title}</h2>
		{#if description}
			<p class="text-muted-foreground text-sm">{description}</p>
		{/if}
	</div>
	{#if children}
		<div class="mt-2 flex items-center justify-center gap-2">
			{@render children()}
		</div>
	{/if}
</div>
