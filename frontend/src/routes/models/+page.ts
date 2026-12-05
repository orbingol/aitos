import { ApiError } from '$lib/api/client';
import {
	getModels,
	getRecommendedModels,
	type OllamaTagsResponse,
	type RecommendedModelsResponse
} from '$lib/api/ollama';
import { invalidateKeys } from '$lib/nav';

export type ModelsPageData = {
	models: OllamaTagsResponse['models'];
	recommended: RecommendedModelsResponse['models'];
	recommendedError: string | null;
};

const recommendedFallback = 'Recommended models could not be loaded.';

export async function load({
	fetch,
	depends
}: {
	fetch: typeof globalThis.fetch;
	depends: (dependency: string) => void;
}): Promise<ModelsPageData> {
	depends(invalidateKeys.models);

	const installedPromise = getModels(fetch);
	const recommendedPromise = getRecommendedModels(fetch).then(
		(response) => ({ models: response.models, error: null as string | null }),
		(error: unknown) => ({
			models: [],
			error: error instanceof ApiError ? error.message : recommendedFallback
		})
	);

	const [installed, recommended] = await Promise.all([installedPromise, recommendedPromise]);

	return {
		models: installed.models,
		recommended: recommended.models,
		recommendedError: recommended.error
	};
}
