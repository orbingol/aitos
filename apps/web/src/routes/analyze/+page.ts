import { listCVs } from '#lib/api/cv';
import { listJDs } from '#lib/api/jd';
import { listProviderModels, listProviders, type ModelGroup } from '#lib/api/providers';
import { invalidateKeys } from '#lib/nav';

export async function load({
	fetch,
	depends
}: {
	fetch: typeof globalThis.fetch;
	depends: (...deps: string[]) => void;
}): Promise<{
	cvs: Awaited<ReturnType<typeof listCVs>>;
	jds: Awaited<ReturnType<typeof listJDs>>;
	groups: ModelGroup[];
}> {
	depends(invalidateKeys.cvs);
	depends(invalidateKeys.jds);
	depends(invalidateKeys.models);

	const [cvs, jds, providers] = await Promise.all([
		listCVs(fetch),
		listJDs(fetch),
		listProviders(fetch)
	]);

	const groups = await Promise.all(
		providers.providers.map(async (provider) => {
			const listed = await listProviderModels(provider.id, fetch);
			return { provider, models: listed.models };
		})
	);

	return { cvs, jds, groups };
}
