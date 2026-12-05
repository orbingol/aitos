const BYTE_UNITS = ['bytes', 'KB', 'MB', 'GB'] as const;

export function formatBytes(bytes: number): string {
	if (!Number.isFinite(bytes) || bytes <= 0) return '0 bytes';

	let value = bytes;
	let unit = 0;
	while (value >= 1024 && unit < BYTE_UNITS.length - 1) {
		value /= 1024;
		unit += 1;
	}

	if (unit === 0) {
		const amount = Math.round(value);
		return amount === 1 ? '1 byte' : `${amount} bytes`;
	}

	const amount = Number.parseFloat(value.toFixed(2));
	return `${amount} ${BYTE_UNITS[unit]}`;
}

export function formatModified(value: string): string {
	const date = new Date(value);
	if (Number.isNaN(date.getTime())) return value;
	return new Intl.DateTimeFormat('en-US', {
		dateStyle: 'medium',
		timeZone: 'UTC'
	}).format(date);
}
