<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '#lib/api/client';
	import { updateJD } from '#lib/api/jd';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import { Input } from '#lib/components/ui/input';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import { Textarea } from '#lib/components/ui/textarea';
	import { invalidateKeys } from '#lib/nav';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let editing = $state(false);
	let draftTitle = $state('');
	let draftDescription = $state('');
	let draftText = $state('');
	let saving = $state(false);

	function wordCount(text: string): number {
		const trimmed = text.trim();
		if (trimmed === '') return 0;
		return trimmed.split(/\s+/).length;
	}

	const heading = $derived(
		data.jd.title.trim() === '' ? `JD ${data.jd.id.slice(0, 8)}...` : data.jd.title
	);
	const characters = $derived(data.jd.text.length);
	const words = $derived(wordCount(data.jd.text));
	const hasDescription = $derived(data.jd.description.trim() !== '');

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

	function onTitleInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		draftTitle = value;
	}

	function onDescriptionInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		draftDescription = value;
	}

	function onTextInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		draftText = value;
	}

	function beginEdit() {
		draftTitle = data.jd.title;
		draftDescription = data.jd.description;
		draftText = data.jd.text;
		editing = true;
	}

	function cancelEdit() {
		draftTitle = data.jd.title;
		draftDescription = data.jd.description;
		draftText = data.jd.text;
		editing = false;
	}

	async function saveJd(event: SubmitEvent) {
		event.preventDefault();
		if (saving) return;
		saving = true;
		try {
			await updateJD(data.jd.id, draftTitle, draftText, draftDescription.trim());
			toast.success('Job description saved');
			await invalidate(invalidateKeys.jds);
			editing = false;
		} catch (error) {
			toast.error(messageFrom(error, 'Could not save job description'));
		} finally {
			saving = false;
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader title={heading} description="The title and text used when this role is scored.">
		{#snippet actions()}
			{#if !editing}
				<Button type="button" variant="outline" onclick={beginEdit}>Edit</Button>
			{/if}
		{/snippet}
	</PageHeader>

	{#if !editing && hasDescription}
		<p class="text-muted-foreground text-sm">{data.jd.description}</p>
	{/if}

	<dl class="grid gap-3 text-sm sm:grid-cols-2">
		<div class="flex items-center justify-between gap-3 rounded-lg border px-3 py-2">
			<dt class="text-muted-foreground">Characters</dt>
			<dd>{characters}</dd>
		</div>
		<div class="flex items-center justify-between gap-3 rounded-lg border px-3 py-2">
			<dt class="text-muted-foreground">Words</dt>
			<dd>{words}</dd>
		</div>
		<div class="flex items-center justify-between gap-3 rounded-lg border px-3 py-2">
			<dt class="text-muted-foreground">ID</dt>
			<dd class="font-mono break-all">{data.jd.id}</dd>
		</div>
		<div class="flex items-center justify-between gap-3 rounded-lg border px-3 py-2">
			<dt class="text-muted-foreground">Created</dt>
			<dd>
				<time datetime={data.jd.createdAt}>{formatCreatedAt(data.jd.createdAt)}</time>
			</dd>
		</div>
	</dl>

	{#if editing}
		<form class="grid gap-4" onsubmit={saveJd}>
			<label class="grid gap-2 text-sm font-medium">
				<span>Job title</span>
				<Input value={draftTitle} oninput={onTitleInput} disabled={saving} />
			</label>
			<label class="grid gap-2 text-sm font-medium">
				<span>Description (optional)</span>
				<Input value={draftDescription} oninput={onDescriptionInput} disabled={saving} />
			</label>
			<label class="grid gap-2 text-sm font-medium">
				<span>Job description</span>
				<Textarea value={draftText} oninput={onTextInput} rows={16} disabled={saving} />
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
		<div role="region" aria-label="Job description" class="bg-muted max-h-[32rem] min-h-16 overflow-auto rounded-lg p-4 text-sm break-words whitespace-pre-wrap">{data.jd.text}</div>
	{/if}
</div>
