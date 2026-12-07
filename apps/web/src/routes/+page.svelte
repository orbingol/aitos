<script lang="ts">
	import { resolve } from '$app/paths';
	import Briefcase from '@lucide/svelte/icons/briefcase';
	import ChartColumn from '@lucide/svelte/icons/chart-column';
	import CircleCheck from '@lucide/svelte/icons/circle-check';
	import FilePlus from '@lucide/svelte/icons/file-plus';
	import FileText from '@lucide/svelte/icons/file-text';
	import Search from '@lucide/svelte/icons/search';
	import Upload from '@lucide/svelte/icons/upload';
	import type { Component } from 'svelte';
	import type { CVListItem } from '#lib/api/cv';
	import type { JDListItem } from '#lib/api/jd';
	import type { ReportListItem } from '#lib/api/report';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import ScoreBadge from '#lib/components/ScoreBadge.svelte';
	import { buttonVariants } from '#lib/components/ui/button';
	import * as Card from '#lib/components/ui/card';
	import { cn } from '#lib/utils/index.js';

	const successScore = 70;

	let {
		data
	}: {
		data: {
			cvs: CVListItem[];
			jds: JDListItem[];
			reports: ReportListItem[];
		};
	} = $props();

	const successRate = $derived(
		data.reports.length === 0
			? 0
			: Math.round(
					(data.reports.filter((report) => report.score > successScore).length /
						data.reports.length) *
						100
				)
	);

	const recentReports = $derived(
		[...data.reports]
			.sort(
				(left, right) => new Date(right.createdAt).getTime() - new Date(left.createdAt).getTime()
			)
			.slice(0, 5)
	);

	function shortId(id: string): string {
		return id.length <= 8 ? id : `${id.slice(0, 8)}…`;
	}

	function formatWhen(value: string): string {
		const date = new Date(value);
		return `${date.toLocaleDateString()} at ${date.toLocaleTimeString()}`;
	}
</script>

{#snippet statCard(
	href: '/' | '/cvs' | '/jds' | '/reports',
	label: string,
	value: string,
	icon: Component,
	detail?: string
)}
	{@const Icon = icon}
	<a
		href={resolve(href)}
		class="focus-visible:ring-ring block h-full rounded-xl focus-visible:ring-2 focus-visible:outline-none"
	>
		<Card.Root class="hover:bg-muted/40 h-full transition-colors">
			<Card.Header>
				<Card.Description>{label}</Card.Description>
				<Card.Title class="text-3xl font-semibold tracking-tight">{value}</Card.Title>
				<Card.Action>
					<span
						class="bg-muted text-muted-foreground flex size-10 items-center justify-center rounded-full"
						aria-hidden="true"
					>
						<Icon class="size-4" />
					</span>
				</Card.Action>
			</Card.Header>
			{#if detail}
				<Card.Content>
					<p class="text-muted-foreground text-sm">{detail}</p>
				</Card.Content>
			{/if}
		</Card.Root>
	</a>
{/snippet}

<div class="flex w-full flex-col gap-8">
	<PageHeader title="Dashboard" description="Resumes, roles, and the latest match scores." />

	<section aria-label="Summary" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
		{@render statCard('/cvs', 'Total CVs', String(data.cvs.length), FileText)}
		{@render statCard('/jds', 'Job Descriptions', String(data.jds.length), Briefcase)}
		{@render statCard('/reports', 'Analysis Reports', String(data.reports.length), ChartColumn)}
		{@render statCard(
			'/reports',
			'Success Rate',
			`${successRate}%`,
			CircleCheck,
			`Reports with a score above ${successScore}`
		)}
	</section>

	<div class="grid gap-6 lg:grid-cols-2">
		<section aria-labelledby="quick-actions-heading">
			<Card.Root class="h-full">
				<Card.Header>
					<h2 id="quick-actions-heading" class="text-base font-medium">Quick actions</h2>
				</Card.Header>
				<Card.Content class="gap-2">
					<a href={resolve('/analyze')} class={cn(buttonVariants(), 'w-full justify-start')}>
						<Search />
						New Analysis
					</a>
					<a
						href={resolve('/cvs')}
						class={cn(buttonVariants({ variant: 'outline' }), 'w-full justify-start')}
					>
						<Upload />
						Upload CV
					</a>
					<a
						href={resolve('/jds')}
						class={cn(buttonVariants({ variant: 'outline' }), 'w-full justify-start')}
					>
						<FilePlus />
						Create Job Description
					</a>
				</Card.Content>
			</Card.Root>
		</section>

		<section aria-labelledby="recent-reports-heading">
			<Card.Root class="h-full">
				<Card.Header>
					<h2 id="recent-reports-heading" class="text-base font-medium">Recent reports</h2>
				</Card.Header>
				<Card.Content>
					{#if recentReports.length === 0}
						<EmptyState
							icon={ChartColumn}
							title="No reports yet"
							description="Run your first analysis."
						>
							<a href={resolve('/analyze')} class={buttonVariants()}>Start Analysis</a>
						</EmptyState>
					{:else}
						<ul class="flex flex-col gap-2">
							{#each recentReports as report (report.id)}
								<li>
									<a
										href={resolve('/reports/[id]', { id: report.id })}
										class="hover:bg-muted/50 focus-visible:ring-ring flex flex-col gap-2 rounded-lg px-3 py-3 transition-colors focus-visible:ring-2 focus-visible:outline-none"
									>
										<span class="flex flex-wrap items-center gap-2">
											<span
												class="bg-muted text-muted-foreground rounded px-1.5 py-0.5 font-mono text-xs"
											>
												ID: {shortId(report.id)}
											</span>
											<ScoreBadge score={report.score} />
										</span>
										<span class="flex flex-col gap-1 text-sm">
											<span>
												<span class="text-muted-foreground">CV</span>
												<span class="font-medium">{report.cvFilename}</span>
											</span>
											<span>
												<span class="text-muted-foreground">Job</span>
												<span class="font-medium">{report.jdTitle}</span>
											</span>
											<span>
												<span class="text-muted-foreground">Model</span>
												{report.model}
											</span>
											<span>
												<span class="text-muted-foreground">Provider</span>
												{report.provider}
											</span>
										</span>
										<time class="text-muted-foreground text-xs" datetime={report.createdAt}>
											{formatWhen(report.createdAt)}
										</time>
									</a>
								</li>
							{/each}
						</ul>
					{/if}
				</Card.Content>
			</Card.Root>
		</section>
	</div>
</div>
