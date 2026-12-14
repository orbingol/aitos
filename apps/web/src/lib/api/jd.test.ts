import { describe, expect, it } from 'vitest';

import type { FetchFn } from './client';
import { createJD, listJDs, getJD, updateJD, deleteJD } from './jd';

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

describe('jd api', () => {
	it('createJD posts title, text, and description', async () => {
		const { fetchFn, calls } = setup();
		await expect(createJD('Role', 'Full text', 'Short blurb', fetchFn)).resolves.toEqual(
			responseBody
		);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd');
		expect(call.init?.method).toBe('POST');
		expect(call.init?.body).toBe(
			JSON.stringify({ title: 'Role', text: 'Full text', description: 'Short blurb' })
		);
	});

	it('listJDs gets /api/jd', async () => {
		const { fetchFn, calls } = setup();
		await expect(listJDs(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('getJD gets an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(getJD('jd/2', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd/jd%2F2');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('updateJD puts title, text, and description', async () => {
		const { fetchFn, calls } = setup();
		await expect(updateJD('jd/2', 'Role', 'Full text', 'Short blurb', fetchFn)).resolves.toEqual(
			responseBody
		);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd/jd%2F2');
		expect(call.init?.method).toBe('PUT');
		expect(call.init?.body).toBe(
			JSON.stringify({ title: 'Role', text: 'Full text', description: 'Short blurb' })
		);
	});

	it('deleteJD deletes an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(deleteJD('jd/2', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd/jd%2F2');
		expect(call.init?.method).toBe('DELETE');
		expect(call.init?.body).toBeUndefined();
	});
});
