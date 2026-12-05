import { afterEach, describe, expect, it, vi } from 'vitest';
import { debounce } from './debounce';

describe('debounce', () => {
	afterEach(() => {
		vi.useRealTimers();
	});

	it('calls the function once with the latest arguments after a quiet period', () => {
		vi.useFakeTimers();
		const fn = vi.fn();
		const debounced = debounce(fn, 150);

		debounced('first');
		vi.advanceTimersByTime(149);
		debounced('second');
		vi.advanceTimersByTime(149);
		expect(fn).not.toHaveBeenCalled();

		vi.advanceTimersByTime(1);
		expect(fn).toHaveBeenCalledTimes(1);
		expect(fn).toHaveBeenCalledWith('second');
	});

	it('waits 150ms by default', () => {
		vi.useFakeTimers();
		const fn = vi.fn();
		const debounced = debounce(fn);

		debounced();
		vi.advanceTimersByTime(149);
		expect(fn).not.toHaveBeenCalled();
		vi.advanceTimersByTime(1);
		expect(fn).toHaveBeenCalledTimes(1);
	});
});
