import { describe, expect, it } from 'vitest';

import type { FetchFn } from './client';
import {
	analyzeCV,
	listReports,
	getReport,
	reanalyzeReport,
	updateReport,
	deleteReport
} from './report';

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

describe('report api', () => {
	it('analyzeCV posts cvId, jdId, and model', async () => {
		const { fetchFn, calls } = setup();
		await expect(analyzeCV('cv/1', 'jd/2', 'llama3', 'ollama', fetchFn)).resolves.toEqual(
			responseBody
		);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/analyze');
		expect(call.init?.method).toBe('POST');
		expect(call.init?.body).toBe(
			JSON.stringify({ cvId: 'cv/1', jdId: 'jd/2', model: 'llama3', provider: 'ollama' })
		);
	});

	it('listReports gets /api/report', async () => {
		const { fetchFn, calls } = setup();
		await expect(listReports(fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/report');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('getReport gets an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(getReport('re/3', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/report/re%2F3');
		expect(call.init?.method ?? 'GET').toBe('GET');
		expect(call.init?.body).toBeUndefined();
	});

	it('reanalyzeReport posts the model', async () => {
		const { fetchFn, calls } = setup();
		await expect(reanalyzeReport('re/3', 'llama3', 'ollama', fetchFn)).resolves.toEqual(
			responseBody
		);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/report/re%2F3/reanalyze');
		expect(call.init?.method).toBe('POST');
		expect(call.init?.body).toBe(JSON.stringify({ model: 'llama3', provider: 'ollama' }));
	});

	it('updateReport puts the name', async () => {
		const { fetchFn, calls } = setup();
		await expect(updateReport('re/3', 'Staff match', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/report/re%2F3');
		expect(call.init?.method).toBe('PUT');
		expect(call.init?.body).toBe(JSON.stringify({ name: 'Staff match' }));
	});

	it('deleteReport deletes an encoded id', async () => {
		const { fetchFn, calls } = setup();
		await expect(deleteReport('re/3', fetchFn)).resolves.toEqual(responseBody);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/report/re%2F3');
		expect(call.init?.method).toBe('DELETE');
		expect(call.init?.body).toBeUndefined();
	});
});
