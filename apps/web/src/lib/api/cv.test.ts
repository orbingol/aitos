import { describe, expect, it } from 'vitest';

import { uploadCV, listCVs, getCV, updateCV, deleteCV } from './cv';
import type { FetchFn } from './client';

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

describe('cv api', () => {
	it('uploadCV posts the file to /api/cv', async () => {
		const { fetchFn, calls } = setup();
		const file = new File(['pdf-bytes'], 'resume.pdf', { type: 'application/pdf' });
		await expect(uploadCV(file, fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv');
		expect(call.init?.method).toBe('POST');
		expect(new Headers(call.init?.headers).has('content-type')).toBe(false);
		const body = call.init?.body;
		expect(body).toBeInstanceOf(FormData);
		if (!(body instanceof FormData)) {
			throw new Error('expected FormData');
		}
		expect(body.get('file')).toBeInstanceOf(File);
	});

	it('listCVs gets /api/cv', async () => {
		const { fetchFn, calls } = setup();
		await expect(listCVs(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('getCV gets an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(getCV('cv/1', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv/cv%2F1');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('updateCV puts the content JSON', async () => {
		const { fetchFn, calls } = setup();
		await expect(updateCV('cv/1', 'New content', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv/cv%2F1');
		expect(call.init?.method).toBe('PUT');
		expect(call.init?.body).toBe(JSON.stringify({ content: 'New content' }));
	});

	it('deleteCV deletes an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(deleteCV('cv/1', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv/cv%2F1');
		expect(call.init?.method).toBe('DELETE');
		expect(call.init?.body).toBeUndefined();
	});
});
