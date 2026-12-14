<script lang="ts">
	import { invalidate } from '$app/navigation';
	import Download from '@lucide/svelte/icons/download';
	import Bot from '@lucide/svelte/icons/bot';
	import Info from '@lucide/svelte/icons/info';
	import Loader2 from '@lucide/svelte/icons/loader-2';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { SvelteMap } from 'svelte/reactivity';
	import { toast } from 'svelte-sonner';
	import { ApiError } from '#lib/api/client';
	import { deleteModel, pullModel } from '#lib/api/ollama';
	import { isRemoteModel, listProviderModels, type ProviderModel } from '#lib/api/providers';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ModelBadge from '#lib/components/ModelBadge.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import { Card, CardContent, CardHeader } from '#lib/components/ui/card';
	import { Input } from '#lib/components/ui/input';
	import { Label } from '#lib/components/ui/label';
	import { invalidateKeys } from '#lib/nav';
	import { poll } from '#lib/utils/poll';
	import { formatBytes, formatModified } from './format';
	import type { ModelsPageData, ModelsSection } from './+page';

	const POLL_INTERVAL_MS = 2000;
	const POLL_TIMEOUT_MS = 10 * 60 * 1000;

	let { data }: { data: ModelsPageData } = $props();

	let modelName = $state('');
	let installing = $state(false);
	let installStatus = $state('');
	let deleteOpen = $state(false);
	let pendingDelete = $state<{ providerId: string; model: ProviderModel } | null>(null);
	let added = $state<{ providerId: string; model: ProviderModel }[]>([]);
	let removed = $state<{ providerId: string; name: string }[]>([]);
	let installController: AbortController | null = null;

	const recommended = $derived(data.recommended);
	const recommendedError = $derived(data.recommendedError);
	const pageDescription =
		'Models from each configured provider. ' +
		'Pull and delete appear only when that provider allows them.';
	const firstRecommended = $derived(recommended[0]);
	const cannotInstall = $derived(modelName.trim().length === 0 || installing);
	const deleteTitle = $derived(
		pendingDelete ? `Delete ${pendingDelete.model.name}?` : 'Delete model'
	);
	const deleteDescription = $derived(
		pendingDelete
			? `${pendingDelete.model.name} will be removed from Ollama on this machine.`
			: 'The model will be removed from Ollama on this machine.'
	);
	const visibleByProvider = $derived.by(() => {
		const map = new SvelteMap<string, ProviderModel[]>();
		for (const section of data.sections) {
			map.set(section.provider.id, modelsFor(section));
		}
		return map;
	});

	$effect(() => {
		if (recommendedError) toast.error(recommendedError);
		for (const section of data.sections) {
			if (section.modelsError) toast.error(section.modelsError);
		}
	});

	$effect(() => {
		return () => {
			installController?.abort();
		};
	});

	function modelKey(model: ProviderModel): string {
		return [model.name, model.size ?? '', model.modifiedAt ?? '', String(model.remote)].join('\0');
	}

	function modelsFor(section: ModelsSection): ProviderModel[] {
		const pending = added
			.filter((item) => item.providerId === section.provider.id)
			.map((item) => item.model);
		const hidden = removed
			.filter((item) => item.providerId === section.provider.id)
			.map((item) => item.name);
		return visibleModels(section.models, pending, hidden);
	}

	function visibleModels(
		server: ProviderModel[],
		pending: ProviderModel[],
		hiddenNames: string[]
	): ProviderModel[] {
		const hidden = new Set(hiddenNames);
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

	function openDelete(providerId: string, model: ProviderModel) {
		pendingDelete = { providerId, model };
		deleteOpen = true;
	}

	async function installModel(providerId: string) {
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
					const response = await listProviderModels(providerId);
					return response.models.find((model) => model.name === name) ?? null;
				},
				{
					intervalMs: POLL_INTERVAL_MS,
					timeoutMs: POLL_TIMEOUT_MS,
					signal: controller.signal
				}
			);
			if (controller.signal.aborted) return;

			removed = removed.filter(
				(item) => item.providerId !== providerId || item.name !== installed.name
			);
			added = [
				...added.filter(
					(item) => item.providerId !== providerId || item.model.name !== installed.name
				),
				{ providerId, model: installed }
			];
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
		const pending = pendingDelete;
		if (pending === null) return;

		try {
			await deleteModel(pending.model.name);
			added = added.filter(
				(item) => item.providerId !== pending.providerId || item.model.name !== pending.model.name
			);
			removed = [...removed, { providerId: pending.providerId, name: pending.model.name }];
			toast.success(`${pending.model.name} deleted`);
			await invalidate(invalidateKeys.models);
		} catch (error) {
			toast.error(errorMessage(error));
		}
	}
