import { request, type FetchFn } from './client';
import type { components } from './schema';

export type Provider = components['schemas']['Provider'];
export type ProvidersResponse = components['schemas']['ProvidersResponse'];
export type ProviderModel = components['schemas']['ProviderModel'];
export type ProviderModelsResponse = components['schemas']['ProviderModelsResponse'];

export type ModelGroup = {
	provider: Provider;
	models: ProviderModel[];
};

export type ModelChoice = {
	key: string;
	providerId: string;
	providerLabel: string;
	name: string;
	remote: boolean;
};

const choiceSeparator = '\u001f';

export async function listProviders(fetchFn?: FetchFn): Promise<ProvidersResponse> {
	return request<ProvidersResponse>('/providers', undefined, fetchFn);
}

export async function listProviderModels(
	id: string,
	fetchFn?: FetchFn
): Promise<ProviderModelsResponse> {
	return request<ProviderModelsResponse>(
		`/providers/${encodeURIComponent(id)}/models`,
		undefined,
		fetchFn
	);
}

/** A model runs off this machine when it says so, or when its provider does. */
export function isRemoteModel(
	model: Pick<ProviderModel, 'remote'>,
	provider: Pick<Provider, 'remote'>
): boolean {
	return model.remote || provider.remote;
}

export function modelChoiceKey(providerId: string, name: string): string {
	return `${providerId}${choiceSeparator}${name}`;
}

/** Keep provider order, then each provider's model order. */
export function modelChoices(groups: readonly ModelGroup[]): ModelChoice[] {
	const choices: ModelChoice[] = [];
	for (const group of groups) {
		for (const model of group.models) {
			choices.push({
				key: modelChoiceKey(group.provider.id, model.name),
				providerId: group.provider.id,
				providerLabel: group.provider.label,
				name: model.name,
				remote: isRemoteModel(model, group.provider)
			});
		}
	}
	return choices;
}

/** Prefer the first local model so an existing local tag stays selected. */
export function initialModelChoice(choices: readonly ModelChoice[]): ModelChoice | null {
	const local = choices.find((choice) => !choice.remote);
	if (local) return local;
	return choices[0] ?? null;
}
