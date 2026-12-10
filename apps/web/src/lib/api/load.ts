import { error } from '@sveltejs/kit';
import { ApiError } from '#lib/api/client';

/**
 * Re-throw an API failure as a SvelteKit HTTP error so the error page shows
 * the server message instead of a generic Internal Error.
 */
export function rethrowAsHttpError(err: unknown): never {
	if (err instanceof ApiError) {
		const status = err.status >= 400 && err.status <= 599 ? err.status : 500;
		error(status, err.message);
	}
	throw err;
}
