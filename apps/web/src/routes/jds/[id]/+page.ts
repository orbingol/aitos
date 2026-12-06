import { getJD } from '#lib/api/jd';
import { invalidateKeys } from '#lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params, depends }) => {
	depends(invalidateKeys.jds);
	return { jd: await getJD(params.id, fetch) };
};
