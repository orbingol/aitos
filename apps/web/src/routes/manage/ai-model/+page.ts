import { ApiError } from '#lib/api/client';
import { getRecommendedModels, type RecommendedModelsResponse } from '#lib/api/ollama';
import {
	listProviderModels,
	listProviders,
	type Provider,
	type ProviderModel
} from '#lib/api/providers';
import { invalidateKeys } from '#lib/nav';

export type ModelsSection = {
	provider: Provider;
	models: ProviderModel[];
	modelsError: string | null;
};

export type ModelsPageData = {
	sections: ModelsSection[];
	recommended: RecommendedModelsResponse['models'];
	recommendedError: string | null;
};

const recommendedFallback = 'Recommended models could not be loaded.';
const modelsFallback = 'Models could not be loaded.';

export async function load({
	fetch,
	depends
}: {
	fetch: typeof globalThis.fetch;
	depends: (dependency: string) => void;
}): Promise<ModelsPageData> {
	depends(invalidateKeys.models);

	const listed = await listProviders(fetch);
	const canPull = listed.providers.some((provider) => provider.canPull);

	const sectionsPromise = Promise.all(
		listed.providers.map(async (provider) => loadSection(provider, fetch))
	);
	const recommendedPromise = canPull
		? getRecommendedModels(fetch).then(
				(response) => ({ models: response.models, error: null as string | null }),
				(error: unknown) => ({
					models: [],
					error: error instanceof ApiError ? error.message : recommendedFallback
				})
			)
		: Promise.resolve({ models: [] as RecommendedModelsResponse['models'], error: null });

	const [sections, recommended] = await Promise.all([sectionsPromise, recommendedPromise]);

	return {
		sections,
		recommended: recommended.models,
		recommendedError: recommended.error
	};
}

async function loadSection(
	provider: Provider,
	fetch: typeof globalThis.fetch
): Promise<ModelsSection> {
	try {
		const response = await listProviderModels(provider.id, fetch);
		return { provider, models: response.models, modelsError: null };
	} catch (error: unknown) {
		return {
			provider,
			models: [],
			modelsError: error instanceof ApiError ? error.message : modelsFallback
		};
	}
}
