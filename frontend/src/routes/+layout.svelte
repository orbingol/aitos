<script lang="ts">
	import Moon from '@lucide/svelte/icons/moon';
	import Sun from '@lucide/svelte/icons/sun';
	import { ModeWatcher, mode, toggleMode } from 'mode-watcher';
	import AppFooter from '$lib/components/AppFooter.svelte';
	import AppSidebar from '$lib/components/AppSidebar.svelte';
	import * as Sidebar from '$lib/components/ui/sidebar';
	import { Toaster } from '$lib/components/ui/sonner';
	import { buttonVariants } from '$lib/components/ui/button';
	import { cn } from '$lib/utils/index.js';
	import type { LayoutProps } from './$types';
	import '../app.css';

	let { children }: LayoutProps = $props();
</script>

<ModeWatcher />
<Sidebar.Provider>
	<AppSidebar />
	<Sidebar.Inset>
		<header class="flex h-14 shrink-0 items-center gap-2 border-b px-4">
			<Sidebar.Trigger />
			<button
				type="button"
				class={cn(buttonVariants({ variant: 'ghost', size: 'icon-sm' }), 'ml-auto')}
				aria-label="Toggle color theme"
				onclick={() => toggleMode()}
			>
				{#if mode.current === 'dark'}
					<Sun />
				{:else}
					<Moon />
				{/if}
			</button>
		</header>
		<div class="flex-1 p-4 md:p-6">
			{@render children()}
		</div>
		<AppFooter />
	</Sidebar.Inset>
</Sidebar.Provider>
<Toaster />
