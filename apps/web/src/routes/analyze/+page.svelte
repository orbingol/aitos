<script lang="ts">
	import { goto, invalidate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import Bot from '@lucide/svelte/icons/bot';
	import Briefcase from '@lucide/svelte/icons/briefcase';
	import FileText from '@lucide/svelte/icons/file-text';
	import { ApiError } from '#lib/api/client';
	import type { CVListItem } from '#lib/api/cv';
	import type { JDListItem } from '#lib/api/jd';
	import {
		initialModelChoice,
		isRemoteModel,
		modelChoiceKey,
		modelChoices,
		type ModelGroup
	} from '#lib/api/providers';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ModelBadge from '#lib/components/ModelBadge.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { Button } from '#lib/components/ui/button';
	import * as Card from '#lib/components/ui/card';
	import { Label } from '#lib/components/ui/label';
	import * as Select from '#lib/components/ui/select';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import { invalidateKeys } from '#lib/nav';
	import { toast } from 'svelte-sonner';
	import { submitAnalysis } from './submit';

	let {
		data
	}: {
		data: {
			cvs: CVListItem[];
			jds: JDListItem[];
			groups: ModelGroup[];
		};
	} = $props();

	let selectedCvId = $state('');
	let selectedJdId = $state('');
	let selectedKey = $state('');
	let submitting = $state(false);
	let confirmOpen = $state(false);

	const choices = $derived(modelChoices(data.groups));
	const modelItems = $derived(
		choices.map((choice) => ({ value: choice.key, label: choice.name }))
	);
	const selected = $derived(choices.find((choice) => choice.key === selectedKey) ?? null);
	const selectedCv = $derived(data.cvs.find((cv) => cv.id === selectedCvId) ?? null);
	const selectedJd = $derived(data.jds.find((jd) => jd.id === selectedJdId) ?? null);
	const canStart = $derived(
		selectedCvId !== '' && selectedJdId !== '' && selected !== null && !submitting
	);
	const confirmTitle = $derived(
		selected ? `Send this resume to ${selected.providerLabel}?` : 'Send this resume?'
	);
	const confirmDescription = $derived(
		selected
			? `${selected.name} runs outside this machine through ${selected.providerLabel}. ` +
				'The resume text is sent to that provider.'
			: 'This model runs outside this machine. The resume text is sent to that provider.'
	);

	$effect.pre(() => {
		if (choices.some((choice) => choice.key === selectedKey)) return;
		const next = initialModelChoice(choices)?.key ?? '';
		if (selectedKey !== next) selectedKey = next;
	});

	function selectModel(value: string | undefined) {
		if (typeof value === 'string') selectedKey = value;
	}

	function requestAnalysis() {
		const choice = selected;
		if (!canStart || choice === null) return;
		if (choice.remote) {
			confirmOpen = true;
			return;
		}
		void startAnalysis();
	}

	async function startAnalysis() {
		const choice = selected;
		if (!canStart || choice === null) return;
		submitting = true;
		try {
			const { reportId } = await submitAnalysis(
				selectedCvId,
				selectedJdId,
				choice.name,
				choice.providerId
			);
			toast.success('Analysis complete');
			await invalidate(invalidateKeys.reports);
			await goto(resolve('/reports/[id]', { id: reportId }));
		} catch (error) {
			toast.error(error instanceof ApiError ? error.message : 'Analysis failed');
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Start a New Analysis</title>
</svelte:head>

<div class="flex w-full flex-col gap-8" aria-busy={submitting}>
	<PageHeader
		title="Start a New Analysis"
		description="Score one resume against one role with the model you pick."
	/>

	<div class="grid gap-6 lg:grid-cols-3">
		<Card.Root>
			<Card.Header>
				<Card.Title>
					<h2 class="flex items-center gap-2 text-base font-medium">
						<FileText aria-hidden="true" class="size-4" />
						Select CV
					</h2>
				</Card.Title>
			</Card.Header>
			<Card.Content>
				{#if data.cvs.length === 0}
					<EmptyState icon={FileText} title="No CVs available" />
				{:else}
					<div
						role="radiogroup"
						aria-label="Select CV"
						class="flex max-h-60 flex-col gap-2 overflow-y-auto"
					>
						{#each data.cvs as cv (cv.id)}
							<label
								class="border-input hover:bg-accent has-[:checked]:border-primary has-[:checked]:bg-accent flex cursor-pointer items-start gap-3 rounded-md border px-3 py-2 text-sm"
							>
								<input
									class="mt-0.5 size-4"
									type="radio"
									name="cv"
									value={cv.id}
									aria-label={cv.filename}
									bind:group={selectedCvId}
									disabled={submitting}
								/>
								<span class="min-w-0 font-medium">{cv.filename}</span>
							</label>
						{/each}
					</div>
				{/if}
			</Card.Content>
		</Card.Root>

		<Card.Root>
			<Card.Header>
				<Card.Title>
					<h2 class="flex items-center gap-2 text-base font-medium">
						<Briefcase aria-hidden="true" class="size-4" />
						Select Job Description
					</h2>
				</Card.Title>
			</Card.Header>
			<Card.Content>
				{#if data.jds.length === 0}
					<EmptyState icon={Briefcase} title="No Job Descriptions available" />
				{:else}
					<div
						role="radiogroup"
						aria-label="Select Job Description"
						class="flex max-h-60 flex-col gap-2 overflow-y-auto"
					>
						{#each data.jds as jd (jd.id)}
							<label
								class="border-input hover:bg-accent has-[:checked]:border-primary has-[:checked]:bg-accent flex cursor-pointer items-start gap-3 rounded-md border px-3 py-2 text-sm"
							>
								<input
									class="mt-0.5 size-4"
									type="radio"
									name="jd"
									value={jd.id}
									aria-label={jd.title}
									bind:group={selectedJdId}
									disabled={submitting}
								/>
								<span class="min-w-0 font-medium">{jd.title}</span>
							</label>
						{/each}
					</div>
				{/if}
			</Card.Content>
		</Card.Root>

		<Card.Root>
			<Card.Header>
				<Card.Title>
					<h2 class="flex items-center gap-2 text-base font-medium">
						<Bot aria-hidden="true" class="size-4" />
						Analysis configuration
					</h2>
				</Card.Title>
			</Card.Header>
			<Card.Content class="gap-4">
				{#if choices.length === 0}
					<p class="text-muted-foreground text-sm">No models are available.</p>
				{:else}
					<div class="space-y-2">
						<Label id="ai-model-label" for="ai-model">AI Model</Label>
						<Select.Root
							type="single"
							bind:value={selectedKey}
							onValueChange={selectModel}
							items={modelItems}
							disabled={submitting}
						>
							<Select.Trigger id="ai-model" class="w-full" aria-label="AI Model">
								<span class="flex min-w-0 items-center gap-2">
									<Select.Value placeholder="Select a model" />
									<ModelBadge remote={selected?.remote ?? false} decorative />
								</span>
							</Select.Trigger>
							<Select.Content preventScroll={false}>
								{#each data.groups as group (group.provider.id)}
									{#if group.models.length > 0}
										<Select.Group>
											<Select.GroupHeading>{group.provider.label}</Select.GroupHeading>
											{#each group.models as model (`${group.provider.id}:${model.name}`)}
												{@const remote = isRemoteModel(model, group.provider)}
												<Select.Item
													value={modelChoiceKey(group.provider.id, model.name)}
													label={model.name}
													aria-label={model.name}
												>
													<span>{model.name}</span>
													<ModelBadge {remote} decorative />
												</Select.Item>
											{/each}
										</Select.Group>
									{/if}
								{/each}
							</Select.Content>
						</Select.Root>
					</div>
				{/if}

				<dl class="bg-muted space-y-2 rounded-lg p-4 text-sm">
					<div class="flex items-center justify-between gap-3">
						<dt class="font-medium">CV</dt>
						<dd class="truncate">{selectedCv?.filename ?? 'None selected'}</dd>
					</div>
					<div class="flex items-center justify-between gap-3">
						<dt class="font-medium">Job description</dt>
						<dd class="truncate">{selectedJd?.title ?? 'None selected'}</dd>
					</div>
					<div class="flex items-center justify-between gap-3">
						<dt class="font-medium">Model</dt>
						<dd class="truncate">{selected?.name ?? 'None selected'}</dd>
					</div>
				</dl>

				<Button type="button" class="w-full" disabled={!canStart} onclick={requestAnalysis}>
					{submitting ? 'Analyzing' : 'Start Analysis'}
				</Button>

				{#if submitting}
					<div class="space-y-2" aria-hidden="true">
						<Skeleton class="h-4 w-1/3" />
						<Skeleton class="h-20 w-full" />
					</div>
				{/if}
			</Card.Content>
		</Card.Root>
	</div>
</div>

<ConfirmDialog
	bind:open={confirmOpen}
	title={confirmTitle}
	description={confirmDescription}
	confirmLabel="Continue"
	onConfirm={() => {
		void startAnalysis();
	}}
/>
