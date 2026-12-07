import { request, type FetchFn } from '#lib/api/client';
import type { ReanalyzeResponse } from '#lib/api/report';
import type { components } from '#lib/api/schema';

export async function submitReanalyze(
	id: string,
	model: string,
	provider: string,
	fetchFn?: FetchFn
): Promise<ReanalyzeResponse> {
	const body: components['schemas']['ReanalyzeRequest'] = { model, provider };
	return request<ReanalyzeResponse>(
		`/report/${encodeURIComponent(id)}/reanalyze`,
		{ method: 'POST', body: JSON.stringify(body) },
		fetchFn
	);
}
