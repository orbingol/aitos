<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import FileText from '@lucide/svelte/icons/file-text';
	import SearchIcon from '@lucide/svelte/icons/search';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '#lib/api/client';
	import { deleteCV, uploadCV, type CVListItem } from '#lib/api/cv';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import { Input } from '#lib/components/ui/input';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import { invalidateKeys } from '#lib/nav';
	import { debounce } from '#lib/utils/debounce';
	import { matchesSearch } from '#lib/utils/filter';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let uploading = $state(false);
	let searchQuery = $state('');
	let searchTerm = $state('');
	let deleteOpen = $state(false);
	let deleteTarget = $state<CVListItem | null>(null);
	let deleting = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);
	let mounted = true;

	const filtered = $derived(data.cvs.filter((cv) => matchesSearch(cv, searchTerm, ['filename'])));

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

	function selectedFile(event: Event): File | null {
		return fileAt(event.target) ?? fileAt(event.currentTarget);
	}

	function fileAt(target: EventTarget | null): File | null {
		if (target === null || typeof target !== 'object' || !('files' in target)) return null;
		const { files } = target as { files?: FileList | ArrayLike<File> | null };
		if (files == null) return null;
		const list = files as ArrayLike<File> & { item?: (index: number) => File | null };
		if (typeof list.item === 'function') {
			const file = list.item(0);
			if (file) return file;
		}
		return list[0] ?? null;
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

	function openUpload() {
		if (uploading) return;
		fileInput?.click();
	}

	async function onFileChange(event: Event) {
		const file = selectedFile(event);
		if (file === null || uploading) return;
		const input = event.currentTarget instanceof HTMLInputElement ? event.currentTarget : null;
		uploading = true;
		try {
			await uploadCV(file);
			toast.success(`Uploaded ${file.name}`);
			if (input !== null) input.value = '';
			await invalidate(invalidateKeys.cvs);
		} catch (error) {
			toast.error(messageFrom(error, 'Could not upload CV'));
		} finally {
			uploading = false;
		}
	}

	function requestDelete(cv: CVListItem) {
		deleteTarget = cv;
		deleteOpen = true;
	}

	async function confirmDelete() {
		const target = deleteTarget;
		deleteOpen = false;
		if (target === null || deleting) return;
		deleting = true;
		try {
			await deleteCV(target.id);
			toast.success(`Deleted ${target.filename}`);
			await invalidate(invalidateKeys.cvs);
		} catch (error) {
			toast.error(messageFrom(error, 'Could not delete CV'));
		} finally {
			deleting = false;
			deleteTarget = null;
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="Manage CVs and Resumes"
		description="PDF and Word resumes, and the text extracted from them."
	>
		{#snippet actions()}
			<input
				bind:this={fileInput}
				id="cv-upload"
				class="sr-only"
				type="file"
				accept=".pdf,.docx,.doc"
				disabled={uploading}
				aria-label="Upload CV"
				onchange={onFileChange}
			/>
			<Button type="button" onclick={openUpload} disabled={uploading} aria-busy={uploading}>
				Add New CV
			</Button>
		{/snippet}
	</PageHeader>

	{#if uploading}
		<div class="grid gap-2">
			<p role="status" class="text-muted-foreground text-sm">Uploading</p>
			<Skeleton class="h-9 w-full max-w-md" />
		</div>
	{/if}

	<label class="grid w-full max-w-md gap-2 text-sm font-medium">
		<span>Search CVs</span>
		<Input type="search" placeholder="Search CVs" value={searchQuery} oninput={onSearchInput} />
	</label>

	<section class="overflow-hidden rounded-xl border">
		<div class="border-b px-4 py-3">
			<h2 class="text-lg font-semibold tracking-tight">CVs ({filtered.length})</h2>
		</div>
		{#if filtered.length === 0}
			{#if data.cvs.length === 0}
				<EmptyState
					icon={FileText}
					title="No CVs uploaded yet"
					description="Upload a PDF or Word resume to get started."
				/>
			{:else}
				<EmptyState
					icon={SearchIcon}
					title="No CVs match your search"
					description="Try a different filename."
				/>
			{/if}
		{:else}
			<ul class="flex max-h-96 flex-col gap-2 overflow-y-auto p-2">
				{#each filtered as cv (cv.id)}
					<li class="flex items-start gap-2 rounded-lg border p-3">
						<a
							class="focus-visible:ring-ring min-w-0 flex-1 rounded-md outline-none focus-visible:ring-2"
							href={resolve('/manage/cv/[id]', { id: cv.id })}
						>
							<span class="block font-medium break-all">{cv.filename}</span>
							<time class="text-muted-foreground mt-1 block text-xs" datetime={cv.createdAt}>
								{formatCreatedAt(cv.createdAt)}
							</time>
						</a>
						<Button
							type="button"
							variant="destructive"
							size="icon"
							aria-label={`Delete ${cv.filename}`}
							title={`Delete ${cv.filename}`}
							disabled={deleting}
							onclick={() => requestDelete(cv)}
						>
							<Trash2 aria-hidden="true" />
						</Button>
					</li>
				{/each}
			</ul>
		{/if}
	</section>
</div>

<ConfirmDialog
	bind:open={deleteOpen}
	title="Delete CV"
	description={deleteTarget === null
		? 'Are you sure you want to delete this CV?'
		: `Are you sure you want to delete ${deleteTarget.filename}?`}
	confirmLabel="Delete"
	destructive
	onConfirm={confirmDelete}
/>
