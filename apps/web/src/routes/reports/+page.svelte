<script lang="ts">
	import { resolve } from '$app/paths';
	import ArrowDown from '@lucide/svelte/icons/arrow-down';
	import ArrowUp from '@lucide/svelte/icons/arrow-up';
	import ChartColumn from '@lucide/svelte/icons/chart-column';
	import SearchIcon from '@lucide/svelte/icons/search';
	import type { ReportListItem } from '#lib/api/report';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import ScoreBadge from '#lib/components/ScoreBadge.svelte';
	import { Button } from '#lib/components/ui/button';
	import * as Card from '#lib/components/ui/card';
	import { Input } from '#lib/components/ui/input';
	import { Label } from '#lib/components/ui/label';
	import * as Select from '#lib/components/ui/select';
	import * as Table from '#lib/components/ui/table';
	import { debounce } from '#lib/utils/debounce';
	import { matchesSearch } from '#lib/utils/filter';
	import { compareBy, type SortDirection } from '#lib/utils/sort';
	import { onDestroy } from 'svelte';

	const sortKeys = ['createdAt', 'score', 'model'] as const;
	type ReportSortKey = (typeof sortKeys)[number];

	const sortItems: { value: ReportSortKey; label: string }[] = [
		{ value: 'createdAt', label: 'Date' },
		{ value: 'score', label: 'Score' },
		{ value: 'model', label: 'Model' }
	];

	let { data }: { data: { reports: ReportListItem[] } } = $props();

	let query = $state('');
	let search = $state('');
	let modelFilter = $state('all');
	let sortKey = $state<string>('createdAt');
	let direction = $state<SortDirection>('desc');
	let disposed = false;

	onDestroy(() => {
		disposed = true;
	});

	const updateSearch = debounce((value: string) => {
		if (disposed) return;
		search = value;
	}, 150);

	const modelNames = $derived.by(() => {
		const names: string[] = [];
		for (const report of data.reports) {
			if (!names.includes(report.model)) names.push(report.model);
		}
		return names;
	});

	const modelItems = $derived([
		{ value: 'all', label: 'All models' },
		...modelNames.map((name) => ({ value: name, label: name }))
	]);

	const activeSortKey = $derived(isReportSortKey(sortKey) ? sortKey : 'createdAt');

	const visibleReports = $derived.by(() => {
		const filtered = data.reports.filter((report) => {
			const modelMatches = modelFilter === 'all' || report.model === modelFilter;
			return (
				modelMatches &&
				matchesSearch(report, search, ['id', 'model', 'provider', 'cvFilename', 'jdTitle'])
			);
		});
		const compare = compareBy<Record<string, unknown>>(activeSortKey, direction);
		return [...filtered].sort((left, right) =>
			compare(
				left as unknown as Record<string, unknown>,
				right as unknown as Record<string, unknown>
			)
		);
	});

	function isReportSortKey(value: string): value is ReportSortKey {
		return (sortKeys as readonly string[]).includes(value);
	}

	function onSearchInput(event: Event) {
		const target = event.target;
		if (!(target instanceof HTMLInputElement) || target.id !== 'report-search') return;
		updateSearch(target.value);
	}

	function selectModel(value: string | undefined) {
		if (typeof value === 'string' && value.length > 0) modelFilter = value;
	}

	function selectSort(value: string | undefined) {
		if (value && isReportSortKey(value)) sortKey = value;
	}

	function toggleDirection() {
		direction = direction === 'asc' ? 'desc' : 'asc';
	}

	function formatReportDate(value: string): string {
		const timestamp = Date.parse(value);
		if (Number.isNaN(timestamp)) return value;
		return new Intl.DateTimeFormat(undefined, {
			dateStyle: 'medium',
			timeStyle: 'short'
		}).format(timestamp);
	}
</script>

<svelte:head>
	<title>Analysis Reports</title>
</svelte:head>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="Analysis Reports"
		description="Match scores, with the resume, role, model, and provider for each one."
	/>

	<Card.Root>
		<Card.Content>
			<div class="flex flex-col gap-4 lg:flex-row lg:items-end" oninput={onSearchInput}>
				<div class="min-w-0 flex-1 space-y-2">
					<Label for="report-search">Search reports</Label>
					<Input
						id="report-search"
						type="search"
						placeholder="Filename, job title, model, provider, or id"
						autocomplete="off"
						bind:value={query}
					/>
				</div>

				<div class="space-y-2 lg:w-48">
					<Label id="model-filter-label" for="model-filter">Model</Label>
					<Select.Root
						type="single"
						bind:value={modelFilter}
						onValueChange={selectModel}
						items={modelItems}
					>
						<Select.Trigger id="model-filter" class="w-full" aria-label="Model">
							<Select.Value placeholder="All models" />
						</Select.Trigger>
						<Select.Content preventScroll={false}>
							{#each modelItems as item (item.value)}
								<Select.Item value={item.value} label={item.label} />
							{/each}
						</Select.Content>
					</Select.Root>
				</div>

				<div class="space-y-2 lg:w-40">
					<Label id="sort-by-label" for="sort-by">Sort by</Label>
					<Select.Root
						type="single"
						bind:value={sortKey}
						onValueChange={selectSort}
						items={sortItems}
					>
						<Select.Trigger id="sort-by" class="w-full" aria-label="Sort by">
							<Select.Value placeholder="Date" />
						</Select.Trigger>
						<Select.Content preventScroll={false}>
							{#each sortItems as item (item.value)}
								<Select.Item value={item.value} label={item.label} />
							{/each}
						</Select.Content>
					</Select.Root>
				</div>

				<Button type="button" variant="outline" onclick={toggleDirection}>
					{#if direction === 'desc'}
						<ArrowDown aria-hidden="true" />
						Sort descending
					{:else}
						<ArrowUp aria-hidden="true" />
						Sort ascending
					{/if}
				</Button>
			</div>
		</Card.Content>
	</Card.Root>

	{#if visibleReports.length > 0}
		<Table.Root>
			<Table.Caption class="sr-only">Analysis reports</Table.Caption>
			<Table.Header>
				<Table.Row>
					<Table.Head scope="col">CV filename</Table.Head>
					<Table.Head scope="col">Job title</Table.Head>
					<Table.Head scope="col">Model</Table.Head>
					<Table.Head scope="col">Provider</Table.Head>
					<Table.Head scope="col">Score</Table.Head>
					<Table.Head scope="col">Date</Table.Head>
				</Table.Row>
			</Table.Header>
			<Table.Body>
				{#each visibleReports as report (report.id)}
					<Table.Row>
						<Table.Cell>
							<a
								class="focus-visible:ring-ring rounded-sm font-medium underline-offset-4 hover:underline focus-visible:ring-2"
								href={resolve('/reports/[id]', { id: report.id })}
							>
								{report.cvFilename}
							</a>
						</Table.Cell>
						<Table.Cell>{report.jdTitle}</Table.Cell>
						<Table.Cell>{report.model}</Table.Cell>
						<Table.Cell>{report.provider}</Table.Cell>
						<Table.Cell>
							<ScoreBadge score={report.score} />
						</Table.Cell>
						<Table.Cell>
							<time datetime={report.createdAt}>{formatReportDate(report.createdAt)}</time>
						</Table.Cell>
					</Table.Row>
				{/each}
			</Table.Body>
		</Table.Root>
	{:else if data.reports.length === 0}
		<EmptyState icon={ChartColumn} title="No reports available yet" />
	{:else}
		<EmptyState icon={SearchIcon} title="No reports match your filters" />
	{/if}
</div>
