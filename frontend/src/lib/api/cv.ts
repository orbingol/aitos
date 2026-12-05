import { request, upload, type FetchFn } from './client';
import type { components } from './schema';

export type CVListItem = components['schemas']['CVListItem'];
export type CV = components['schemas']['CV'];
export type CVUploadResponse = components['schemas']['CVUploadResponse'];
export type OkResponse = components['schemas']['OkResponse'];

export async function uploadCV(file: File, fetchFn?: FetchFn): Promise<CVUploadResponse> {
	return upload<CVUploadResponse>('/cv', file, fetchFn);
}

export async function listCVs(fetchFn?: FetchFn): Promise<CVListItem[]> {
	return request<CVListItem[]>('/cv', undefined, fetchFn);
}

export async function getCV(id: string, fetchFn?: FetchFn): Promise<CV> {
	return request<CV>(`/cv/${encodeURIComponent(id)}`, undefined, fetchFn);
}

export async function updateCV(
	id: string,
	content: string,
	fetchFn?: FetchFn
): Promise<OkResponse> {
	const body: components['schemas']['CVUpdateRequest'] = { content };
	return request<OkResponse>(
		`/cv/${encodeURIComponent(id)}`,
		{ method: 'PUT', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function deleteCV(id: string, fetchFn?: FetchFn): Promise<OkResponse> {
	return request<OkResponse>(`/cv/${encodeURIComponent(id)}`, { method: 'DELETE' }, fetchFn);
}
