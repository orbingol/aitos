import { describe, expect, it } from 'vitest';

import type { FetchFn } from './client';
import {
	initialModelChoice,
	isRemoteModel,
	listProviderModels,
	listProviders,
	modelChoices,
	type ModelGroup,
	type Provider,
	type ProviderModel
} from './providers';

type FetchCall = {
	input: RequestInfo | URL;
	init: RequestInit | undefined;
};

const responseBody = { ok: true };

function setup(): { fetchFn: FetchFn; calls: FetchCall[] } {
	const calls: FetchCall[] = [];
	const fetchFn: FetchFn = (input, init) => {
		calls.push({ input, init });
		return Promise.resolve(new Response(JSON.stringify(responseBody), { status: 200 }));
	};
	return { fetchFn, calls };
}

function onlyCall(calls: FetchCall[]): FetchCall {
	expect(calls).toHaveLength(1);
	const call = calls[0];
	if (call === undefined) {
		throw new Error('fetch was not called');
	}
	return call;
}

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
	return {
		name: 'gemma3:latest',
		remote: false,
		...overrides
	};
}

describe('providers api', () => {
	it('listProviders gets /api/providers', async () => {
		const { fetchFn, calls } = setup();
		await expect(listProviders(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/providers');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('listProviderModels gets an encoded provider id', async () => {
		const { fetchFn, calls } = setup();
		await expect(listProviderModels('ollama/cloud', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/providers/ollama%2Fcloud/models');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});
});

describe('model groups', () => {
	const ollama = provider();
	const compatible = provider({
		id: 'openai-compatible',
		label: 'OpenAI-compatible',
		kind: 'openai-compatible',
		remote: true,
		canPull: false,
		canDelete: false
	});

	const groups: ModelGroup[] = [
		{
			provider: ollama,
			models: [model({ name: 'gemma3:latest' }), model({ name: 'gemma3:cloud', remote: true })]
		},
		{
			provider: compatible,
			models: [model({ name: 'mock-compat', remote: false })]
		}
	];

	it('groups models by provider and marks a model remote when either flag is set', () => {
		expect(isRemoteModel(model({ remote: false }), provider({ remote: false }))).toBe(false);
		expect(isRemoteModel(model({ remote: true }), provider({ remote: false }))).toBe(true);
		expect(isRemoteModel(model({ remote: false }), provider({ remote: true }))).toBe(true);

		const choices = modelChoices(groups);
		expect(choices.map((choice) => [choice.providerLabel, choice.name, choice.remote])).toEqual([
			['Ollama', 'gemma3:latest', false],
			['Ollama', 'gemma3:cloud', true],
			['OpenAI-compatible', 'mock-compat', true]
		]);
		expect(new Set(choices.map((choice) => choice.key)).size).toBe(choices.length);
	});

	it('selects the first local model when a remote model is listed first', () => {
		const choices = modelChoices([
			{
				provider: compatible,
				models: [model({ name: 'mock-compat' })]
			},
			...groups.slice(0, 1)
		]);
		expect(initialModelChoice(choices)?.name).toBe('gemma3:latest');
		expect(initialModelChoice(modelChoices(groups.slice(1, 2)))?.name).toBe('mock-compat');
		expect(initialModelChoice([])).toBeNull();
	});
});
