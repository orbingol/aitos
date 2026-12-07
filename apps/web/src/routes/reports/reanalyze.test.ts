import { describe, expect, it } from 'vitest';

import type { FetchFn } from '#lib/api/client';
import { submitReanalyze } from './reanalyze';

type FetchCall = {
	input: RequestInfo | URL;
	init: RequestInit | undefined;
};

const responseBody = { id: 're/3', status: 'updated' };

function setup(): { fetchFn: FetchFn; calls: FetchCall[] } {
	const calls: FetchCall[] = [];
	const fetchFn: FetchFn = (input, init) => {
		calls.push({ input, init });
		return Promise.resolve(new Response(JSON.stringify(responseBody), { status: 200 }));
	};
	return { fetchFn, calls };
}

describe('submitReanalyze', () => {
	it('posts the model and the provider', async () => {
		const { fetchFn, calls } = setup();
		await expect(submitReanalyze('re/3', 'gemma3:cloud', 'ollama', fetchFn)).resolves.toEqual(
			responseBody
		);
		expect(calls).toHaveLength(1);
		expect(calls[0]?.input).toBe('/api/report/re%2F3/reanalyze');
		expect(calls[0]?.init?.method).toBe('POST');
		expect(calls[0]?.init?.body).toBe(
			JSON.stringify({ model: 'gemma3:cloud', provider: 'ollama' })
		);
	});
});
