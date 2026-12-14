import { getJD } from '#lib/api/jd';
import { rethrowAsHttpError } from '#lib/api/load';
import { invalidateKeys } from '#lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params, depends }) => {
	depends(invalidateKeys.jds);
	try {
		return { jd: await getJD(params.id, fetch) };
	} catch (err) {
		return rethrowAsHttpError(err);
	}
};
