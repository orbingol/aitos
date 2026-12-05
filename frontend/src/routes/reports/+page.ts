import { listReports } from '#lib/api/report';
import { invalidateKeys } from '#lib/nav';

export async function load({
	fetch,
	depends
}: {
	fetch: typeof globalThis.fetch;
	depends: (...deps: string[]) => void;
}) {
	depends(invalidateKeys.reports);
	const reports = await listReports(fetch);
	return { reports };
}
