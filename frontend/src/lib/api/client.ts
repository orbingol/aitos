export class ApiError extends Error {
	readonly status: number;

	constructor(status: number, message: string) {
		super(message);
		this.name = 'ApiError';
		this.status = status;
	}
}

export type FetchFn = typeof fetch;

export async function request<T>(
	path: string,
	init?: RequestInit,
	fetchFn: FetchFn = fetch
): Promise<T> {
	const response = await send(fetchFn, `/api${path}`, jsonRequestInit(init));
	if (!response.ok) {
		throw await apiErrorFromResponse(response);
	}
	return readBody<T>(response);
}

export async function upload<T>(path: string, file: File, fetchFn: FetchFn = fetch): Promise<T> {
	const body = new FormData();
	body.append('file', file);
	return request<T>(path, { method: 'POST', body }, fetchFn);
}

function jsonRequestInit(init: RequestInit | undefined): RequestInit | undefined {
	if (init === undefined || typeof init.body !== 'string' || init.body.length === 0) {
		return init;
	}
	const headers = new Headers(init.headers);
	if (headers.has('content-type')) {
		return init;
	}
	headers.set('Content-Type', 'application/json');
	return { ...init, headers };
}

async function send(
	fetchFn: FetchFn,
	path: string,
	init: RequestInit | undefined
): Promise<Response> {
	try {
		return await fetchFn(path, init);
	} catch (error) {
		if (isAbortError(error)) {
			throw error;
		}
		throw new ApiError(0, networkMessage(error));
	}
}

function isAbortError(error: unknown): error is DOMException {
	return error instanceof DOMException && error.name === 'AbortError';
}

function networkMessage(error: unknown): string {
	return error instanceof Error ? error.message : String(error);
}

async function readBody<T>(response: Response): Promise<T> {
	const text = await response.text();
	if (text.length === 0) {
		return undefined as T;
	}
	return JSON.parse(text) as T;
}

async function apiErrorFromResponse(response: Response): Promise<ApiError> {
	const text = await response.text();
	return new ApiError(response.status, messageFromErrorBody(text, response.statusText));
}

function messageFromErrorBody(text: string, statusText: string): string {
	if (text.length === 0) {
		return statusText;
	}
	try {
		const parsed: unknown = JSON.parse(text);
		if (isErrorEnvelope(parsed)) {
			return parsed.error;
		}
	} catch {
		return text;
	}
	return text;
}

function isErrorEnvelope(value: unknown): value is { error: string } {
	return (
		typeof value === 'object' &&
		value !== null &&
		'error' in value &&
		typeof value.error === 'string'
	);
}
