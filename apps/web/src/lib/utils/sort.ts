export type SortDirection = 'asc' | 'desc';

const DATE_STRING =
	/^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$/;

export function compareBy<T extends Record<string, unknown>>(
	key: keyof T,
	direction: SortDirection = 'asc'
): (a: T, b: T) => number {
	return (left, right) => {
		const compared = compareValues(left[key], right[key]);
		if (compared === 0) return 0;
		return direction === 'desc' ? -compared : compared;
	};
}

function compareValues(left: unknown, right: unknown): number {
	if (Object.is(left, right)) return 0;

	const leftTime = timestampOf(left);
	const rightTime = timestampOf(right);
	if (leftTime !== null && rightTime !== null) {
		return leftTime - rightTime;
	}

	if (typeof left === 'number' && typeof right === 'number') {
		if (Number.isNaN(left) || Number.isNaN(right)) return 0;
		return left - right;
	}

	if (typeof left === 'string' && typeof right === 'string') {
		return left.localeCompare(right);
	}

	return 0;
}

function timestampOf(value: unknown): number | null {
	if (value instanceof Date) {
		const time = value.getTime();
		return Number.isNaN(time) ? null : time;
	}

	if (typeof value === 'string' && DATE_STRING.test(value)) {
		const time = Date.parse(value);
		return Number.isNaN(time) ? null : time;
	}

	return null;
}
