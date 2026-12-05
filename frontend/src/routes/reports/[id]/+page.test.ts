import { goto, invalidate } from '$app/navigation';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { toast } from 'svelte-sonner';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { deleteReport, getReport, reanalyzeReport, type Report } from '#lib/api/report';
import { load } from './+page';
import ReportPage from './+page.svelte';

vi.mock('$app/navigation', () => ({
	goto: vi.fn(),
	invalidate: vi.fn()
}));

vi.mock('$app/paths', () => ({
	resolve: (path: string, params?: Record<string, string>) => {
		if (!params) return path;
		return Object.entries(params).reduce(
			(resolved, [key, value]) => resolved.replaceAll(`[${key}]`, encodeURIComponent(value)),
			path
		);
	}
}));

vi.mock('#lib/api/report', () => ({
	analyzeCV: vi.fn(),
	listReports: vi.fn(),
	getReport: vi.fn(),
	reanalyzeReport: vi.fn(),
	deleteReport: vi.fn()
}));

vi.mock('svelte-sonner', () => ({
	toast: {
		success: vi.fn(),
		error: vi.fn()
	}
}));

function report(overrides: Partial<Report> = {}): Report {
	return {
		id: 'report-1',
		model: 'llama3',
		jsonReport: { overall_score: 82, summary: 'Strong match' },
		humanReport: 'Great <b>fit</b> for the role.',
		createdAt: '2024-05-01T00:00:00.000Z',
		updatedAt: '2024-05-02T00:00:00.000Z',
		resumeId: 'cv-1',
		jobDescriptionId: 'jd-1',
		resume: {
			id: 'cv-1',
			filename: 'Ada Lovelace.pdf',
			content: 'Ada Lovelace\nMathematician',
			createdAt: '2024-01-01T00:00:00.000Z'
		},
		jobDescription: {
			id: 'jd-1',
			title: 'Staff Engineer',
			content: 'Build reliable systems',
			createdAt: '2024-02-01T00:00:00.000Z'
		},
		...overrides
	};
}

async function renderReport(value: Report) {
	const view = render(ReportPage, { props: { data: { report: value } } });
	await tick();
	return view;
}

describe('report load', () => {
	afterEach(() => {
		vi.clearAllMocks();
	});

	it('loads the report for the route id', async () => {
		const fixture = report();
		vi.mocked(getReport).mockResolvedValue(fixture);
		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		await expect(load({ fetch: fetchImpl, depends, params: { id: 'report-1' } })).resolves.toEqual({
			report: fixture
		});
		expect(depends).toHaveBeenCalledWith('app:reports');
		expect(getReport).toHaveBeenCalledWith('report-1', fetchImpl);
	});
});

describe('Report page', () => {
	beforeEach(() => {
		vi.mocked(goto).mockResolvedValue(undefined);
		vi.mocked(invalidate).mockResolvedValue(undefined);
		vi.mocked(reanalyzeReport).mockResolvedValue({ id: 'report-1', status: 'ok' });
		vi.mocked(deleteReport).mockResolvedValue({ ok: true });
	});

	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
	});

	it('shows the score, both report tabs, and the source documents', async () => {
		await renderReport(report());

		expect(screen.getByRole('heading', { level: 1, name: 'Report' })).toBeTruthy();
		expect(screen.getByRole('img', { name: '82% Excellent' })).toBeTruthy();
		expect(screen.getByText('Excellent')).toBeTruthy();
		expect(screen.getByRole('tab', { name: 'Human report' })).toBeTruthy();
		expect(screen.getByRole('tab', { name: 'JSON report' })).toBeTruthy();
		expect(screen.getByText('Great fit for the role.')).toBeTruthy();
		expect(screen.getByText('report-1')).toBeTruthy();
		expect(screen.getByText('llama3')).toBeTruthy();
		expect(screen.getByText('Ada Lovelace.pdf')).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Staff Engineer' })).toBeTruthy();
		expect(screen.getByRole('region', { name: 'Resume' }).textContent).toContain('Mathematician');
		expect(screen.getByRole('region', { name: 'Job description' }).textContent).toContain(
			'Build reliable systems'
		);
		expect(screen.getByRole('link', { name: 'Back to reports' }).getAttribute('href')).toBe(
			'/reports'
		);

		await fireEvent.click(screen.getByRole('tab', { name: 'JSON report' }));
		expect(screen.getByRole('tabpanel').textContent).toContain('"overall_score": 82');
	});

	it('uses only a numeric overall_score', async () => {
		await renderReport(
			report({
				jsonReport: { overall_score: '82', score: 99 }
			})
		);

		expect(screen.getByRole('img', { name: '0% Poor' })).toBeTruthy();
		expect(screen.queryByRole('img', { name: /99/ })).toBeNull();
	});

	it('notes when the human report is empty', async () => {
		await renderReport(report({ humanReport: '   ' }));
		expect(screen.getByText('No human-readable report available')).toBeTruthy();
	});

	it('reanalyzes with the report model', async () => {
		let finish: (value: { id: string; status: string }) => void = () => {};
		vi.mocked(reanalyzeReport).mockImplementation(
			() =>
				new Promise((resolve) => {
					finish = resolve;
				})
		);

		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Reanalyze' }));

		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();
		expect((screen.getByRole('button', { name: 'Reanalyze' }) as HTMLButtonElement).disabled).toBe(
			true
		);

		finish({ id: 'report-1', status: 'ok' });
		await vi.waitFor(() => {
			expect(toast.success).toHaveBeenCalledWith('Report reanalyzed');
		});
		expect(reanalyzeReport).toHaveBeenCalledWith('report-1', 'llama3');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('deletes the report after confirmation and returns to the list', async () => {
		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Delete report' }));
		expect(await screen.findByText('Are you sure you want to delete this report?')).toBeTruthy();
		await fireEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
		expect(deleteReport).not.toHaveBeenCalled();

		await fireEvent.click(screen.getByRole('button', { name: 'Delete report' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(goto).toHaveBeenCalledWith('/reports');
		});
		expect(deleteReport).toHaveBeenCalledWith('report-1');
		expect(toast.success).toHaveBeenCalledWith('Report deleted');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('stays on the report when delete fails', async () => {
		vi.mocked(deleteReport).mockRejectedValue(new ApiError(500, 'Database is locked'));
		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Delete report' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Database is locked');
		});
		expect(goto).not.toHaveBeenCalled();
	});
});
