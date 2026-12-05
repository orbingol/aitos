import { listCVs } from '#lib/api/cv';
import { listJDs } from '#lib/api/jd';
import { getModels } from '#lib/api/ollama';
import { invalidateKeys } from '#lib/nav';

export async function load({
	fetch,
	depends
}: {
	fetch: typeof globalThis.fetch;
	depends: (...deps: string[]) => void;
}) {
	depends(invalidateKeys.cvs);
	depends(invalidateKeys.jds);
	depends(invalidateKeys.models);

	const [cvs, jds, tags] = await Promise.all([listCVs(fetch), listJDs(fetch), getModels(fetch)]);

	return {
		cvs,
		jds,
		models: tags.models
	};
}
