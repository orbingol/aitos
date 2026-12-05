<script lang="ts">
	import { resolve } from '$app/paths';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import * as Card from '$lib/components/ui/card';
	import type { PageProps } from './$types';

	// SvelteKit passes these props to every page. This page does not read them.
	// eslint-disable-next-line @typescript-eslint/no-unused-vars
	let { data, params }: PageProps = $props();
</script>

<svelte:head>
	<title>How to use</title>
</svelte:head>

<div class="flex w-full flex-col gap-8">
	<PageHeader
		title="How to use"
		description="Score a resume against a job with a model that runs on this machine."
	/>

	<ol class="flex max-w-3xl flex-col gap-4">
		<li>
			<Card.Root>
				<Card.Header>
					<h2 class="text-base font-medium">1. Upload a CV</h2>
				</Card.Header>
				<Card.Content class="text-muted-foreground space-y-2 text-sm">
					<p>
						On <a
							href={resolve('/cvs')}
							class="text-foreground font-medium underline underline-offset-4"
						>
							Manage CV / Resume
						</a>, upload a PDF or Word resume. AiToS extracts the text from the file.
					</p>
					<p>Open the CV and edit that text if the extraction needs a correction.</p>
				</Card.Content>
			</Card.Root>
		</li>
		<li>
			<Card.Root>
				<Card.Header>
					<h2 class="text-base font-medium">2. Add a job description</h2>
				</Card.Header>
				<Card.Content class="text-muted-foreground space-y-2 text-sm">
					<p>
						On
						<a
							href={resolve('/jds')}
							class="text-foreground font-medium underline underline-offset-4"
						>
							Manage JD
						</a>, add the role you want the resume scored against.
					</p>
					<p>Use a clear title and the full text of the role. Both are sent to the model.</p>
				</Card.Content>
			</Card.Root>
		</li>
		<li>
			<Card.Root>
				<Card.Header>
					<h2 class="text-base font-medium">3. Install a local model</h2>
				</Card.Header>
				<Card.Content class="text-muted-foreground space-y-2 text-sm">
					<p>
						On
						<a
							href={resolve('/models')}
							class="text-foreground font-medium underline underline-offset-4"
						>
							Manage AI Models
						</a>, install an Ollama model. Installation can take several minutes, and larger models
						need more memory.
					</p>
					<p>The model stays on this machine. You can install more than one and choose later.</p>
				</Card.Content>
			</Card.Root>
		</li>
		<li>
			<Card.Root>
				<Card.Header>
					<h2 class="text-base font-medium">4. Run an analysis</h2>
				</Card.Header>
				<Card.Content class="text-muted-foreground space-y-2 text-sm">
					<p>
						On
						<a
							href={resolve('/analyze')}
							class="text-foreground font-medium underline underline-offset-4"
						>
							New Analysis
						</a>, choose one CV, one job description, and one installed model.
					</p>
					<p>
						The report opens with the match score and a short written analysis. Earlier scores stay
						on
						<a
							href={resolve('/reports')}
							class="text-foreground font-medium underline underline-offset-4"
						>
							Analysis Reports
						</a>, where you can open one again or run it once more.
					</p>
				</Card.Content>
			</Card.Root>
		</li>
	</ol>
</div>
