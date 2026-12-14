import { goto, invalidate } from '$app/navigation';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { toast } from 'svelte-sonner';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { listCVs } from '#lib/api/cv';
import { listJDs } from '#lib/api/jd';
import {
	listProviderModels,
	listProviders,
	type Provider,
	type ProviderModel
} from '#lib/api/providers';
import { load } from './+page';
import AnalyzePage from './+page.svelte';
import { submitAnalysis } from './submit';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(),
	invalidate: vi.fn()
}));

vi.mock('$app/paths', () => ({
	resolve: (path: string, params?: Record<string, string>) => {
		if (!params) return path;
		return Object.entries(params).reduce(
			(resolved, [key, value]) => resolved.replaceAll(`[${key}]`, encodeURIComponent(value)),
			path
		);
	}
}));

vi.mock('#lib/api/cv', () => ({
	listCVs: vi.fn()
}));

vi.mock('#lib/api/jd', () => ({
	listJDs: vi.fn()
}));

vi.mock('#lib/api/providers', async () => {
	const actual = await vi.importActual<typeof import('#lib/api/providers')>('#lib/api/providers');
	return {
		...actual,
		listProviders: vi.fn(),
		listProviderModels: vi.fn()
	};
});

vi.mock('./submit', () => ({
	submitAnalysis: vi.fn()
}));

vi.mock('svelte-sonner', () => ({
	toast: {
		success: vi.fn(),
		error: vi.fn()
	}
}));

const ada = {
	id: 'cv-1',
	filename: 'Ada Lovelace.pdf',
	createdAt: '2024-01-01T00:00:00.000Z',
	preview: 'Mathematician'
};

const grace = {
	id: 'cv-2',
	filename: 'Grace Hopper.pdf',
	createdAt: '2024-01-02T00:00:00.000Z',
	preview: 'Compiler'
};

const engineer = {
	id: 'jd-1',
	title: 'Staff Engineer',
	description: 'Systems',
	createdAt: '2024-02-01T00:00:00.000Z'
};

const researcher = {
	id: 'jd-2',
	title: 'Researcher',
	description: 'Papers',
	createdAt: '2024-02-02T00:00:00.000Z'
};

function provider(overrides: Partial<Provider> = {}): Provider {
	return {
		id: 'ollama',
		label: 'Ollama',
		kind: 'ollama',
		remote: false,
		canPull: true,
		canDelete: true,
		healthy: true,
		...overrides
	};
}

function model(overrides: Partial<ProviderModel> = {}): ProviderModel {
	return { name: 'llama3', remote: false, ...overrides };
}

const llama = model({ name: 'llama3', size: 10 });
const qwen = model({ name: 'qwen', size: 20 });
const ollama = provider();
const compatible = provider({
	id: 'openai-compatible',
	label: 'OpenAI-compatible',
	kind: 'openai-compatible',
	remote: true,
	canPull: false,
	canDelete: false
});

function pageData(
	overrides: Partial<{
		cvs: (typeof ada)[];
		jds: (typeof engineer)[];
		groups: { provider: Provider; models: ProviderModel[] }[];
	}> = {}
) {
	return {
		cvs: [ada, grace],
		jds: [engineer, researcher],
		groups: [{ provider: ollama, models: [llama, qwen] }],
		...overrides
	};
}

async function renderPage(data: ReturnType<typeof pageData>) {
	const view = render(AnalyzePage, { props: { data } });
	await tick();
	return view;
}

function startButton() {
	return screen.getByRole('button', { name: 'Start Analysis' }) as HTMLButtonElement;
}

function summary(term: string) {
	return screen.getByText(term).parentElement?.textContent ?? '';
}

async function chooseCvAndJob() {
	await fireEvent.click(screen.getByRole('radio', { name: 'Grace Hopper.pdf' }));
	await fireEvent.click(screen.getByRole('radio', { name: 'Researcher' }));
}

async function chooseModelOption(name: string) {
	const option = await screen.findByRole('option', { name });
	const pointer = {
		pointerId: 1,
		pointerType: 'mouse',
		button: 0,
		clientX: 1,
		clientY: 1
	};
	await fireEvent.pointerDown(option, pointer);
	await fireEvent.pointerUp(option, pointer);
	await tick();
}

