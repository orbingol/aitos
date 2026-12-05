<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import PaletteSelect from '#lib/components/PaletteSelect.svelte';
	import * as Sidebar from '#lib/components/ui/sidebar';
	import { cn } from '#lib/utils/index.js';
	import { navItems, paths } from '#lib/nav';

	const pathname = $derived(page.url.pathname);

	function isActive(href: string): boolean {
		if (href === '/') return pathname === '/';
		return pathname === href || pathname.startsWith(`${href}/`);
	}
</script>

<Sidebar.Root collapsible="offcanvas">
	<nav aria-label="Main" class="flex h-full flex-col">
		<Sidebar.Header class="px-4 py-3">
			<p class="text-sm font-semibold tracking-tight">AiToS</p>
		</Sidebar.Header>
		<Sidebar.Content>
			<Sidebar.Group>
				<Sidebar.Menu>
					{#each navItems as item (item.href)}
						{@const Icon = item.icon}
						{@const active = isActive(item.href)}
						{#if item.href === paths.usage}
							<Sidebar.MenuItem>
								<div class="px-2 py-2" role="separator" aria-orientation="horizontal">
									<div class="bg-sidebar-border h-px w-full"></div>
								</div>
							</Sidebar.MenuItem>
						{/if}
						<Sidebar.MenuItem>
							<a
								href={resolve(item.href)}
								aria-current={active ? 'page' : undefined}
								data-active={active ? 'true' : undefined}
								class={cn(
									'hover:bg-sidebar-accent hover:text-sidebar-accent-foreground focus-visible:ring-sidebar-ring flex items-center gap-2 rounded-md px-2 py-2 text-sm outline-none transition-colors focus-visible:ring-2',
									active && 'bg-sidebar-accent text-sidebar-accent-foreground font-medium'
								)}
							>
								<span
									class="inline-flex size-4 shrink-0 items-center justify-center [&_svg]:size-4"
								>
									<Icon />
								</span>
								<span>{item.label}</span>
							</a>
						</Sidebar.MenuItem>
					{/each}
				</Sidebar.Menu>
			</Sidebar.Group>
		</Sidebar.Content>
		<Sidebar.Footer class="items-start">
			<PaletteSelect />
		</Sidebar.Footer>
	</nav>
</Sidebar.Root>
