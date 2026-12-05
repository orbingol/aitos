import { getCV } from '#lib/api/cv';
import { invalidateKeys } from '#lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, params, depends }) => {
	depends(invalidateKeys.cvs);
	return { cv: await getCV(params.id, fetch) };
};
