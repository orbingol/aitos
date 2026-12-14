import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import type { RecommendedModelsResponse } from '#lib/api/ollama';
import type { Provider, ProviderModel } from '#lib/api/providers';
import { invalidateKeys } from '#lib/nav';
import Page from './+page.svelte';
import { load, type ModelsPageData, type ModelsSection } from './+page';

const {
	listProviders: listProvidersMock,
	listProviderModels: listProviderModelsMock,
	getRecommendedModels,
	pullModel,
	deleteModel,
	invalidate,
	toastSuccess,
	toastError
} = vi.hoisted(() => ({
	listProviders: vi.fn(),
	listProviderModels: vi.fn(),
	getRecommendedModels: vi.fn(),
	pullModel: vi.fn(),
	deleteModel: vi.fn(),
	invalidate: vi.fn(),
	toastSuccess: vi.fn(),
	toastError: vi.fn()
}));

vi.mock('#lib/api/providers', async () => {
	const actual = await vi.importActual<typeof import('#lib/api/providers')>('#lib/api/providers');
	return {
		...actual,
		listProviders: listProvidersMock,
		listProviderModels: listProviderModelsMock
	};
});

vi.mock('#lib/api/ollama', () => ({
	getRecommendedModels,
	pullModel,
	deleteModel
}));

vi.mock('$app/navigation', () => ({
	invalidate
}));

vi.mock('svelte-sonner', () => ({
	toast: {
		success: toastSuccess,
		error: toastError
	}
}));

function ollamaProvider(overrides: Partial<Provider> = {}): Provider {
	return {
		id: 'ollama',
		label: 'Ollama',
		kind: 'ollama',
		remote: false,
		canPull: true,
		canDelete: true,
		healthy: true,
		baseUrl: 'http://192.168.68.1:11434',
		...overrides
	};
}

function installedModel(name: string, overrides: Partial<ProviderModel> = {}): ProviderModel {
	return {
		name,
		remote: false,
		size: 1_610_612_736,
		modifiedAt: '2026-01-15T18:30:00.000Z',
		...overrides
	};
}

function pageData(
	overrides: Partial<ModelsPageData> & { models?: ProviderModel[] } = {}
): ModelsPageData {
	const sections: ModelsSection[] = overrides.sections ?? [
		{
			provider: ollamaProvider(),
			models: overrides.models ?? [],
			modelsError: null
		}
	];
	return {
		sections,
		recommended: overrides.recommended ?? [],
		recommendedError: overrides.recommendedError ?? null
	};
}

function renderPage(overrides: Partial<ModelsPageData> & { models?: ProviderModel[] } = {}) {
	return render(Page, { props: { data: pageData(overrides) } });
}

function modelNameInput(): HTMLInputElement {
	return screen.getByLabelText('Model name') as HTMLInputElement;
}

function installButton(): HTMLButtonElement {
	return screen.getByRole('button', { name: 'Install' }) as HTMLButtonElement;
}

async function setModelName(value: string) {
	await fireEvent.input(modelNameInput(), { target: { value } });
}

async function runLoad() {
	const depends = vi.fn();
	const fetchFn = vi.fn() as unknown as typeof fetch;
	const result = await load({ fetch: fetchFn, depends });
	return { result, depends, fetchFn };
}

