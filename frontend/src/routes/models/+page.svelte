<script lang="ts">
	import { invalidate } from '$app/navigation';
	import Download from '@lucide/svelte/icons/download';
	import Bot from '@lucide/svelte/icons/bot';
	import Info from '@lucide/svelte/icons/info';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '$lib/api/client';
	import { deleteModel, getModels, pullModel, type OllamaTagsResponse } from '$lib/api/ollama';
	import ConfirmDialog from '$lib/components/ConfirmDialog.svelte';
	import EmptyState from '$lib/components/EmptyState.svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import { Button } from '$lib/components/ui/button';
	import { Card, CardContent, CardHeader } from '$lib/components/ui/card';
	import { Input } from '$lib/components/ui/input';
	import { Label } from '$lib/components/ui/label';
	import { invalidateKeys } from '$lib/nav';
	import { poll } from '$lib/utils/poll';
	import { formatBytes, formatModified } from './format';
	import type { ModelsPageData } from './+page';

	type InstalledModel = OllamaTagsResponse['models'][number];

	const POLL_INTERVAL_MS = 2000;
	const POLL_TIMEOUT_MS = 10 * 60 * 1000;

	let { data }: { data: ModelsPageData } = $props();

	let modelName = $state('');
	let installing = $state(false);
	let installStatus = $state('');
	let deleteOpen = $state(false);
	let pendingDelete = $state<InstalledModel | null>(null);
	let added = $state<InstalledModel[]>([]);
	let removedNames = $state<string[]>([]);
	let installController: AbortController | null = null;

	const recommended = $derived(data.recommended);
	const recommendedError = $derived(data.recommendedError);
	const firstRecommended = $derived(recommended[0]);
	const cannotInstall = $derived(modelName.trim().length === 0 || installing);
	const deleteTitle = $derived(pendingDelete ? `Delete ${pendingDelete.name}?` : 'Delete model');
	const deleteDescription = $derived(
		pendingDelete
			? `${pendingDelete.name} will be removed from Ollama on this machine.`
			: 'The model will be removed from Ollama on this machine.'
	);
	const models = $derived.by(() => visibleModels(data.models, added, removedNames));

	$effect(() => {
		return () => {
			installController?.abort();
		};
	});

	function modelKey(model: InstalledModel): string {
		return [
			model.name,
			model.size,
			model.modified_at,
			model.details?.family ?? '',
			model.details?.format ?? '',
			model.details?.parameter_size ?? '',
			model.details?.parent_model ?? ''
		].join('\0');
	}

	function visibleModels(
		server: InstalledModel[],
		pending: InstalledModel[],
		removed: string[]
	): InstalledModel[] {
		const hidden = new Set(removed);
		const serverByName = new Map(server.map((model) => [model.name, model]));
		const installs = pending.filter((model) => {
			if (hidden.has(model.name)) return false;
			const current = serverByName.get(model.name);
			return current === undefined || modelKey(current) !== modelKey(model);
		});
		const installNames = new Set(installs.map((model) => model.name));
		const base = server.filter((model) => !hidden.has(model.name) && !installNames.has(model.name));
		return [...base, ...installs];
	}

	function detailValue(value: string | undefined): string {
		if (value === undefined || value.trim().length === 0) return 'Unknown';
		return value;
	}

	function useModelName(name: string) {
		if (installing) return;
		modelName = name;
	}

	function errorMessage(error: unknown): string {
		if (error instanceof ApiError) return error.message;
		if (error instanceof Error && error.message.length > 0) return error.message;
		return 'Something went wrong.';
	}

	function isAbortError(error: unknown): boolean {
		return (
			typeof error === 'object' && error !== null && 'name' in error && error.name === 'AbortError'
		);
	}

	function refresh() {
		void invalidate(invalidateKeys.models);
	}

	function openDelete(model: InstalledModel) {
		pendingDelete = model;
		deleteOpen = true;
	}

	async function installModel() {
		const name = modelName.trim();
		if (name.length === 0 || installing) return;

		const controller = new AbortController();
		installController = controller;
		installing = true;
		installStatus = 'Starting installation...';

		try {
			const result = await pullModel(name);
			if (controller.signal.aborted) return;
			if (!result.success) {
				throw new Error(result.message || 'The model could not be installed.');
			}

			installStatus = `Installing ${name}...`;
			const installed = await poll(
				async () => {
					const response = await getModels();
					return response.models.find((model) => model.name === name) ?? null;
				},
				{
					intervalMs: POLL_INTERVAL_MS,
					timeoutMs: POLL_TIMEOUT_MS,
					signal: controller.signal
				}
			);
			if (controller.signal.aborted) return;

			removedNames = removedNames.filter((item) => item !== installed.name);
			added = [...added.filter((model) => model.name !== installed.name), installed];
			modelName = '';
			toast.success(`${name} installed`);
			await invalidate(invalidateKeys.models);
		} catch (error) {
			if (isAbortError(error) || controller.signal.aborted) return;
			toast.error(errorMessage(error));
		} finally {
			if (installController === controller) installController = null;
			if (!controller.signal.aborted) {
				installing = false;
				installStatus = '';
			}
		}
	}

	async function confirmDelete() {
		const model = pendingDelete;
		if (model === null) return;

		try {
			await deleteModel(model.name);
			added = added.filter((item) => item.name !== model.name);
			removedNames = [...removedNames, model.name];
			toast.success(`${model.name} deleted`);
			await invalidate(invalidateKeys.models);
		} catch (error) {
			toast.error(errorMessage(error));
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="Manage AI Models"
		description="Ollama models stored on this machine and used for scoring."
	>
		{#snippet actions()}
			<Button type="button" variant="outline" onclick={refresh}>
				<RefreshCw aria-hidden="true" />
				Refresh
			</Button>
		{/snippet}
	</PageHeader>

	<Card>
		<CardHeader>
			<h2 id="install-heading" class="text-lg font-semibold tracking-tight">Install a model</h2>
		</CardHeader>
		<CardContent>
			<form
				class="flex flex-col gap-4"
				aria-busy={installing}
				onsubmit={(event) => {
					event.preventDefault();
					void installModel();
				}}
			>
				<div class="flex flex-col gap-3 sm:flex-row sm:items-end">
					<div class="flex min-w-0 flex-1 flex-col gap-2">
						<Label for="model-name">Model name</Label>
						<Input
							id="model-name"
							type="text"
							autocomplete="off"
							spellcheck="false"
							placeholder="Enter an Ollama model tag"
							bind:value={modelName}
							disabled={installing}
						/>
					</div>
					<Button type="submit" disabled={cannotInstall}>
						{#if installing}
							<Loader2 aria-hidden="true" class="animate-spin" />
							Installing
						{:else}
							<Download aria-hidden="true" />
							Install
						{/if}
					</Button>
				</div>

				{#if installStatus}
					<p role="status" class="text-muted-foreground text-sm">{installStatus}</p>
				{/if}

				{#if recommendedError}
					<p role="alert" class="text-destructive text-sm">{recommendedError}</p>
				{/if}

				{#if recommended.length > 0}
					<div class="space-y-2">
						<h3 class="text-sm font-medium">Recommended models</h3>
						<div class="flex flex-wrap gap-2">
							{#each recommended as model (model.name)}
								<Button
									type="button"
									variant="outline"
									disabled={installing}
									onclick={() => useModelName(model.name)}
								>
									{model.name}
								</Button>
							{/each}
						</div>
					</div>
				{/if}
			</form>
		</CardContent>
	</Card>

	<section class="space-y-4" aria-labelledby="installed-heading">
		<h2 id="installed-heading" class="text-lg font-semibold tracking-tight">Installed models</h2>
		{#if models.length === 0}
			<EmptyState
				icon={Bot}
				title="No models installed"
				description="Install a model to analyze CVs."
			>
				{#if firstRecommended}
					<Button
						type="button"
						disabled={installing}
						onclick={() => useModelName(firstRecommended.name)}
					>
						Install {firstRecommended.name}
					</Button>
				{/if}
			</EmptyState>
		{:else}
			<ul class="flex flex-col gap-3">
				{#each models as model (model.name)}
					<li>
						<Card>
							<CardHeader>
								<div class="flex items-start justify-between gap-3">
									<h3 class="text-base font-medium">{model.name}</h3>
									<Button
										type="button"
										variant="destructive"
										size="sm"
										class="shrink-0"
										onclick={() => openDelete(model)}
									>
										<Trash2 aria-hidden="true" />
										Delete {model.name}
									</Button>
								</div>
							</CardHeader>
							<CardContent>
								<dl class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
									<div class="flex flex-col gap-0.5">
										<dt class="text-muted-foreground text-xs">Size</dt>
										<dd>{formatBytes(model.size)}</dd>
									</div>
									<div class="flex flex-col gap-0.5">
										<dt class="text-muted-foreground text-xs">Family</dt>
										<dd>{detailValue(model.details?.family)}</dd>
									</div>
									<div class="flex flex-col gap-0.5">
										<dt class="text-muted-foreground text-xs">Format</dt>
										<dd>{detailValue(model.details?.format)}</dd>
									</div>
									<div class="flex flex-col gap-0.5">
										<dt class="text-muted-foreground text-xs">Parameter size</dt>
										<dd>{detailValue(model.details?.parameter_size)}</dd>
									</div>
									<div class="flex flex-col gap-0.5">
										<dt class="text-muted-foreground text-xs">Modified</dt>
										<dd>{formatModified(model.modified_at)}</dd>
									</div>
									{#if model.details?.parent_model}
										<div class="flex flex-col gap-0.5">
											<dt class="text-muted-foreground text-xs">Parent model</dt>
											<dd>{model.details.parent_model}</dd>
										</div>
									{/if}
								</dl>
							</CardContent>
						</Card>
					</li>
				{/each}
			</ul>
		{/if}
	</section>

	<section aria-labelledby="notes-heading">
		<Card>
			<CardHeader>
				<h2 id="notes-heading" class="flex items-center gap-2 text-lg font-semibold tracking-tight">
					<Info aria-hidden="true" class="size-5" />
					Important notes
				</h2>
			</CardHeader>
			<CardContent>
				<ul class="text-muted-foreground list-disc space-y-1 pl-5 text-sm">
					<li>Model installation can take several minutes or more depending on its size.</li>
					<li>Larger models need more memory and disk space.</li>
					<li>Installed models stay on this machine in Ollama.</li>
					<li>You can install several models and choose one for each analysis.</li>
				</ul>
			</CardContent>
		</Card>
	</section>
</div>

<ConfirmDialog
	bind:open={deleteOpen}
	title={deleteTitle}
	description={deleteDescription}
	confirmLabel="Delete"
	destructive
	onConfirm={() => {
		void confirmDelete();
	}}
/>
