<script lang="ts">
	import { resolve } from '$app/paths';
	import { buttonVariants } from '$lib/components/ui/button';

	let { error = null }: { error?: { message?: string } | null } = $props();
</script>

<div class="flex flex-col items-start gap-4 py-10">
	<h1 class="text-2xl font-semibold tracking-tight">This page failed</h1>
	{#if error?.message}
		<p class="text-muted-foreground max-w-xl">{error.message}</p>
	{/if}
	<a href={resolve('/')} class={buttonVariants({ variant: 'outline' })}>Back to dashboard</a>
</div>