describe('models load', () => {
	beforeEach(() => {
		listProvidersMock.mockReset();
		listProviderModelsMock.mockReset();
		getRecommendedModels.mockReset();
		invalidate.mockReset();
		invalidate.mockResolvedValue(undefined);
	});

	it('loads each provider and registers the invalidate key', async () => {
		const provider = ollamaProvider();
		const model = installedModel('gemma4:e4b');
		listProvidersMock.mockResolvedValue({ providers: [provider] });
		listProviderModelsMock.mockResolvedValue({ models: [model] });
		getRecommendedModels.mockResolvedValue({ models: [{ name: 'qwen3.5:35b' }] });

		const { result, depends, fetchFn } = await runLoad();

		expect(depends).toHaveBeenCalledWith(invalidateKeys.models);
		expect(listProvidersMock).toHaveBeenCalledWith(fetchFn);
		expect(listProviderModelsMock).toHaveBeenCalledWith('ollama', fetchFn);
		expect(getRecommendedModels).toHaveBeenCalledWith(fetchFn);
		expect(result).toEqual({
			sections: [{ provider, models: [model], modelsError: null }],
			recommended: [{ name: 'qwen3.5:35b' }],
			recommendedError: null
		});
	});

	it('keeps installed models when recommendations fail with ApiError', async () => {
		const provider = ollamaProvider();
		const model = installedModel('gemma4:e4b');
		listProvidersMock.mockResolvedValue({ providers: [provider] });
		listProviderModelsMock.mockResolvedValue({ models: [model] });
		getRecommendedModels.mockRejectedValue(new ApiError(502, 'Failed to load recommended models'));

		const { result } = await runLoad();

		expect(result.sections).toEqual([{ provider, models: [model], modelsError: null }]);
		expect(result.recommended).toEqual([]);
		expect(result.recommendedError).toBe('Failed to load recommended models');
	});

	it('uses a short fallback when recommendations fail without ApiError', async () => {
		listProvidersMock.mockResolvedValue({ providers: [ollamaProvider()] });
		listProviderModelsMock.mockResolvedValue({ models: [] });
		getRecommendedModels.mockRejectedValue(new Error('socket hang up'));

		const { result } = await runLoad();

		expect(result.recommendedError).toBe('Recommended models could not be loaded.');
	});

	it('keeps the section when a provider model list fails', async () => {
		const provider = ollamaProvider();
		listProvidersMock.mockResolvedValue({ providers: [provider] });
		listProviderModelsMock.mockRejectedValue(
			new ApiError(503, 'Failed to fetch models from Ollama')
		);
		getRecommendedModels.mockResolvedValue({ models: [] });

		const { result } = await runLoad();

		expect(result.sections).toEqual([
			{ provider, models: [], modelsError: 'Failed to fetch models from Ollama' }
		]);
	});

	it('uses a short fallback when a provider model list fails without ApiError', async () => {
		listProvidersMock.mockResolvedValue({ providers: [ollamaProvider()] });
		listProviderModelsMock.mockRejectedValue(new Error('socket hang up'));
		getRecommendedModels.mockResolvedValue({ models: [] });

		const { result } = await runLoad();

		expect(result.sections[0]?.modelsError).toBe('Models could not be loaded.');
	});

	it('fails the load when providers cannot be fetched', async () => {
		listProvidersMock.mockRejectedValue(new ApiError(503, 'Failed to fetch providers'));

		await expect(runLoad()).rejects.toThrow('Failed to fetch providers');
		expect(listProviderModelsMock).not.toHaveBeenCalled();
		expect(getRecommendedModels).not.toHaveBeenCalled();
	});

	it('skips recommendations when no provider can pull', async () => {
		const provider = ollamaProvider({
			id: 'openai-compatible',
			label: 'OpenAI-compatible',
			kind: 'openai-compatible',
			remote: true,
			canPull: false,
			canDelete: false
		});
		listProvidersMock.mockResolvedValue({ providers: [provider] });
		listProviderModelsMock.mockResolvedValue({ models: [{ name: 'mock-compat', remote: false }] });

		const { result } = await runLoad();

		expect(getRecommendedModels).not.toHaveBeenCalled();
		expect(result.recommended).toEqual([]);
		expect(result.sections[0]?.models).toEqual([{ name: 'mock-compat', remote: false }]);
	});
});

