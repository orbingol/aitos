import { describe, expect, it } from 'vitest';

import { ApiError, request, upload, type FetchFn } from './client';

type FetchCall = {
	input: RequestInfo | URL;
	init: RequestInit | undefined;
};

function mockFetch(result: Response | Error): { fetchFn: FetchFn; calls: FetchCall[] } {
	const calls: FetchCall[] = [];
	const fetchFn: FetchFn = (input, init) => {
		calls.push({ input, init });
		if (!(result instanceof Response)) {
			return Promise.reject(result);
		}
		return Promise.resolve(result);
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

async function rejected(promise: Promise<unknown>): Promise<unknown> {
	try {
		await promise;
	} catch (error) {
		return error;
	}
	throw new Error('expected a rejection');
}

describe('ApiError', () => {
	it('exposes status and message', () => {
		const error = new ApiError(404, 'missing');
		expect(error).toBeInstanceOf(Error);
		expect(error.name).toBe('ApiError');
		expect(error.status).toBe(404);
		expect(error.message).toBe('missing');
	});
});

describe('request', () => {
	it('returns parsed JSON and prefixes /api', async () => {
		const payload = { id: 'cv-1', filename: 'a.pdf', preview: 'Hi' };
		const { fetchFn, calls } = mockFetch(new Response(JSON.stringify(payload), { status: 200 }));
		await expect(request<typeof payload>('/cv/cv-1', undefined, fetchFn)).resolves.toEqual(payload);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv/cv-1');
		expect(call.init).toBeUndefined();
	});

	it('returns undefined for an empty success body', async () => {
		const { fetchFn, calls } = mockFetch(new Response(null, { status: 200 }));
		await expect(request('/cv/1', { method: 'DELETE' }, fetchFn)).resolves.toBeUndefined();
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv/1');
		expect(call.init?.method).toBe('DELETE');
		expect(call.init?.headers).toBeUndefined();
	});

	it('sets Content-Type for a JSON string body', async () => {
		const { fetchFn, calls } = mockFetch(new Response('{"id":"1"}', { status: 201 }));
		const controller = new AbortController();
		const headers = new Headers({ Accept: 'application/json' });
		await request(
			'/jd',
			{
				method: 'POST',
				body: '{"title":"A","text":"B"}',
				headers,
				signal: controller.signal
			},
			fetchFn
		);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/jd');
		expect(call.init?.method).toBe('POST');
		expect(call.init?.body).toBe('{"title":"A","text":"B"}');
		expect(call.init?.signal).toBe(controller.signal);
		const sentHeaders = new Headers(call.init?.headers);
		expect(sentHeaders.get('content-type')).toBe('application/json');
		expect(sentHeaders.get('accept')).toBe('application/json');
		expect(headers.has('content-type')).toBe(false);
	});

	it('keeps a caller-supplied Content-Type', async () => {
		const { fetchFn, calls } = mockFetch(new Response('{}', { status: 200 }));
		const headers = { 'content-type': 'application/json; charset=utf-8' };
		await request('/jd', { method: 'PUT', body: '{}', headers }, fetchFn);
		const call = onlyCall(calls);
		expect(call.init?.headers).toBe(headers);
		expect(new Headers(call.init?.headers).get('content-type')).toBe(
			'application/json; charset=utf-8'
		);
	});

	it('does not force Content-Type on an empty body', async () => {
		const { fetchFn, calls } = mockFetch(new Response(null, { status: 204 }));
		await request('/cv', { method: 'POST', body: '' }, fetchFn);
		const call = onlyCall(calls);
		expect(call.init?.body).toBe('');
		expect(call.init?.headers).toBeUndefined();
	});

	it('throws ApiError from the FastAPI error envelope', async () => {
		const { fetchFn, calls } = mockFetch(
			new Response(JSON.stringify({ error: 'Title is required' }), {
				status: 400,
				statusText: 'Bad Request'
			})
		);
		const error = await rejected(request('/jd', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ name: 'ApiError', status: 400, message: 'Title is required' });
		expect(onlyCall(calls).input).toBe('/api/jd');
	});

	it('throws ApiError with the response text when the error body is not JSON', async () => {
		const { fetchFn } = mockFetch(
			new Response('gateway down', { status: 502, statusText: 'Bad Gateway' })
		);
		const error = await rejected(request('/cv', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 502, message: 'gateway down' });
	});

	it('throws ApiError with statusText when the error body is empty', async () => {
		const { fetchFn } = mockFetch(
			new Response(null, { status: 503, statusText: 'Service Unavailable' })
		);
		const error = await rejected(request('/cv', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 503, message: 'Service Unavailable' });
	});

	it('uses the raw body when JSON has no string error field', async () => {
		const raw = '{"detail":"nope"}';
		const { fetchFn } = mockFetch(new Response(raw, { status: 400, statusText: 'Bad Request' }));
		const error = await rejected(request('/cv', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 400, message: raw });
	});

	it('wraps network failures as ApiError with status 0', async () => {
		const { fetchFn } = mockFetch(new TypeError('Failed to fetch'));
		const error = await rejected(request('/cv', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 0, message: 'Failed to fetch' });
	});

	it('rethrows AbortError', async () => {
		const abortError = new DOMException('The operation was aborted.', 'AbortError');
		const { fetchFn } = mockFetch(abortError);
		await expect(request('/cv', undefined, fetchFn)).rejects.toBe(abortError);
	});

	it('wraps other DOMExceptions as network failures', async () => {
		const { fetchFn } = mockFetch(new DOMException('blocked', 'NetworkError'));
		const error = await rejected(request('/cv', undefined, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 0 });
		expect((error as ApiError).message).toContain('blocked');
	});
});

describe('upload', () => {
	it('posts multipart field file without forcing Content-Type', async () => {
		const payload = { id: '1', filename: 'resume.pdf', preview: 'Hello' };
		const { fetchFn, calls } = mockFetch(new Response(JSON.stringify(payload), { status: 200 }));
		const file = new File(['pdf-bytes'], 'resume.pdf', { type: 'application/pdf' });
		await expect(upload<typeof payload>('/cv', file, fetchFn)).resolves.toEqual(payload);
		const call = onlyCall(calls);
		expect(call.input).toBe('/api/cv');
		expect(call.init?.method).toBe('POST');
		expect(new Headers(call.init?.headers).has('content-type')).toBe(false);
		const body = call.init?.body;
		expect(body).toBeInstanceOf(FormData);
		if (!(body instanceof FormData)) {
			throw new Error('expected FormData');
		}
		const uploaded = body.get('file');
		expect(Array.from(body.keys())).toEqual(['file']);
		expect(uploaded).toBeInstanceOf(File);
		if (!(uploaded instanceof File)) {
			throw new Error('expected file field');
		}
		expect(uploaded.name).toBe('resume.pdf');
		expect(uploaded.type).toBe('application/pdf');
		await expect(uploaded.text()).resolves.toBe('pdf-bytes');
	});

	it('surfaces the FastAPI error envelope', async () => {
		const { fetchFn } = mockFetch(
			new Response(JSON.stringify({ error: 'bad file' }), {
				status: 400,
				statusText: 'Bad Request'
			})
		);
		const file = new File(['x'], 'a.txt', { type: 'text/plain' });
		const error = await rejected(upload('/cv', file, fetchFn));
		expect(error).toBeInstanceOf(ApiError);
		expect(error).toMatchObject({ status: 400, message: 'bad file' });
	});
});
