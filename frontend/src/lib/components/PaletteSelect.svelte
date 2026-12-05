<script lang="ts">
	import * as Select from '$lib/components/ui/select';
	import { applyPalette, isPaletteId, palettes, readPalette } from '$lib/theme/palette';

	let value = $state(readPalette());

	const items = palettes.map((palette) => ({ value: palette.id, label: palette.label }));
	const selected = $derived(palettes.find((palette) => palette.id === value) ?? palettes[0]);

	function choose(next: string | undefined) {
		if (next === undefined || !isPaletteId(next)) return;
		value = next;
		applyPalette(next);
	}
</script>

<Select.Root type="single" bind:value onValueChange={choose} {items}>
	<Select.Trigger
		class="h-9 w-fit gap-2 px-2 text-sm shadow-none [&_svg]:size-4"
		aria-label="Color palette"
	>
		<span
			class="size-4 shrink-0 rounded-full border border-black/15"
			style:background-color={selected.swatch}
		></span>
		{selected.label}
	</Select.Trigger>
	<Select.Content>
		{#each palettes as palette (palette.id)}
			<Select.Item value={palette.id} label={palette.label}>
				<span
					class="size-4 shrink-0 rounded-full border border-black/15"
					style:background-color={palette.swatch}
				></span>
				{palette.label}
			</Select.Item>
		{/each}
	</Select.Content>
</Select.Root>
