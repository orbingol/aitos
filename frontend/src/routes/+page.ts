import { listCVs } from '$lib/api/cv';
import { listJDs } from '$lib/api/jd';
import { listReports } from '$lib/api/report';
import { invalidateKeys } from '$lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, depends }) => {
	depends(invalidateKeys.cvs);
	depends(invalidateKeys.jds);
	depends(invalidateKeys.reports);

	const [cvs, jds, reports] = await Promise.all([
		listCVs(fetch),
		listJDs(fetch),
		listReports(fetch)
	]);

	return { cvs, jds, reports };
};