</script>

<div class="flex w-full flex-col gap-8">
	<PageHeader title="Manage AI Models" description={pageDescription}>
		{#snippet actions()}
			<Button type="button" variant="outline" onclick={refresh}>
				<RefreshCw aria-hidden="true" />
				Refresh
			</Button>
		{/snippet}
	</PageHeader>

	{#if data.sections.length === 0}
		<EmptyState icon={Bot} title="No providers configured" />
	{:else}
		{#each data.sections as section (section.provider.id)}
			{@const models = visibleByProvider.get(section.provider.id) ?? []}
			<section class="space-y-4" aria-labelledby={`provider-${section.provider.id}`}>
				<h2 id={`provider-${section.provider.id}`} class="text-lg font-semibold tracking-tight">
					{section.provider.label}
				</h2>

				{#if section.provider.baseUrl}
					<p class="text-muted-foreground text-sm">
						Server:
						<span class="text-foreground ml-1 font-mono break-all">{section.provider.baseUrl}</span>
					</p>
				{/if}

				{#if section.modelsError}
					<p role="alert" class="text-destructive text-sm">{section.modelsError}</p>
				{/if}

				{#if section.provider.canPull}
					<Card>
						<CardHeader>
							<h3
								id={`install-${section.provider.id}`}
								class="text-lg font-semibold tracking-tight"
							>
								Install a model
							</h3>
						</CardHeader>
						<CardContent>
							<form
								class="flex flex-col gap-4"
								aria-busy={installing}
								onsubmit={(event) => {
									event.preventDefault();
									void installModel(section.provider.id);
								}}
							>
								<div class="flex flex-col gap-3 sm:flex-row sm:items-end">
									<div class="flex min-w-0 flex-1 flex-col gap-2">
										<Label for={`model-name-${section.provider.id}`}>Model name</Label>
										<Input
											id={`model-name-${section.provider.id}`}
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
										<h4 class="text-sm font-medium">Recommended models</h4>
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
				{/if}

				{#if !section.modelsError && models.length === 0}
					<EmptyState
						icon={Bot}
						title="No models installed"
						description={section.provider.canPull
							? 'Install a model to analyze CVs.'
							: 'This provider has no models.'}
					>
						{#if section.provider.canPull && firstRecommended}
							<Button
								type="button"
								disabled={installing}
								onclick={() => useModelName(firstRecommended.name)}
							>
								Install {firstRecommended.name}
							</Button>
						{/if}
					</EmptyState>
				{:else if !section.modelsError}
					<ul class="flex flex-col gap-3">
						{#each models as model (model.name)}
							<li>
								<Card>
									<CardHeader>
										<div class="flex items-start justify-between gap-3">
											<div class="flex min-w-0 items-center gap-2">
												<h3 class="text-base font-medium">{model.name}</h3>
												<ModelBadge remote={isRemoteModel(model, section.provider)} />
											</div>
											{#if section.provider.canDelete}
												<Button
													type="button"
													variant="destructive"
													size="sm"
													class="shrink-0"
													onclick={() => openDelete(section.provider.id, model)}
												>
													<Trash2 aria-hidden="true" />
													Delete {model.name}
												</Button>
											{/if}
										</div>
									</CardHeader>
									<CardContent>
										<dl class="grid gap-3 sm:grid-cols-2">
											<div class="flex flex-col gap-0.5">
												<dt class="text-muted-foreground text-xs">Size</dt>
												<dd>{model.size === undefined ? 'Unknown' : formatBytes(model.size)}</dd>
											</div>
											<div class="flex flex-col gap-0.5">
												<dt class="text-muted-foreground text-xs">Modified</dt>
												<dd>
													{model.modifiedAt ? formatModified(model.modifiedAt) : 'Unknown'}
												</dd>
											</div>
										</dl>
									</CardContent>
								</Card>
							</li>
						{/each}
					</ul>
				{/if}
			</section>
		{/each}
	{/if}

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
					<li>Local models stay on this machine. Cloud models run off this machine.</li>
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
