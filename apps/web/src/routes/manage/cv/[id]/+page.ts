import { getCV } from '#lib/api/cv';
import { rethrowAsHttpError } from '#lib/api/load';
import { invalidateKeys } from '#lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params, depends }) => {
	depends(invalidateKeys.cvs);
	try {
		return { cv: await getCV(params.id, fetch) };
	} catch (err) {
		return rethrowAsHttpError(err);
	}
};
