import { describe, expect, it } from 'vitest';
import { cleanAnalysisContent, cleanReportText } from './textCleaner';

describe('textCleaner', () => {
	it('removes markdown code blocks and backticks', () => {
		const testText = `Here is some analysis:

\`\`\`json
{
  "score": 85,
  "analysis": "Good match"
}
\`\`\`

The candidate shows strong technical skills. \`Some inline code\` here.

\`\`\`
More code blocks
\`\`\`

- Parsing clarity: Any resume information`;

		const cleaned = cleanReportText(testText);

		expect(cleaned).not.toContain('```json');
		expect(cleaned).not.toContain('{');
		expect(cleaned).not.toContain('}');
		expect(cleaned).not.toContain('`');
		expect(cleaned).toContain('Here is some analysis:');
		expect(cleaned).toContain(
			'The candidate shows strong technical skills. Some inline code here.'
		);
	});

	it('leaves undefined and empty strings unchanged', () => {
		expect(cleanReportText(undefined)).toBeUndefined();
		expect(cleanReportText('')).toBe('');
	});

	it('removes tilde fences, html tags, extra blank lines, and bullet-only lines', () => {
		const cleaned = cleanReportText(
			'Before\n\n~~~json\n{ "hidden": true }\n~~~\n\n<p>Kept</p>\n\n\n\n-\n\nAfter'
		);

		expect(cleaned).toContain('Before');
		expect(cleaned).toContain('Kept');
		expect(cleaned).toContain('After');
		expect(cleaned).not.toContain('~~~');
		expect(cleaned).not.toContain('hidden');
		expect(cleaned).not.toContain('<p>');
		expect(cleaned).not.toMatch(/^\s*[-*+]\s*$/m);
		expect(cleaned).not.toMatch(/\n{3,}/);
	});

	it('strips markdown bold markers from human-readable reports', () => {
		const cleaned = cleanReportText('**Human-Readable Report**\n\n- Parsing clarity: solid');

		expect(cleaned).toBe('Human-Readable Report\n\n- Parsing clarity: solid');
		expect(cleaned).not.toContain('**');
	});

	it('returns nullish analysis content unchanged and cleans strings', () => {
		expect(cleanAnalysisContent(null)).toBeNull();
		expect(cleanAnalysisContent(undefined)).toBeUndefined();
		expect(cleanAnalysisContent('')).toBe('');
		expect(cleanAnalysisContent('See `this`.')).toBe('See this.');
	});
});
