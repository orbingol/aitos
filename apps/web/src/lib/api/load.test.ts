import { describe, expect, it } from 'vitest';
import { ApiError } from '#lib/api/client';
import { rethrowAsHttpError } from '#lib/api/load';

describe('rethrowAsHttpError', () => {
	it('maps an ApiError onto a SvelteKit HTTP error', () => {
		expect(() => rethrowAsHttpError(new ApiError(404, 'CV not found'))).toThrowError(
			expect.objectContaining({
				status: 404,
				body: { message: 'CV not found' }
			})
		);
	});

	it('clamps non-HTTP ApiError statuses to 500', () => {
		expect(() => rethrowAsHttpError(new ApiError(0, 'offline'))).toThrowError(
			expect.objectContaining({
				status: 500,
				body: { message: 'offline' }
			})
		);
	});

	it('rethrows unknown failures unchanged', () => {
		const err = new Error('boom');
		expect(() => rethrowAsHttpError(err)).toThrow(err);
	});
});
