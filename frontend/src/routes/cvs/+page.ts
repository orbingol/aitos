import { listCVs } from '#lib/api/cv';
import { invalidateKeys } from '#lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, depends }) => {
	depends(invalidateKeys.cvs);
	return { cvs: await listCVs(fetch) };
};
