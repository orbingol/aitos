export function debounce<Args extends unknown[]>(
	fn: (...args: Args) => void,
	waitMs = 150
): (...args: Args) => void {
	let timer: ReturnType<typeof setTimeout> | undefined;

	return (...args: Args) => {
		if (timer !== undefined) clearTimeout(timer);
		timer = setTimeout(() => {
			timer = undefined;
			fn(...args);
		}, waitMs);
	};
}
