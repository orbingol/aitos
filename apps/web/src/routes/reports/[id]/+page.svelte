<script lang="ts">
	import { goto, invalidate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
	import Briefcase from '@lucide/svelte/icons/briefcase';
	import FileText from '@lucide/svelte/icons/file-text';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { ApiError } from '#lib/api/client';
	import { deleteReport, type Report } from '#lib/api/report';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import ScoreRing from '#lib/components/ScoreRing.svelte';
	import { Button } from '#lib/components/ui/button';
	import { Skeleton } from '#lib/components/ui/skeleton';
	import * as Tabs from '#lib/components/ui/tabs';
	import { invalidateKeys } from '#lib/nav';
	import { scoreLabel } from '#lib/utils/score';
	import { cleanAnalysisContent } from '#lib/utils/textCleaner';
	import { toast } from 'svelte-sonner';
	import { submitReanalyze } from '../reanalyze';

	let { data }: { data: { report: Report; remote: boolean; providerLabel: string } } = $props();

	let reportTab = $state('human');
	let reanalyzing = $state(false);
	let deleting = $state(false);
	let deleteOpen = $state(false);
	let remoteOpen = $state(false);

	const confirmTitle = $derived(`Send this resume to ${data.providerLabel}?`);
	const confirmDescription = $derived(
		`${data.report.model} runs outside this machine through ${data.providerLabel}. ` +
			'The resume text is sent to that provider.'
	);

	const score = $derived(overallScore(data.report.jsonReport));
	const human = $derived(humanText(data.report.humanReport));
	const jsonText = $derived(JSON.stringify(data.report.jsonReport, null, 2));

	function overallScore(jsonReport: Report['jsonReport']): number {
		const value = jsonReport.overall_score;
		return typeof value === 'number' ? value : 0;
	}

	function humanText(content: string): string | null {
		const cleaned = cleanAnalysisContent(content);
		if (typeof cleaned !== 'string' || cleaned.trim().length === 0) return null;
		return cleaned;
	}

	function requestReanalyze() {
		if (reanalyzing || deleting) return;
		if (data.remote) {
			remoteOpen = true;
			return;
		}
		void runReanalyze();
	}

	async function runReanalyze() {
		if (reanalyzing || deleting) return;
		reanalyzing = true;
		try {
			await submitReanalyze(data.report.id, data.report.model, data.report.provider);
			toast.success('Report reanalyzed');
			await invalidate(invalidateKeys.reports);
		} catch (error) {
			toast.error(error instanceof ApiError ? error.message : 'Reanalysis failed');
		} finally {
			reanalyzing = false;
		}
	}

	async function removeReport() {
		if (deleting) return;
		deleting = true;
		try {
			await deleteReport(data.report.id);
			toast.success('Report deleted');
			await invalidate(invalidateKeys.reports);
			await goto(resolve('/reports'));
		} catch (error) {
			toast.error(error instanceof ApiError ? error.message : 'Could not delete the report');
		} finally {
			deleting = false;
		}
	}
</script>

<svelte:head>
	<title>Report</title>
</svelte:head>

<div class="flex w-full flex-col gap-8" aria-busy={reanalyzing || deleting}>
	<div class="flex flex-col gap-4">
		<Button variant="ghost" href={resolve('/reports')} class="w-fit px-2">
			<ArrowLeft aria-hidden="true" />
			Back to reports
		</Button>
		<PageHeader
			title="Report"
			description="The match score, the written analysis, and the documents behind them."
		>
			{#snippet actions()}
				<Button
					type="button"
					variant="outline"
					onclick={requestReanalyze}
					disabled={reanalyzing || deleting}
				>
					<RefreshCw aria-hidden="true" />
					Reanalyze
				</Button>
				<Button
					type="button"
					variant="destructive"
					onclick={() => (deleteOpen = true)}
					disabled={reanalyzing || deleting}
				>
					<Trash2 aria-hidden="true" />
					Delete report
				</Button>
			{/snippet}
		</PageHeader>
	</div>

	<section class="flex flex-col gap-6 sm:flex-row sm:items-center">
		<ScoreRing {score} size={96} />
		<div class="space-y-1">
			<p class="text-lg font-semibold">{scoreLabel(score)}</p>
			<p class="text-muted-foreground text-sm">Overall score</p>
		</div>
	</section>

	<dl class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
		<div class="space-y-1">
			<dt class="text-muted-foreground text-sm">Report ID</dt>
			<dd class="font-medium break-all">{data.report.id}</dd>
		</div>
		<div class="space-y-1">
			<dt class="text-muted-foreground text-sm">Model</dt>
			<dd class="font-medium">{data.report.model}</dd>
		</div>
		<div class="space-y-1">
			<dt class="text-muted-foreground text-sm">Provider</dt>
			<dd class="font-medium">{data.report.provider}</dd>
		</div>
		<div class="space-y-1">
			<dt class="text-muted-foreground text-sm">Resume</dt>
			<dd class="font-medium">{data.report.resume.filename}</dd>
		</div>
		<div class="space-y-1">
			<dt class="text-muted-foreground text-sm">Job title</dt>
			<dd class="font-medium">{data.report.jobDescription.title}</dd>
		</div>
	</dl>

	{#if reanalyzing}
		<div class="space-y-3" aria-hidden="true">
			<Skeleton class="h-4 w-48" />
			<Skeleton class="h-32 w-full" />
		</div>
	{/if}

	<Tabs.Root bind:value={reportTab}>
		<Tabs.List class="grid w-full grid-cols-2">
			<Tabs.Trigger value="human">Human report</Tabs.Trigger>
			<Tabs.Trigger value="json">JSON report</Tabs.Trigger>
		</Tabs.List>
		<Tabs.Content value="human" class="rounded-md border p-4">
			{#if human}
				<div class="text-sm leading-6 whitespace-pre-wrap">{human}</div>
			{:else}
				<p class="text-muted-foreground text-sm">No human-readable report available</p>
			{/if}
		</Tabs.Content>
		<Tabs.Content value="json">
			<pre
				class="bg-muted overflow-auto rounded-md p-4 font-mono text-xs leading-5">{jsonText}</pre>
		</Tabs.Content>
	</Tabs.Root>

	<section class="space-y-3" aria-labelledby="resume-heading">
		<h2 id="resume-heading" class="flex items-center gap-2 text-lg font-semibold">
			<FileText aria-hidden="true" class="size-4" />
			Resume
		</h2>
		<pre class="bg-muted max-h-96 overflow-auto rounded-md p-4 text-sm whitespace-pre-wrap">{data
				.report.resume.content}</pre>
	</section>

	<section class="space-y-3" aria-labelledby="job-heading">
		<h2 id="job-heading" class="flex items-center gap-2 text-lg font-semibold">
			<Briefcase aria-hidden="true" class="size-4" />
			Job description
		</h2>
		<h3 class="font-medium">{data.report.jobDescription.title}</h3>
		<pre class="bg-muted max-h-96 overflow-auto rounded-md p-4 text-sm whitespace-pre-wrap">{data
				.report.jobDescription.content}</pre>
	</section>

	<ConfirmDialog
		bind:open={remoteOpen}
		title={confirmTitle}
		description={confirmDescription}
		confirmLabel="Continue"
		onConfirm={() => {
			void runReanalyze();
		}}
	/>

	<ConfirmDialog
		bind:open={deleteOpen}
		title="Delete report"
		description="Are you sure you want to delete this report?"
		confirmLabel="Delete"
		destructive
		onConfirm={removeReport}
	/>
</div>
