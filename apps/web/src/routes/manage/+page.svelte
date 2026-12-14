<script lang="ts">
	import { resolve } from '$app/paths';
	import Bot from '@lucide/svelte/icons/bot';
	import Briefcase from '@lucide/svelte/icons/briefcase';
	import FileText from '@lucide/svelte/icons/file-text';
	import type { Component } from 'svelte';
	import PageHeader from '#lib/components/PageHeader.svelte';
	import * as Card from '#lib/components/ui/card';
	import { paths } from '#lib/nav';

	const sections: {
		href: typeof paths.cvs | typeof paths.jds | typeof paths.models;
		title: string;
		description: string;
		icon: Component;
	}[] = [
		{
			href: paths.cvs,
			title: 'CV / Resume',
			description: 'Upload resumes, review extracted text, and edit before scoring.',
			icon: FileText
		},
		{
			href: paths.jds,
			title: 'Job description',
			description: 'Create and edit the roles you want resumes scored against.',
			icon: Briefcase
		},
		{
			href: paths.models,
			title: 'AI model',
			description: 'Install and manage local Ollama models used for analysis.',
			icon: Bot
		}
	];
</script>

<svelte:head>
	<title>Manage</title>
</svelte:head>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="Manage"
		description="Resumes, job descriptions, and the models that score them."
	/>

	<section aria-label="Manage sections" class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
		{#each sections as section (section.href)}
			{@const Icon = section.icon}
			<a
				href={resolve(section.href)}
				class="focus-visible:ring-ring block h-full rounded-xl focus-visible:ring-2 focus-visible:outline-none"
			>
				<Card.Root class="hover:bg-muted/40 h-full transition-colors">
					<Card.Header>
						<Card.Title class="flex items-center gap-2 text-base font-medium">
							<span
								class="bg-muted text-muted-foreground flex size-9 items-center justify-center rounded-full"
								aria-hidden="true"
							>
								<Icon class="size-4" />
							</span>
							{section.title}
						</Card.Title>
					</Card.Header>
					<Card.Content>
						<p class="text-muted-foreground text-sm">{section.description}</p>
					</Card.Content>
				</Card.Root>
			</a>
		{/each}
	</section>
</div>
