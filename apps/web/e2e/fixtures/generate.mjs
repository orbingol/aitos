import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';

const resumeText = 'Jane Candidate Resume';

function pdfLiteral(value) {
	return `(${value.replaceAll('\\', '\\\\').replaceAll('(', '\\(').replaceAll(')', '\\)')})`;
}

export function fixtureDirectory() {
	const directory = join(process.cwd(), 'test-results', 'fixtures');
	mkdirSync(directory, { recursive: true });
	return directory;
}

export function resumePdfBytes(text = resumeText) {
	const stream = `BT /F1 24 Tf 72 700 Td ${pdfLiteral(text)} Tj ET\n`;
	const objects = [
		'<< /Type /Catalog /Pages 2 0 R >>',
		'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
		'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /ProcSet [/PDF /Text] /Font << /F1 5 0 R >> >> >>',
		`<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}endstream`,
		'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'
	];

	let body = '%PDF-1.1\n';
	const offsets = [0];
	for (const [index, object] of objects.entries()) {
		offsets.push(Buffer.byteLength(body));
		body += `${index + 1} 0 obj\n${object}\nendobj\n`;
	}

	const startxref = Buffer.byteLength(body);
	let xref = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
	for (let index = 1; index < offsets.length; index += 1) {
		xref += `${String(offsets[index]).padStart(10, '0')} 00000 n \n`;
	}
	const trailer = `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${startxref}\n%%EOF\n`;
	return Buffer.from(`${body}${xref}${trailer}`);
}

export function writeResumeFixture() {
	const file = join(fixtureDirectory(), 'resume.pdf');
	mkdirSync(dirname(file), { recursive: true });
	writeFileSync(file, resumePdfBytes());
	return file;
}

export function writeUnsupportedFixture() {
	// Empty bytes: with Tika enabled, a text-like .bin can still extract. An
	// empty body fails extraction instead of becoming a stored resume.
	const file = join(fixtureDirectory(), 'notes.bin');
	writeFileSync(file, Buffer.alloc(0));
	return file;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
	writeResumeFixture();
	writeUnsupportedFixture();
}
