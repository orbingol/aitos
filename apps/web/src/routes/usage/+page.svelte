<script lang="ts">
	import { resolve } from '$app/paths';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import { paths } from '#lib/nav';
	import type { PageProps } from './$types';

	// SvelteKit passes these props to every page. This page does not read them.
	// eslint-disable-next-line @typescript-eslint/no-unused-vars
	let { data, params }: PageProps = $props();

	const steps = [
		{
			title: 'Upload a CV',
			body: [
				{
					before: 'On ',
					href: paths.cvs,
					label: 'Manage CV / Resume',
					after: ', upload a PDF or Word resume. AiToS extracts the text from the file.'
				},
				'Open the CV and edit that text if the extraction needs a correction.'
			]
		},
		{
			title: 'Add a job description',
			body: [
				{
					before: 'On ',
					href: paths.jds,
					label: 'Manage JD',
					after: ', add the role you want the resume scored against.'
				},
				'Use a clear title and the full text of the role. Both are sent to the model.'
			]
		},
		{
			title: 'Install a local model',
			body: [
				{
					before: 'On ',
					href: paths.models,
					label: 'Manage AI Models',
					after:
						', install an Ollama model. Installation can take several minutes, and larger models need more memory.'
				},
				'The model stays on this machine. You can install more than one and choose later.'
			]
		},
		{
			title: 'Run an analysis',
			body: [
				{
					before: 'On ',
					href: paths.analyze,
					label: 'New Analysis',
					after: ', choose one CV, one job description, and one installed model.'
				},
				{
					before:
						'The report opens with the match score and a short written analysis. Earlier scores stay on ',
					href: paths.reports,
					label: 'Analysis Reports',
					after: ', where you can open one again or run it once more.'
				}
			]
		}
	] as const;

	const linkClass = 'text-foreground font-medium underline underline-offset-4';
</script>

<svelte:head>
	<title>How to use</title>
</svelte:head>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="How to use"
		description="Score a resume against a job with a model that runs on this machine."
	/>

	<ol class="flex flex-col">
		{#each steps as step, index (step.title)}
			<li class="relative flex gap-4">
				<div class="flex w-9 shrink-0 flex-col items-center" aria-hidden="true">
					<span
						class="bg-muted text-foreground flex size-9 items-center justify-center rounded-full text-sm font-semibold tabular-nums"
					>
						{index + 1}
					</span>
					{#if index < steps.length - 1}
						<span class="bg-border mt-2 w-px flex-1"></span>
					{/if}
				</div>
				<div class="min-w-0 flex-1 {index < steps.length - 1 ? 'pb-8' : ''}">
					<h2 class="text-base font-medium">{step.title}</h2>
					<div class="text-muted-foreground mt-2 space-y-2 text-sm">
						{#each step.body as paragraph, paragraphIndex (`${step.title}-${paragraphIndex}`)}
							<p>
								{#if typeof paragraph === 'string'}
									{paragraph}
								{:else}
									{paragraph.before}<a href={resolve(paragraph.href)} class={linkClass}
										>{paragraph.label}</a
									>{paragraph.after}
								{/if}
							</p>
						{/each}
					</div>
				</div>
			</li>
		{/each}
	</ol>
</div>