describe('analyze load', () => {
	afterEach(() => {
		vi.clearAllMocks();
	});

	it('loads CVs, job descriptions, and models grouped by provider', async () => {
		let release: () => void = () => {};
		const gate = new Promise<void>((resolve) => {
			release = resolve;
		});
		vi.mocked(listCVs).mockImplementation(async () => {
			await gate;
			return [ada];
		});
		vi.mocked(listJDs).mockImplementation(async () => {
			await gate;
			return [engineer];
		});
		vi.mocked(listProviders).mockImplementation(async () => {
			await gate;
			return { providers: [ollama, compatible] };
		});
		vi.mocked(listProviderModels).mockImplementation(async (id) => {
			if (id === 'openai-compatible') return { models: [model({ name: 'mock-compat' })] };
			return { models: [llama] };
		});

		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		const pending = load({ fetch: fetchImpl, depends });

		expect(depends.mock.calls).toEqual([['app:cvs'], ['app:jds'], ['app:models']]);
		expect(listCVs).toHaveBeenCalledWith(fetchImpl);
		expect(listJDs).toHaveBeenCalledWith(fetchImpl);
		expect(listProviders).toHaveBeenCalledWith(fetchImpl);
		expect(listProviderModels).not.toHaveBeenCalled();

		release();
		await expect(pending).resolves.toEqual({
			cvs: [ada],
			jds: [engineer],
			groups: [
				{ provider: ollama, models: [llama] },
				{ provider: compatible, models: [model({ name: 'mock-compat' })] }
			]
		});
		expect(listProviderModels).toHaveBeenCalledWith('ollama', fetchImpl);
		expect(listProviderModels).toHaveBeenCalledWith('openai-compatible', fetchImpl);
	});
});

