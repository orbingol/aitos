import { describe, expect, it } from 'vitest';
import { ApiError } from '#lib/api/client';
import { rethrowAsHttpError } from '#lib/api/load';

describe('rethrowAsHttpError', () => {
	it('maps an ApiError onto a SvelteKit HTTP error', () => {
		try {
			rethrowAsHttpError(new ApiError(404, 'CV not found'));
			expect.unreachable('expected an HTTP error');
		} catch (err) {
			// SvelteKit 3 puts status on both the error and the body object.
			expect(err).toMatchObject({
				status: 404,
				body: { status: 404, message: 'CV not found' }
			});
		}
	});

	it('clamps non-HTTP ApiError statuses to 500', () => {
		try {
			rethrowAsHttpError(new ApiError(0, 'offline'));
			expect.unreachable('expected an HTTP error');
		} catch (err) {
			expect(err).toMatchObject({
				status: 500,
				body: { status: 500, message: 'offline' }
			});
		}
	});

	it('rethrows unknown failures unchanged', () => {
		const err = new Error('boom');
		expect(() => rethrowAsHttpError(err)).toThrow(err);
	});
});
