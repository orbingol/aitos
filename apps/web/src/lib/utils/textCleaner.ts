export function cleanReportText(text: string): string;
export function cleanReportText(text: null | undefined): typeof text;
export function cleanReportText(text: string | null | undefined): string | null | undefined {
	if (!text || typeof text !== 'string') return text;

	const withoutMarkup = text
		.replace(/```[\w]*\s*[\s\S]*?```/g, '')
		.replace(/```/g, '')
		.replace(/`{1,2}/g, '')
		.replace(/~~~[\s\S]*?~~~/g, '')
		.replace(/^~~~.*$/gm, '')
		.replace(/<\/?[^>]+(>|$)/g, '')
		.replace(/\*\*([^*]+)\*\*/g, '$1')
		.replace(/__([^_]+)__/g, '$1');

	return collapseBlankLines(withoutMarkup)
		.replace(/^\s+|\s+$/g, '')
		.replace(/^\s*[-*+]\s*$/gm, '')
		.replace(/^\s+|\s+$/g, '')
		.replace(/\n\s*\n\s*\n/g, '\n\n')
		.trim();
}

function collapseBlankLines(value: string): string {
	let current = value;
	let next = current.replace(/\n\s*\n\s*\n/g, '\n\n');
	while (next !== current) {
		current = next;
		next = current.replace(/\n\s*\n\s*\n/g, '\n\n');
	}
	return current;
}

export function cleanAnalysisContent(
	content: string | null | undefined
): string | null | undefined {
	if (!content) return content;
	return cleanReportText(content);
}
