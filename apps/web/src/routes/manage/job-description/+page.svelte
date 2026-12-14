<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import Briefcase from '@lucide/svelte/icons/briefcase';
	import SearchIcon from '@lucide/svelte/icons/search';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '#lib/api/client';
	import { createJD, deleteJD, type JDListItem } from '#lib/api/jd';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import * as Dialog from '#lib/components/ui/dialog';
	import { Input } from '#lib/components/ui/input';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import { Textarea } from '#lib/components/ui/textarea';
	import { invalidateKeys } from '#lib/nav';
	import { debounce } from '#lib/utils/debounce';
	import { matchesSearch } from '#lib/utils/filter';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let searchQuery = $state('');
	let searchTerm = $state('');
	let createOpen = $state(false);
	let newTitle = $state('');
	let newDescription = $state('');
	let newText = $state('');
	let creating = $state(false);
	let deleteOpen = $state(false);
	let deleteTarget = $state<JDListItem | null>(null);
	let deleting = $state(false);
	let mounted = true;

	const canCreate = $derived(newTitle.trim() !== '' && newText.trim() !== '');
	const filtered = $derived(
		data.jds.filter((jd) => matchesSearch(jd, searchTerm, ['title', 'description', 'id']))
	);

	const applySearch = debounce((value: string) => {
		if (!mounted) return;
		searchTerm = value;
	}, 150);

	$effect(() => {
		return () => {
			mounted = false;
		};
	});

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

	function jdLabel(jd: JDListItem): string {
		if (jd.title.trim() !== '') return jd.title;
		return `JD ${jd.id.slice(0, 8)}...`;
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

	function onSearchInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		searchQuery = value;
		applySearch(value);
	}

	function onTitleInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		newTitle = value;
	}

	function onDescriptionInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		newDescription = value;
	}

	function onTextInput(event: Event) {
		const value = controlValue(event);
		if (value === null) return;
		newText = value;
	}

	function openCreate() {
		createOpen = true;
	}

	function cancelCreate() {
		createOpen = false;
		newTitle = '';
		newDescription = '';
		newText = '';
	}

	async function submitCreate(event: SubmitEvent) {
		event.preventDefault();
		const title = newTitle.trim();
		const description = newDescription.trim();
		const text = newText.trim();
		if (title === '' || text === '' || creating) return;
		creating = true;
		try {
			await createJD(title, text, description);
			toast.success('Job description created');
			await invalidate(invalidateKeys.jds);
			newTitle = '';
			newDescription = '';
			newText = '';
			createOpen = false;
		} catch (error) {
			toast.error(messageFrom(error, 'Could not create job description'));
		} finally {
			creating = false;
		}
	}

	function requestDelete(jd: JDListItem) {
		deleteTarget = jd;
		deleteOpen = true;
	}

	async function confirmDelete() {
		const target = deleteTarget;
		deleteOpen = false;
		if (target === null || deleting) return;
		deleting = true;
		try {
			await deleteJD(target.id);
			toast.success(`Deleted ${jdLabel(target)}`);
			await invalidate(invalidateKeys.jds);
		} catch (error) {
			toast.error(messageFrom(error, 'Could not delete job description'));
		} finally {
			deleting = false;
			deleteTarget = null;
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader title="Manage Job Descriptions" description="Roles a resume is scored against.">
		{#snippet actions()}
			<Button type="button" onclick={openCreate}>Add New JD</Button>
		{/snippet}
	</PageHeader>

	<label class="grid w-full max-w-md gap-2 text-sm font-medium">
		<span>Search job descriptions</span>
		<Input
			type="search"
			placeholder="Search job descriptions"
			value={searchQuery}
			oninput={onSearchInput}
		/>
	</label>

	<section class="overflow-hidden rounded-xl border">
		<div class="border-b px-4 py-3">
			<h2 class="text-lg font-semibold tracking-tight">Job Descriptions ({filtered.length})</h2>
		</div>
		{#if filtered.length === 0}
			{#if data.jds.length === 0}
				<EmptyState
					icon={Briefcase}
					title="No job descriptions created yet"
					description="Create a job description to analyze a resume against it."
				/>
			{:else}
				<EmptyState
					icon={SearchIcon}
					title="No job descriptions match your search"
					description="Try a different title, description, or id."
				/>
			{/if}
		{:else}
			<ul class="flex max-h-96 flex-col gap-2 overflow-y-auto p-2">
				{#each filtered as jd (jd.id)}
					<li class="flex items-start gap-2 rounded-lg border p-3">
						<a
							class="focus-visible:ring-ring min-w-0 flex-1 rounded-md outline-none focus-visible:ring-2"
							href={resolve('/manage/job-description/[id]', { id: jd.id })}
						>
							<span class="block font-medium break-all">{jdLabel(jd)}</span>
							{#if jd.description.trim() !== ''}
								<span class="text-muted-foreground mt-1 line-clamp-2 block text-sm">
									{jd.description}
								</span>
							{/if}
							<time class="text-muted-foreground mt-1 block text-xs" datetime={jd.createdAt}>
								{formatCreatedAt(jd.createdAt)}
							</time>
						</a>
						<Button
							type="button"
							variant="destructive"
							size="icon"
							aria-label={`Delete ${jdLabel(jd)}`}
							title={`Delete ${jdLabel(jd)}`}
							disabled={deleting}
							onclick={() => requestDelete(jd)}
						>
							<Trash2 aria-hidden="true" />
						</Button>
					</li>
				{/each}
			</ul>
		{/if}
	</section>
</div>

<Dialog.Root bind:open={createOpen}>
	<Dialog.Content class="max-h-[90vh] overflow-y-auto sm:max-w-lg">
		<form class="grid gap-4" onsubmit={submitCreate}>
			<Dialog.Header>
				<Dialog.Title>Add New Job Description</Dialog.Title>
				<Dialog.Description>
					Add a title, an optional short description, and the job description text.
				</Dialog.Description>
			</Dialog.Header>
			<label class="grid gap-2 text-sm font-medium">
				<span>Job title</span>
				<Input value={newTitle} oninput={onTitleInput} disabled={creating} />
			</label>
			<label class="grid gap-2 text-sm font-medium">
				<span>Description (optional)</span>
				<Input value={newDescription} oninput={onDescriptionInput} disabled={creating} />
			</label>
			<label class="grid gap-2 text-sm font-medium">
				<span>Job description</span>
				<Textarea value={newText} oninput={onTextInput} rows={8} disabled={creating} />
			</label>
			{#if creating}
				<p role="status" class="text-muted-foreground text-sm">Creating</p>
				<Skeleton class="h-9 w-full" />
			{/if}
			<Dialog.Footer>
				<Button type="button" variant="outline" onclick={cancelCreate} disabled={creating}>
					Cancel
				</Button>
				<Button type="submit" disabled={!canCreate || creating}>Add JD</Button>
			</Dialog.Footer>
		</form>
	</Dialog.Content>
</Dialog.Root>

<ConfirmDialog
	bind:open={deleteOpen}
	title="Delete job description"
	description={deleteTarget === null
		? 'Are you sure you want to delete this job description?'
		: `Are you sure you want to delete ${jdLabel(deleteTarget)}?`}
	confirmLabel="Delete"
	destructive
	onConfirm={confirmDelete}
/>
