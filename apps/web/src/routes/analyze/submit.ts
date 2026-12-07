import { request, type FetchFn } from '#lib/api/client';
import type { AnalyzeResponse } from '#lib/api/report';
import type { components } from '#lib/api/schema';

export async function submitAnalysis(
	cvId: string,
	jdId: string,
	model: string,
	provider: string,
	fetchFn?: FetchFn
): Promise<AnalyzeResponse> {
	const body: components['schemas']['AnalyzeRequest'] = { cvId, jdId, model, provider };
	return request<AnalyzeResponse>(
		'/analyze',
		{ method: 'POST', body: JSON.stringify(body) },
		fetchFn
	);
}
