export function matchesSearch<T>(item: T, term: string, fields: readonly (keyof T)[]): boolean {
	const needle = term.trim().toLowerCase();
	if (needle === '') return true;

	return fields.some((field) => {
		const text = searchableText(item[field]);
		return text !== null && text.toLowerCase().includes(needle);
	});
}

function searchableText(value: unknown): string | null {
	if (typeof value === 'string') return value;
	if (typeof value === 'number' && Number.isFinite(value)) return String(value);
	return null;
}
