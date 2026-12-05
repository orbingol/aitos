import { describe, expect, it } from 'vitest';

import type { FetchFn } from './client';
import { getModels, getRecommendedModels, pullModel, deleteModel } from './ollama';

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

describe('ollama api', () => {
	it('getModels gets /api/ollama/tags', async () => {
		const { fetchFn, calls } = setup();
		await expect(getModels(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/ollama/tags');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('getRecommendedModels gets /api/ollama/recommended-models', async () => {
		const { fetchFn, calls } = setup();
		await expect(getRecommendedModels(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/ollama/recommended-models');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('pullModel posts the model name', async () => {
		const { fetchFn, calls } = setup();
		await expect(pullModel('library/llama3:latest', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/ollama/pull');
		expect(call.init?.method).toBe('POST');
		expect(call.init?.body).toBe(JSON.stringify({ name: 'library/llama3:latest' }));
	});

	it('deleteModel deletes with a JSON name', async () => {
		const { fetchFn, calls } = setup();
		await expect(deleteModel('library/llama3:latest', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/ollama/delete');
		expect(call.init?.method).toBe('DELETE');
		expect(call.init?.body).toBe(JSON.stringify({ name: 'library/llama3:latest' }));
	});
});
