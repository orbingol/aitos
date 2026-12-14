import { request, type FetchFn } from './client';
import type { components } from './schema';

export type JDListItem = components['schemas']['JDListItem'];
export type JD = components['schemas']['JD'];
export type JDCreateResponse = components['schemas']['JDCreateResponse'];
export type OkResponse = components['schemas']['OkResponse'];

export async function createJD(
	title: string,
	text: string,
	description = '',
	fetchFn?: FetchFn
): Promise<JDCreateResponse> {
	const body: components['schemas']['JDWriteRequest'] = { title, text, description };
	return request<JDCreateResponse>('/jd', { method: 'POST', body: JSON.stringify(body) }, fetchFn);
}

export async function listJDs(fetchFn?: FetchFn): Promise<JDListItem[]> {
	return request<JDListItem[]>('/jd', undefined, fetchFn);
}

export async function getJD(id: string, fetchFn?: FetchFn): Promise<JD> {
	return request<JD>(`/jd/${encodeURIComponent(id)}`, undefined, fetchFn);
}

export async function updateJD(
	id: string,
	title: string,
	text: string,
	description = '',
	fetchFn?: FetchFn
): Promise<OkResponse> {
	const body: components['schemas']['JDWriteRequest'] = { title, text, description };
	return request<OkResponse>(
		`/jd/${encodeURIComponent(id)}`,
		{ method: 'PUT', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function deleteJD(id: string, fetchFn?: FetchFn): Promise<OkResponse> {
	return request<OkResponse>(`/jd/${encodeURIComponent(id)}`, { method: 'DELETE' }, fetchFn);
}
