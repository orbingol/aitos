<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '#lib/api/client';
	import { updateCV } from '#lib/api/cv';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import { Textarea } from '#lib/components/ui/textarea';
	import { invalidateKeys } from '#lib/nav';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let editing = $state(false);
	let draft = $state('');
	let saving = $state(false);

	function formatCreatedAt(iso: string): string {
		const date = new Date(iso);
		if (Number.isNaN(date.getTime())) return iso;
		return new Intl.DateTimeFormat('en-US', {
			dateStyle: 'medium',
			timeStyle: 'short',
			timeZone: 'UTC'
		}).format(date);
	}

	function messageFrom(error: unknown, fallback: string): string {
		return error instanceof ApiError ? error.message : fallback;
	}

	function controlValue(event: Event): string | null {
		const target = event.currentTarget ?? event.target;
		if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
			return target.value;
		}
		if (target !== null && typeof target === 'object' && 'value' in target) {
			const { value } = target;
			if (typeof value === 'string') return value;
		}
		return null;
	}

	function onDraftInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		draft = value;
	}

	function beginEdit() {
		draft = data.cv.text;
		editing = true;
	}

	function cancelEdit() {
		draft = data.cv.text;
		editing = false;
	}

	async function saveCv(event: SubmitEvent) {
		event.preventDefault();
		if (saving) return;
		saving = true;
		try {
			await updateCV(data.cv.id, draft);
			toast.success('CV saved');
			await invalidate(invalidateKeys.cvs);
			editing = false;
		} catch (error) {
			toast.error(messageFrom(error, 'Could not save CV'));
		} finally {
			saving = false;
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader title={data.cv.filename} description="The text scoring uses from this resume.">
		{#snippet actions()}
			{#if !editing}
				<Button type="button" variant="outline" onclick={beginEdit}>Edit</Button>
			{/if}
		{/snippet}
	</PageHeader>

	<dl class="grid gap-3 rounded-xl border p-4 text-sm sm:grid-cols-2">
		<div class="flex items-center justify-between gap-3">
			<dt class="text-muted-foreground">Filename</dt>
			<dd class="font-medium break-all">{data.cv.filename}</dd>
		</div>
		<div class="flex items-center justify-between gap-3">
			<dt class="text-muted-foreground">ID</dt>
			<dd class="font-mono break-all">{data.cv.id}</dd>
		</div>
		<div class="flex items-center justify-between gap-3 sm:col-span-2">
			<dt class="text-muted-foreground">Created</dt>
			<dd>
				<time datetime={data.cv.createdAt}>{formatCreatedAt(data.cv.createdAt)}</time>
			</dd>
		</div>
	</dl>

	{#if editing}
		<form class="grid gap-4" onsubmit={saveCv}>
			<label class="grid gap-2 text-sm font-medium">
				<span>CV text</span>
				<Textarea value={draft} oninput={onDraftInput} rows={16} disabled={saving} />
			</label>
			{#if saving}
				<p role="status" class="text-muted-foreground text-sm">Saving</p>
				<Skeleton class="h-24 w-full" />
			{/if}
			<div class="flex flex-wrap gap-2">
				<Button type="submit" disabled={saving}>Save</Button>
				<Button type="button" variant="outline" onclick={cancelEdit} disabled={saving}>
					Cancel
				</Button>
			</div>
		</form>
	{:else}
		<!-- prettier-ignore -->
		<div role="region" aria-label="CV text" class="bg-muted max-h-[32rem] min-h-16 overflow-auto rounded-lg p-4 font-mono text-sm break-words whitespace-pre-wrap">{data.cv.text}</div>
	{/if}
</div>
