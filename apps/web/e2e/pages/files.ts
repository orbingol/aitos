import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { writeResumeFixture, writeUnsupportedFixture } from '../fixtures/generate.mjs';

const resumePdf = readFileSync(writeResumeFixture());
const unsupportedBytes = readFileSync(writeUnsupportedFixture());

export const uploadTimeoutMs = 30_000;
export const analysisTimeoutMs = 60_000;

export function uniqueId(): string {
	return randomUUID().slice(0, 8);
}

export function resumeFile(filename: string): {
	name: string;
	mimeType: string;
	buffer: Buffer;
} {
	return {
		name: filename,
		mimeType: 'application/pdf',
		buffer: resumePdf
	};
}

export function unsupportedFile(filename: string): {
	name: string;
	mimeType: string;
	buffer: Buffer;
} {
	return {
		name: filename,
		mimeType: 'application/octet-stream',
		buffer: unsupportedBytes
	};
}