describe('Start a New Analysis page', () => {
	beforeEach(() => {
		vi.mocked(goto).mockResolvedValue(undefined);
		vi.mocked(invalidate).mockResolvedValue(undefined);
		vi.mocked(submitAnalysis).mockResolvedValue({ reportId: 'report-1' });
	});

	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
	});

	it('disables Start Analysis until a CV, a job description, and a model are selected', async () => {
		await renderPage(pageData());

		expect(startButton().disabled).toBe(true);
		expect(summary('CV')).toContain('None selected');
		expect(summary('Job description')).toContain('None selected');
		expect(summary('Model')).toContain('llama3');
		expect(screen.getByRole('combobox', { name: 'AI Model' })).toBeTruthy();

		await fireEvent.click(screen.getByRole('radio', { name: 'Ada Lovelace.pdf' }));
		expect(startButton().disabled).toBe(true);

		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(false);
	});

	it('stays disabled when the CV is not selected', async () => {
		await renderPage(pageData());
		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(true);
	});

	it('stays disabled when no model is installed', async () => {
		await renderPage(pageData({ groups: [{ provider: ollama, models: [] }] }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Ada Lovelace.pdf' }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(true);
		expect(screen.getByText('No models are available.')).toBeTruthy();
		expect(summary('CV')).toContain('Ada Lovelace.pdf');
		expect(summary('Job description')).toContain('Staff Engineer');
		expect(summary('Model')).toContain('None selected');
	});

	it('shows empty states when nothing is available to choose', async () => {
		await renderPage(pageData({ cvs: [], jds: [], groups: [{ provider: ollama, models: [] }] }));
		expect(screen.getByRole('heading', { name: 'No CVs available' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'No Job Descriptions available' })).toBeTruthy();
		expect(startButton().disabled).toBe(true);
	});

	it('groups models by provider and keeps the option name as the model', async () => {
		await renderPage(
			pageData({
				groups: [
					{
						provider: compatible,
						models: [model({ name: 'mock-compat', remote: false })]
					},
					{
						provider: ollama,
						models: [
							model({ name: 'gemma3:latest', remote: false }),
							model({ name: 'gemma3:cloud', remote: true })
						]
					}
				]
			})
		);

		expect(summary('Model')).toContain('gemma3:latest');
		await fireEvent.click(screen.getByRole('combobox', { name: 'AI Model' }));

		expect(await screen.findByText('OpenAI-compatible')).toBeTruthy();
		expect(screen.getByText('Ollama')).toBeTruthy();
		const local = screen.getByRole('option', { name: /^gemma3:latest$/ });
		expect(local.textContent).not.toContain('Cloud');
		const cloud = screen.getByRole('option', { name: /^gemma3:cloud$/ });
		expect(cloud.textContent).toContain('Cloud');
		const compatOption = screen.getByRole('option', { name: /^mock-compat$/ });
		expect(compatOption.textContent).toContain('Cloud');
	});

	it('toasts an API error and stays on the page', async () => {
		vi.mocked(submitAnalysis).mockRejectedValue(new ApiError(503, 'Ollama is offline'));
		await renderPage(pageData());
		await chooseCvAndJob();
		await fireEvent.click(startButton());

		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Ollama is offline');
		});
		expect(goto).not.toHaveBeenCalled();
		expect(invalidate).not.toHaveBeenCalled();
		expect(startButton().disabled).toBe(false);
		expect(screen.queryByRole('alertdialog')).toBeNull();
	});

	it('starts a local model without asking for confirmation', async () => {
		let finish: (value: { reportId: string }) => void = () => {};
		vi.mocked(submitAnalysis).mockImplementation(
			() =>
				new Promise((resolve) => {
					finish = resolve;
				})
		);

		await renderPage(pageData());
		await chooseCvAndJob();
		await fireEvent.click(startButton());

		const pending = screen.getByRole('button', { name: 'Analyzing' }) as HTMLButtonElement;
		expect(pending.disabled).toBe(true);
		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();
		expect(screen.queryByRole('alertdialog')).toBeNull();
		expect(submitAnalysis).toHaveBeenCalledWith('cv-2', 'jd-2', 'llama3', 'ollama');

		finish({ reportId: 'report-9' });
		await vi.waitFor(() => {
			expect(goto).toHaveBeenCalledWith('/reports/report-9');
		});
		expect(toast.success).toHaveBeenCalledWith('Analysis complete');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('asks before a remote model and does not submit until confirm', async () => {
		await renderPage(
			pageData({
				groups: [
					{
						provider: compatible,
						models: [model({ name: 'mock-compat', remote: false })]
					}
				]
			})
		);
		await chooseCvAndJob();
		await fireEvent.click(startButton());

		expect(submitAnalysis).not.toHaveBeenCalled();
		expect(screen.getByText('Send this resume to OpenAI-compatible?')).toBeTruthy();
		expect(
			screen.getByText(/mock-compat runs outside this machine through OpenAI-compatible/)
		).toBeTruthy();

		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
		expect(submitAnalysis).not.toHaveBeenCalled();

		await fireEvent.click(startButton());
		await fireEvent.click(screen.getByRole('button', { name: 'Continue' }));
		await vi.waitFor(() => {
			expect(submitAnalysis).toHaveBeenCalledWith(
				'cv-2',
				'jd-2',
				'mock-compat',
				'openai-compatible'
			);
		});
	});

	it('asks when the model itself is remote', async () => {
		await renderPage(
			pageData({
				groups: [
					{
						provider: ollama,
						models: [model({ name: 'gemma3:cloud', remote: true })]
					}
				]
			})
		);
		await chooseCvAndJob();
		await fireEvent.click(startButton());

		expect(submitAnalysis).not.toHaveBeenCalled();
		expect(screen.getByText('Cloud')).toBeTruthy();
		expect(screen.getByText('Send this resume to Ollama?')).toBeTruthy();
	});

	it('switches the selected model and hides an empty provider group', async () => {
		const empty = provider({ id: 'empty', label: 'Empty provider' });
		await renderPage(
			pageData({
				groups: [
					{ provider: empty, models: [] },
					{ provider: ollama, models: [llama, qwen] }
				]
			})
		);
		expect(summary('Model')).toContain('llama3');
		await fireEvent.click(screen.getByRole('combobox', { name: 'AI Model' }));
		expect(screen.queryByText('Empty provider')).toBeNull();
		await chooseModelOption('qwen');
		expect(summary('Model')).toContain('qwen');
	});

	it('keeps the current model when it is still offered and replaces it when it is not', async () => {
		const view = await renderPage(pageData());
		await fireEvent.click(screen.getByRole('combobox', { name: 'AI Model' }));
		await chooseModelOption('qwen');
		expect(summary('Model')).toContain('qwen');

		await view.rerender({ data: pageData() });
		await tick();
		expect(summary('Model')).toContain('qwen');

		await view.rerender({
			data: pageData({ groups: [{ provider: ollama, models: [llama] }] })
		});
		await tick();
		expect(summary('Model')).toContain('llama3');
	});

	it('toasts a fallback when analysis fails for another reason', async () => {
		vi.mocked(submitAnalysis).mockRejectedValue(new Error('socket hang up'));
		await renderPage(pageData());
		await chooseCvAndJob();
		await fireEvent.click(startButton());
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Analysis failed');
		});
		expect(startButton().disabled).toBe(false);
	});

	it('disables the choices while an analysis is running', async () => {
		let finish: (value: { reportId: string }) => void = () => {};
		vi.mocked(submitAnalysis).mockImplementation(
			() =>
				new Promise((resolve) => {
					finish = resolve;
				})
		);
		await renderPage(pageData());
		await chooseCvAndJob();
		await fireEvent.click(startButton());
		expect(
			(screen.getByRole('radio', { name: 'Grace Hopper.pdf' }) as HTMLInputElement).disabled
		).toBe(true);
		expect((screen.getByRole('radio', { name: 'Researcher' }) as HTMLInputElement).disabled).toBe(
			true
		);
		expect((screen.getByRole('combobox', { name: 'AI Model' }) as HTMLButtonElement).disabled).toBe(
			true
		);
		finish({ reportId: 'report-2' });
		await vi.waitFor(() => {
			expect(goto).toHaveBeenCalled();
		});
	});
});
