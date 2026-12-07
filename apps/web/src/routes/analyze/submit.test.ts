import { describe, expect, it } from 'vitest';

import type { FetchFn } from '#lib/api/client';
import { submitAnalysis } from './submit';

type FetchCall = {
	input: RequestInfo | URL;
	init: RequestInit | undefined;
};

const responseBody = { reportId: 'report-1' };

function setup(): { fetchFn: FetchFn; calls: FetchCall[] } {
	const calls: FetchCall[] = [];
	const fetchFn: FetchFn = (input, init) => {
		calls.push({ input, init });
		return Promise.resolve(new Response(JSON.stringify(responseBody), { status: 200 }));
	};
	return { fetchFn, calls };
}

describe('submitAnalysis', () => {
	it('posts the model and the provider', async () => {
		const { fetchFn, calls } = setup();
		await expect(
			submitAnalysis('cv/1', 'jd/2', 'gemma3:cloud', 'ollama', fetchFn)
		).resolves.toEqual(responseBody);
		expect(calls).toHaveLength(1);
		expect(calls[0]?.input).toBe('/api/analyze');
		expect(calls[0]?.init?.method).toBe('POST');
		expect(calls[0]?.init?.body).toBe(
			JSON.stringify({ cvId: 'cv/1', jdId: 'jd/2', model: 'gemma3:cloud', provider: 'ollama' })
		);
	});
});
