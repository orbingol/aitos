import { request, type FetchFn } from './client';
import type { components } from './schema';

export type AnalyzeResponse = components['schemas']['AnalyzeResponse'];
export type ReportListItem = components['schemas']['ReportListItem'];
export type Report = components['schemas']['Report'];
export type ReanalyzeResponse = components['schemas']['ReanalyzeResponse'];
export type OkResponse = components['schemas']['OkResponse'];
export type ReportUpdateRequest = components['schemas']['ReportUpdateRequest'];

export async function analyzeCV(
	cvId: string,
	jdId: string,
	model: string,
	provider = 'ollama',
	fetchFn?: FetchFn
): Promise<AnalyzeResponse> {
	const body: components['schemas']['AnalyzeRequest'] = { cvId, jdId, model, provider };
	return request<AnalyzeResponse>(
		'/analyze',
		{ method: 'POST', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function listReports(fetchFn?: FetchFn): Promise<ReportListItem[]> {
	return request<ReportListItem[]>('/report', undefined, fetchFn);
}

export async function getReport(id: string, fetchFn?: FetchFn): Promise<Report> {
	return request<Report>(`/report/${encodeURIComponent(id)}`, undefined, fetchFn);
}

export async function reanalyzeReport(
	id: string,
	model: string,
	provider = 'ollama',
	fetchFn?: FetchFn
): Promise<ReanalyzeResponse> {
	const body: components['schemas']['ReanalyzeRequest'] = { model, provider };
	return request<ReanalyzeResponse>(
		`/report/${encodeURIComponent(id)}/reanalyze`,
		{ method: 'POST', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function updateReport(
	id: string,
	name: string,
	fetchFn?: FetchFn
): Promise<OkResponse> {
	const body: ReportUpdateRequest = { name };
	return request<OkResponse>(
		`/report/${encodeURIComponent(id)}`,
		{ method: 'PUT', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function deleteReport(id: string, fetchFn?: FetchFn): Promise<OkResponse> {
	return request<OkResponse>(`/report/${encodeURIComponent(id)}`, { method: 'DELETE' }, fetchFn);
}
