import { afterEach, describe, expect, it, vi } from 'vitest';
import { poll } from './poll';

function abortedOnRead(which: number, stay = true): AbortSignal {
	let reads = 0;
	return {
		get aborted() {
			reads += 1;
			return stay ? reads >= which : reads === which;
		},
		reason: undefined,
		addEventListener() {},
		removeEventListener() {},
		dispatchEvent() {
			return false;
		},
		throwIfAborted() {},
		onabort: null
	} as unknown as AbortSignal;
}

describe('poll', () => {
	afterEach(() => {
		vi.useRealTimers();
	});

	it('resolves with the first non-nullish value and stops scheduling', async () => {
		vi.useFakeTimers();
		let attempt = 0;
		const fn = vi.fn(async () => {
			attempt += 1;
			if (attempt < 3) return null;
			return 'ready';
		});

		const pending = poll(fn, { intervalMs: 100, timeoutMs: 1_000 });

		await vi.advanceTimersByTimeAsync(0);
		expect(fn).toHaveBeenCalledTimes(1);

		await vi.advanceTimersByTimeAsync(100);
		expect(fn).toHaveBeenCalledTimes(2);

		await vi.advanceTimersByTimeAsync(100);
		await expect(pending).resolves.toBe('ready');
		expect(fn).toHaveBeenCalledTimes(3);

		await vi.advanceTimersByTimeAsync(500);
		expect(fn).toHaveBeenCalledTimes(3);
	});

	it('treats undefined as not ready and accepts zero', async () => {
		vi.useFakeTimers();
		let attempt = 0;
		const pending = poll(
			async () => {
				attempt += 1;
				return attempt < 2 ? undefined : 0;
			},
			{ intervalMs: 40, timeoutMs: 500 }
		);

		await vi.advanceTimersByTimeAsync(40);
		await expect(pending).resolves.toBe(0);
	});

	it('rejects with AbortError and stops scheduling', async () => {
		vi.useFakeTimers();
		const fn = vi.fn(async () => null);
		const controller = new AbortController();
		const pending = poll(fn, {
			intervalMs: 100,
			timeoutMs: 1_000,
			signal: controller.signal
		});
		const expectation = expect(pending).rejects.toMatchObject({ name: 'AbortError' });

		await vi.advanceTimersByTimeAsync(0);
		controller.abort();
		await expectation;

		const calls = fn.mock.calls.length;
		await vi.advanceTimersByTimeAsync(500);
		expect(fn).toHaveBeenCalledTimes(calls);
	});

	it('rejects immediately when the signal is already aborted', async () => {
		const controller = new AbortController();
		controller.abort();
		const fn = vi.fn(async () => 'value');

		await expect(
			poll(fn, { intervalMs: 10, timeoutMs: 100, signal: controller.signal })
		).rejects.toMatchObject({ name: 'AbortError' });
		expect(fn).not.toHaveBeenCalled();
	});

	it('stops when the signal aborts while the check is in flight', async () => {
		const controller = new AbortController();
		const pending = poll(
			async () => {
				controller.abort();
				return null;
			},
			{ intervalMs: 50, timeoutMs: 1_000, signal: controller.signal }
		);

		await expect(pending).rejects.toMatchObject({ name: 'AbortError' });
	});

	it('reuses an AbortError reason and wraps any other reason', async () => {
		const reused = new DOMException('The operation was aborted.', 'AbortError');
		const withReason = new AbortController();
		withReason.abort(reused);
		await expect(
			poll(async () => 'value', {
				intervalMs: 10,
				timeoutMs: 100,
				signal: withReason.signal
			})
		).rejects.toBe(reused);

		const other = new AbortController();
		other.abort('stopped');
		await expect(
			poll(async () => 'value', { intervalMs: 10, timeoutMs: 100, signal: other.signal })
		).rejects.toMatchObject({ name: 'AbortError', message: 'The operation was aborted.' });
	});

	it('times out when the check itself uses up the remaining time', async () => {
		let now = 1_000;
		vi.spyOn(Date, 'now').mockImplementation(() => now);
		try {
			const pending = poll(
				async () => {
					now += 500;
					return null;
				},
				{ intervalMs: 50, timeoutMs: 100 }
			);

			await expect(pending).rejects.toThrow('the poll timed out');
		} finally {
			vi.restoreAllMocks();
		}
	});

	it('rejects from the wait when the signal is already aborted', async () => {
		const signal = abortedOnRead(3);
		await expect(
			poll(async () => null, { intervalMs: 20, timeoutMs: 1_000, signal })
		).rejects.toMatchObject({ name: 'AbortError' });
	});

	it('times out when the loop stops without an aborted signal', async () => {
		const signal = abortedOnRead(2, false);
		await expect(
			poll(async () => null, { intervalMs: 20, timeoutMs: 1_000, signal })
		).rejects.toThrow('the poll timed out');
	});

	it('rejects when the poll times out and stops scheduling', async () => {
		vi.useFakeTimers();
		const fn = vi.fn(async () => null);
		const pending = poll(fn, { intervalMs: 50, timeoutMs: 120 });
		const expectation = expect(pending).rejects.toThrow('the poll timed out');

		await vi.advanceTimersByTimeAsync(120);
		await expectation;

		const calls = fn.mock.calls.length;
		expect(calls).toBeGreaterThan(0);
		await vi.advanceTimersByTimeAsync(500);
		expect(fn).toHaveBeenCalledTimes(calls);
	});
});
