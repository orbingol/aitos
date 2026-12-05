import { request, type FetchFn } from './client';
import type { components } from './schema';

export type OllamaTagsResponse = components['schemas']['OllamaTagsResponse'];
export type RecommendedModelsResponse = components['schemas']['RecommendedModelsResponse'];
export type ModelPullResponse = components['schemas']['ModelPullResponse'];
export type ModelDeleteResponse = components['schemas']['ModelDeleteResponse'];

export async function getModels(fetchFn?: FetchFn): Promise<OllamaTagsResponse> {
	return request<OllamaTagsResponse>('/ollama/tags', undefined, fetchFn);
}

export async function getRecommendedModels(fetchFn?: FetchFn): Promise<RecommendedModelsResponse> {
	return request<RecommendedModelsResponse>('/ollama/recommended-models', undefined, fetchFn);
}

export async function pullModel(name: string, fetchFn?: FetchFn): Promise<ModelPullResponse> {
	const body: components['schemas']['ModelNameRequest'] = { name };
	return request<ModelPullResponse>(
		'/ollama/pull',
		{ method: 'POST', body: JSON.stringify(body) },
		fetchFn
	);
}

export async function deleteModel(name: string, fetchFn?: FetchFn): Promise<ModelDeleteResponse> {
	const body: components['schemas']['ModelNameRequest'] = { name };
	return request<ModelDeleteResponse>(
		'/ollama/delete',
		{ method: 'DELETE', body: JSON.stringify(body) },
		fetchFn
	);
}
