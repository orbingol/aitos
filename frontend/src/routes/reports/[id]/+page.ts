import { getReport } from '$lib/api/report';
import { invalidateKeys } from '$lib/nav';

export async function load({
	fetch,
	depends,
	params
}: {
	fetch: typeof globalThis.fetch;
	depends: (...deps: string[]) => void;
	params: { id?: string };
}) {
	depends(invalidateKeys.reports);
	const id = params.id;
	if (id === undefined || id.length === 0) {
		throw new Error('Missing report id');
	}
	const report = await getReport(id, fetch);
	return { report };
}
