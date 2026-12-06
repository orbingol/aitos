export type PollOptions = {
	intervalMs: number;
	timeoutMs: number;
	signal?: AbortSignal;
};

export async function poll<T>(
	fn: () => Promise<T | null | undefined>,
	{ intervalMs, timeoutMs, signal }: PollOptions
): Promise<T> {
	const started = Date.now();

	while (!signal?.aborted) {
		if (Date.now() - started >= timeoutMs) throw new Error('the poll timed out');

		const value = await fn();

		if (signal?.aborted) break;
		if (value != null) return value;

		const remaining = timeoutMs - (Date.now() - started);
		if (remaining <= 0) throw new Error('the poll timed out');

		await wait(Math.min(intervalMs, remaining), signal);
	}

	if (signal?.aborted) throw abortError(signal);
	throw new Error('the poll timed out');
}

function wait(ms: number, signal?: AbortSignal): Promise<void> {
	if (signal?.aborted) return Promise.reject(abortError(signal));

	return new Promise((resolve, reject) => {
		const timer = setTimeout(() => {
			signal?.removeEventListener('abort', onAbort);
			resolve();
		}, ms);

		function onAbort() {
			clearTimeout(timer);
			if (signal) reject(abortError(signal));
		}

		signal?.addEventListener('abort', onAbort, { once: true });
	});
}

function abortError(signal: AbortSignal): DOMException {
	const reason: unknown = signal.reason;
	if (reason instanceof DOMException && reason.name === 'AbortError') return reason;
	return new DOMException('The operation was aborted.', 'AbortError');
}
