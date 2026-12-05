import { listJDs } from '$lib/api/jd';
import { invalidateKeys } from '$lib/nav';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, depends }) => {
	depends(invalidateKeys.jds);
	return { jds: await listJDs(fetch) };
};