describe('models page', () => {
	beforeEach(() => {
		listProvidersMock.mockReset();
		listProviderModelsMock.mockReset();
		getRecommendedModels.mockReset();
		pullModel.mockReset();
		deleteModel.mockReset();
		invalidate.mockReset();
		toastSuccess.mockReset();
		toastError.mockReset();
		invalidate.mockResolvedValue(undefined);
		pullModel.mockResolvedValue({ success: true, message: 'pulled', status: 'success' });
		deleteModel.mockResolvedValue({ success: true, message: 'deleted' });
	});

	afterEach(() => {
		cleanup();
		vi.useRealTimers();
	});

	it('shows the header, notes, and disables Install until a name is entered', async () => {
		renderPage();

		expect(screen.getByRole('heading', { level: 1, name: 'Manage AI Models' })).toBeTruthy();
		expect(
			screen.getByText(
				'Models from each configured provider. Pull and delete appear only when that provider allows them.'
			)
		).toBeTruthy();
		expect(screen.getByText(/Server:/)).toBeTruthy();
		expect(screen.getByText('http://192.168.68.1:11434')).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Install a model' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Important notes' })).toBeTruthy();
		expect(
			screen.getByText('Model installation can take several minutes or more depending on its size.')
		).toBeTruthy();
		expect(screen.getByText('Larger models need more memory and disk space.')).toBeTruthy();
		expect(
			screen.getByText('Local models stay on this machine. Cloud models run off this machine.')
		).toBeTruthy();
		expect(
			screen.getByText('You can install several models and choose one for each analysis.')
		).toBeTruthy();
		expect(installButton().disabled).toBe(true);

		await setModelName('   ');
		expect(installButton().disabled).toBe(true);

		await setModelName('gemma4:e4b');
		expect(installButton().disabled).toBe(false);
	});

	it('fills the model name from a recommended model without installing', async () => {
		const recommended: RecommendedModelsResponse['models'] = [
			{ name: 'gemma4:e4b' },
			{ name: 'qwen3.5:35b' }
		];
		renderPage({ recommended });

		await fireEvent.click(screen.getByRole('button', { name: 'qwen3.5:35b' }));

		expect(modelNameInput().value).toBe('qwen3.5:35b');
		expect(pullModel).not.toHaveBeenCalled();
		expect(installButton().disabled).toBe(false);
	});

	it('shows an empty state whose install button only fills the name', async () => {
		renderPage({ recommended: [{ name: 'gemma4:e4b' }] });

		expect(screen.getByRole('heading', { name: 'No models installed' })).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Install gemma4:e4b' }));

		expect(modelNameInput().value).toBe('gemma4:e4b');
		expect(pullModel).not.toHaveBeenCalled();
	});

	it('shows installed model details and a recommendation error', () => {
		renderPage({
			models: [installedModel('gemma4:e4b')],
			recommendedError: 'Failed to load recommended models'
		});

		expect(screen.getByRole('heading', { name: 'Ollama' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'gemma4:e4b' })).toBeTruthy();
		expect(screen.getByText('1.5 GB')).toBeTruthy();
		expect(screen.getByText(/Jan 15, 2026/)).toBeTruthy();
		expect(screen.queryByText('2026-01-15T18:30:00.000Z')).toBeNull();
		expect(screen.getByRole('alert').textContent).toBe('Failed to load recommended models');
		expect(screen.queryByRole('heading', { name: 'No models installed' })).toBeNull();
	});

	it('shows Unknown when size and modified time are missing', () => {
		renderPage({
			models: [installedModel('bare:1b', { size: undefined, modifiedAt: undefined })]
		});

		expect(screen.getAllByText('Unknown')).toHaveLength(2);
	});

	it('shows a Cloud badge on a remote model without renaming its heading', () => {
		renderPage({ models: [installedModel('gemma3:cloud', { remote: true })] });

		expect(screen.getByRole('heading', { name: /^gemma3:cloud$/ })).toBeTruthy();
		expect(screen.getByText('Cloud')).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Delete gemma3:cloud' })).toBeTruthy();
	});

	it('hides pull and delete when the provider cannot do either', () => {
		renderPage({
			sections: [
				{
					provider: ollamaProvider({
						id: 'openai-compatible',
						label: 'OpenAI-compatible',
						kind: 'openai-compatible',
						remote: true,
						canPull: false,
						canDelete: false
					}),
					models: [{ name: 'mock-compat', remote: false }],
					modelsError: null
				}
			]
		});

		expect(screen.getByRole('heading', { name: 'OpenAI-compatible' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: /^mock-compat$/ })).toBeTruthy();
		expect(screen.getByText('Cloud')).toBeTruthy();
		expect(screen.queryByRole('button', { name: 'Install' })).toBeNull();
		expect(screen.queryByRole('button', { name: 'Delete mock-compat' })).toBeNull();
		expect(screen.queryByLabelText('Model name')).toBeNull();
	});

	it('toasts when a provider model list fails', async () => {
		renderPage({
			sections: [
				{
					provider: ollamaProvider(),
					models: [],
					modelsError: 'Failed to fetch models from Ollama'
				}
			]
		});
		await tick();

		expect(toastError).toHaveBeenCalledWith('Failed to fetch models from Ollama');
		expect(screen.getByRole('alert').textContent).toBe('Failed to fetch models from Ollama');
		expect(screen.queryByRole('heading', { name: 'No models installed' })).toBeNull();
	});

	it('refreshes installed models', async () => {
		renderPage();

		await fireEvent.click(screen.getByRole('button', { name: 'Refresh' }));

		expect(invalidate).toHaveBeenCalledWith(invalidateKeys.models);
	});

	it('updates the installed list when load data changes', async () => {
		const view = renderPage({ models: [installedModel('gemma4:e4b')] });
		expect(screen.getByRole('heading', { name: 'gemma4:e4b' })).toBeTruthy();

		await view.rerender({ data: pageData({ models: [installedModel('qwen3.5:35b')] }) });

		expect(screen.queryByRole('heading', { name: 'gemma4:e4b' })).toBeNull();
		expect(screen.getByRole('heading', { name: 'qwen3.5:35b' })).toBeTruthy();
	});

	it('polls with fake timers until the pulled model is installed', async () => {
		vi.useFakeTimers();
		const model = installedModel('gemma4:e4b');
		let calls = 0;
		listProviderModelsMock.mockImplementation(async () => {
			calls += 1;
			if (calls <= 2) return { models: [] };
			return { models: [model] };
		});

		let resolvePull: (value: {
			success: boolean;
			message: string;
			status: string;
		}) => void = () => {};
		pullModel.mockImplementation(
			() =>
				new Promise((resolve) => {
					resolvePull = resolve;
				})
		);

		renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());
		await tick();

		expect(screen.getByRole('status').textContent).toBe('Starting installation...');

		resolvePull({ success: true, message: 'completed', status: 'success' });
		await vi.advanceTimersByTimeAsync(0);

		expect(screen.getByRole('status').textContent).toBe('Installing gemma4:e4b...');
		expect((screen.getByRole('button', { name: 'Installing' }) as HTMLButtonElement).disabled).toBe(
			true
		);
		expect(calls).toBe(1);

		await vi.advanceTimersByTimeAsync(2000);
		expect(calls).toBe(2);
		expect(screen.queryByRole('heading', { name: 'gemma4:e4b' })).toBeNull();

		await vi.advanceTimersByTimeAsync(2000);

		expect(calls).toBe(3);
		expect(toastSuccess).toHaveBeenCalledWith('gemma4:e4b installed');
		expect(screen.getByRole('heading', { name: 'gemma4:e4b' })).toBeTruthy();
		expect(screen.getByText('1.5 GB')).toBeTruthy();
		expect(invalidate).toHaveBeenCalledWith(invalidateKeys.models);
		expect(modelNameInput().value).toBe('');
		expect(screen.queryByRole('status')).toBeNull();
		expect(pullModel).toHaveBeenCalledWith('gemma4:e4b');
		expect(listProviderModelsMock).toHaveBeenCalledWith('ollama');
	});

	it('stops polling when the page is left', async () => {
		vi.useFakeTimers();
		let calls = 0;
		listProviderModelsMock.mockImplementation(async () => {
			calls += 1;
			return { models: [] };
		});
		pullModel.mockResolvedValue({ success: true, message: 'ok', status: 'success' });

		const view = renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());
		await vi.advanceTimersByTimeAsync(0);

		const callsAfterStart = calls;
		expect(callsAfterStart).toBeGreaterThan(0);

		view.unmount();
		await vi.advanceTimersByTimeAsync(20_000);

		expect(calls).toBe(callsAfterStart);
		expect(toastError).not.toHaveBeenCalled();
		expect(toastSuccess).not.toHaveBeenCalled();
	});

	it('toasts a pull failure and clears the installing state', async () => {
		pullModel.mockRejectedValue(new ApiError(500, 'Failed to install model: disk full'));
		renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());

		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('Failed to install model: disk full');
		});
		expect(screen.queryByRole('status')).toBeNull();
		expect(screen.queryByRole('button', { name: 'Installing' })).toBeNull();
		expect(installButton().disabled).toBe(false);
		expect(invalidate).not.toHaveBeenCalled();
		expect(modelNameInput().value).toBe('gemma4:e4b');
	});

	it('toasts when the pull response is unsuccessful', async () => {
		pullModel.mockResolvedValue({ success: false, message: 'unknown model', status: 'error' });
		renderPage();
		await setModelName('missing:latest');
		await fireEvent.click(installButton());

		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('unknown model');
		});
		expect(listProviderModelsMock).not.toHaveBeenCalled();
		expect(screen.queryByRole('status')).toBeNull();
	});

	it('toasts when polling for the installed model fails', async () => {
		pullModel.mockResolvedValue({ success: true, message: 'ok', status: 'success' });
		listProviderModelsMock.mockRejectedValue(
			new ApiError(500, 'Failed to fetch models from Ollama')
		);
		renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());

		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('Failed to fetch models from Ollama');
		});
		expect(screen.queryByRole('status')).toBeNull();
		expect(installButton().disabled).toBe(false);
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('asks before deleting and does not delete on cancel', async () => {
		renderPage({ models: [installedModel('gemma4:e4b')] });

		await fireEvent.click(screen.getByRole('button', { name: 'Delete gemma4:e4b' }));
		expect(screen.getByRole('alertdialog')).toBeTruthy();
		expect(
			screen.getByText('gemma4:e4b will be removed from Ollama on this machine.')
		).toBeTruthy();
		const confirm = screen.getByRole('button', { name: (name) => name === 'Delete' });
		expect(confirm.className).toContain('text-destructive');

		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

		expect(deleteModel).not.toHaveBeenCalled();
		expect(screen.getByRole('heading', { name: 'gemma4:e4b' })).toBeTruthy();

		await fireEvent.click(screen.getByRole('button', { name: 'Delete gemma4:e4b' }));
		await fireEvent.click(screen.getByRole('button', { name: (name) => name === 'Delete' }));

		await vi.waitFor(() => {
			expect(deleteModel).toHaveBeenCalledWith('gemma4:e4b');
		});
		expect(toastSuccess).toHaveBeenCalledWith('gemma4:e4b deleted');
		expect(invalidate).toHaveBeenCalledWith(invalidateKeys.models);
		expect(screen.queryByRole('heading', { name: 'gemma4:e4b' })).toBeNull();
		expect(screen.getByRole('heading', { name: 'No models installed' })).toBeTruthy();
	});

	it('keeps the model when delete fails', async () => {
		deleteModel.mockRejectedValue(new ApiError(500, 'Failed to delete model: busy'));
		renderPage({ models: [installedModel('gemma4:e4b')] });

		await fireEvent.click(screen.getByRole('button', { name: 'Delete gemma4:e4b' }));
		await fireEvent.click(screen.getByRole('button', { name: (name) => name === 'Delete' }));

		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('Failed to delete model: busy');
		});
		expect(screen.getByRole('heading', { name: 'gemma4:e4b' })).toBeTruthy();
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('shows an empty state when no providers are configured', () => {
		renderPage({ sections: [] });
		expect(screen.getByRole('heading', { name: 'No providers configured' })).toBeTruthy();
	});

	it('toasts the fallback when a pull or delete fails without an API message', async () => {
		pullModel.mockResolvedValueOnce({ success: false, message: '', status: 'error' });
		renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());
		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('The model could not be installed.');
		});

		cleanup();
		pullModel.mockRejectedValueOnce(new Error(''));
		renderPage();
		await setModelName('gemma4:e4b');
		await fireEvent.click(installButton());
		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('Something went wrong.');
		});

		cleanup();
		deleteModel.mockRejectedValueOnce('offline');
		renderPage({ models: [installedModel('gemma4:e4b')] });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete gemma4:e4b' }));
		await fireEvent.click(screen.getByRole('button', { name: (name) => name === 'Delete' }));
		await vi.waitFor(() => {
			expect(toastError).toHaveBeenCalledWith('Something went wrong.');
		});
	});
});
