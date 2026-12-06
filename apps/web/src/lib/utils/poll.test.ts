import { afterEach, describe, expect, it, vi } from 'vitest';
import { poll } from './poll';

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
