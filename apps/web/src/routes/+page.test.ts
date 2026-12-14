import type { CVListItem } from '#lib/api/cv';
import { listCVs } from '#lib/api/cv';
import type { JDListItem } from '#lib/api/jd';
import { listJDs } from '#lib/api/jd';
import type { ReportListItem } from '#lib/api/report';
import { listReports } from '#lib/api/report';
import { invalidateKeys } from '#lib/nav';
import { cleanup, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Page from './+page.svelte';
import { load } from './+page.ts';

vi.mock('$app/paths', () => ({
	resolve: (path: string, params?: Record<string, string>) => {
		if (params === undefined) return path;
		let resolved = path;
		for (const [key, value] of Object.entries(params)) {
			resolved = resolved.replace(`[${key}]`, value);
		}
		return resolved;
	}
}));

vi.mock('#lib/api/cv', () => ({
	listCVs: vi.fn()
}));

vi.mock('#lib/api/jd', () => ({
	listJDs: vi.fn()
}));

vi.mock('#lib/api/report', () => ({
	listReports: vi.fn()
}));

const cvs: CVListItem[] = [
	{ id: 'cv-1', filename: 'a.pdf', createdAt: '2024-01-01T00:00:00.000Z', preview: 'Ada' },
	{ id: 'cv-2', filename: 'b.pdf', createdAt: '2024-02-01T00:00:00.000Z', preview: 'Grace' }
];

const jds: JDListItem[] = [
	{
		id: 'jd-1',
		title: 'Engineer',
		description: 'Build',
		createdAt: '2024-01-01T00:00:00.000Z'
	},
	{
		id: 'jd-2',
		title: 'Designer',
		description: 'Shape',
		createdAt: '2024-02-01T00:00:00.000Z'
	},
	{
		id: 'jd-3',
		title: 'Researcher',
		description: 'Study',
		createdAt: '2024-03-01T00:00:00.000Z'
	}
];

function report(
	overrides: Partial<ReportListItem> &
		Pick<ReportListItem, 'id' | 'name' | 'createdAt' | 'score' | 'cvFilename'>
): ReportListItem {
	return {
		model: 'llama3.2',
		provider: 'ollama',
		resumeId: 'cv-1',
		jobDescriptionId: 'jd-1',
		jdTitle: 'Staff Engineer',
		...overrides
	};
}

const reports: ReportListItem[] = [
	report({
		id: 'aaaaaaaa-1111-1111-1111-111111111111',
		name: 'Report 1',
		createdAt: '2024-01-01T00:00:00.000Z',
		score: 90,
		cvFilename: 'oldest-resume.pdf',
		jdTitle: 'Archived Role',
		model: 'old-model'
	}),
	report({
		id: 'bbbbbbbb-2222-2222-2222-222222222222',
		name: 'Report 6',
		createdAt: '2024-06-01T15:30:00.000Z',
		score: 71,
		cvFilename: 'newest-resume.pdf',
		jdTitle: 'Staff Engineer',
		model: 'llama3.2'
	}),
	report({
		id: 'cccccccc-3333-3333-3333-333333333333',
		name: 'Report 5',
		createdAt: '2024-05-01T00:00:00.000Z',
		score: 70,
		cvFilename: 'may-resume.pdf'
	}),
	report({
		id: 'dddddddd-4444-4444-4444-444444444444',
		name: 'Report 4',
		createdAt: '2024-04-01T00:00:00.000Z',
		score: 10,
		cvFilename: 'april-resume.pdf'
	}),
	report({
		id: 'eeeeeeee-5555-5555-5555-555555555555',
		name: 'Report 3',
		createdAt: '2024-03-01T00:00:00.000Z',
		score: 40,
		cvFilename: 'march-resume.pdf'
	}),
	report({
		id: 'ffffffff-6666-6666-6666-666666666666',
		name: 'Report 2',
		createdAt: '2024-02-01T00:00:00.000Z',
		score: 0,
		cvFilename: 'february-resume.pdf'
	})
];

function text(element: HTMLElement): string {
	return (element.textContent ?? '').replace(/\s+/g, ' ').trim();
}

function formatWhen(value: string): string {
	const date = new Date(value);
	return `${date.toLocaleDateString()} at ${date.toLocaleTimeString()}`;
}

describe('dashboard page', () => {
	afterEach(() => {
		cleanup();
	});

	it('shows counts and the share of reports scoring above 70', () => {
		const order = reports.map((item) => item.id);

		render(Page, { props: { data: { cvs, jds, reports } } });

		expect(text(screen.getByRole('link', { name: /Total CVs/ }))).toBe('Total CVs 2');
		expect(text(screen.getByRole('link', { name: /Job Descriptions/ }))).toBe('Job Descriptions 3');
		expect(text(screen.getByRole('link', { name: /Analysis Reports/ }))).toBe('Analysis Reports 6');
		expect(text(screen.getByRole('link', { name: /Success Rate/ }))).toBe(
			'Success Rate 33% Reports with a score above 70'
		);
		expect(screen.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeTruthy();
		expect(screen.queryByRole('heading', { name: 'How to use' })).toBeNull();
		expect(reports.map((item) => item.id)).toEqual(order);
		expect(screen.queryByRole('heading', { name: 'No reports yet' })).toBeNull();
	});

	it('links the five newest reports and keeps the older ones off the list', () => {
		render(Page, { props: { data: { cvs, jds, reports } } });

		const recent = screen
			.getAllByRole('link')
			.filter((link) => link.getAttribute('href')?.startsWith('/reports/'));

		expect(recent.map((link) => link.getAttribute('href'))).toEqual([
			'/reports/bbbbbbbb-2222-2222-2222-222222222222',
			'/reports/cccccccc-3333-3333-3333-333333333333',
			'/reports/dddddddd-4444-4444-4444-444444444444',
			'/reports/eeeeeeee-5555-5555-5555-555555555555',
			'/reports/ffffffff-6666-6666-6666-666666666666'
		]);

		const newest = screen.getByRole('link', { name: /newest-resume\.pdf/ });
		expect(text(newest)).toContain('Report 6');
		expect(text(newest)).toContain('71%');
		expect(text(newest)).toContain('Staff Engineer');
		expect(text(newest)).toContain('llama3.2');
		expect(text(newest)).toContain('ollama');
		expect(text(newest)).toContain(formatWhen('2024-06-01T15:30:00.000Z'));
		expect(screen.queryByText('oldest-resume.pdf')).toBeNull();
	});

	it('shows the report name on the recent list', () => {
		render(Page, {
			props: {
				data: {
					cvs,
					jds,
					reports: [
						report({
							id: 'short-id',
							name: 'Custom match',
							createdAt: '2024-06-02T00:00:00.000Z',
							score: 80,
							cvFilename: 'short.pdf'
						})
					]
				}
			}
		});
		expect(screen.getByRole('link', { name: /short\.pdf/ }).textContent).toContain('Custom match');
	});

	it('shows an empty state when there are no reports', () => {
		render(Page, {
			props: {
				data: {
					cvs: cvs.slice(0, 1),
					jds: jds.slice(0, 1),
					reports: []
				}
			}
		});

		expect(text(screen.getByRole('link', { name: /Total CVs/ }))).toBe('Total CVs 1');
		expect(text(screen.getByRole('link', { name: /Job Descriptions/ }))).toBe('Job Descriptions 1');
		expect(text(screen.getByRole('link', { name: /Analysis Reports/ }))).toBe('Analysis Reports 0');
		expect(text(screen.getByRole('link', { name: /Success Rate/ }))).toContain('0%');
		expect(text(screen.getByRole('link', { name: /Success Rate/ }))).toContain(
			'Reports with a score above 70'
		);
		expect(screen.getByRole('heading', { level: 2, name: 'No reports yet' })).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Start Analysis' }).getAttribute('href')).toBe(
			'/analyze'
		);
		expect(screen.getByRole('link', { name: 'New Analysis' }).getAttribute('href')).toBe(
			'/analyze'
		);
		expect(screen.getByRole('link', { name: 'Upload CV' }).getAttribute('href')).toBe('/manage/cv');
		expect(screen.getByRole('link', { name: 'Create Job Description' }).getAttribute('href')).toBe(
			'/manage/job-description'
		);
	});
});

describe('dashboard load', () => {
	afterEach(() => {
		vi.clearAllMocks();
	});

	it('loads CVs, job descriptions, and reports with the page fetch', async () => {
		vi.mocked(listCVs).mockResolvedValue(cvs);
		vi.mocked(listJDs).mockResolvedValue(jds);
		vi.mocked(listReports).mockResolvedValue(reports);
		const depends = vi.fn();
		const fetchFn = vi.fn() as unknown as typeof fetch;

		const result = await load({ fetch: fetchFn, depends } as unknown as Parameters<typeof load>[0]);

		expect(depends).toHaveBeenCalledWith(invalidateKeys.cvs);
		expect(depends).toHaveBeenCalledWith(invalidateKeys.jds);
		expect(depends).toHaveBeenCalledWith(invalidateKeys.reports);
		expect(listCVs).toHaveBeenCalledWith(fetchFn);
		expect(listJDs).toHaveBeenCalledWith(fetchFn);
		expect(listReports).toHaveBeenCalledWith(fetchFn);
		expect(result).toEqual({ cvs, jds, reports });
	});
});
