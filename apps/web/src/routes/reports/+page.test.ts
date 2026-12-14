import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { listReports, type ReportListItem } from '#lib/api/report';
import { load } from './+page';
import ReportsPage from './+page.svelte';

const { deleteReport, invalidate, toast } = vi.hoisted(() => ({
	deleteReport: vi.fn(),
	invalidate: vi.fn(() => Promise.resolve()),
	toast: { success: vi.fn(), error: vi.fn() }
}));

vi.mock('$app/navigation', () => ({
	invalidate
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

vi.mock('svelte-sonner', () => ({
	toast
}));

vi.mock('#lib/api/report', () => ({
	analyzeCV: vi.fn(),
	listReports: vi.fn(),
	getReport: vi.fn(),
	reanalyzeReport: vi.fn(),
	deleteReport
}));

const reports: ReportListItem[] = [
	{
		id: 'r1',
		name: 'Report 1',
		model: 'alpha',
		createdAt: '2024-01-01T00:00:00.000Z',
		resumeId: 'cv-1',
		jobDescriptionId: 'jd-1',
		cvFilename: 'first.pdf',
		jdTitle: 'Role One',
		score: 40,
		provider: 'ollama'
	},
	{
		id: 'r2',
		name: 'Report 2',
		model: 'beta',
		createdAt: '2024-02-01T00:00:00.000Z',
		resumeId: 'cv-2',
		jobDescriptionId: 'jd-2',
		cvFilename: 'second.pdf',
		jdTitle: 'Role Two',
		score: 40,
		provider: 'openai-compatible'
	},
	{
		id: 'r3',
		name: 'Report 3',
		model: 'alpha',
		createdAt: '2024-03-01T00:00:00.000Z',
		resumeId: 'cv-3',
		jobDescriptionId: 'jd-3',
		cvFilename: 'third.pdf',
		jdTitle: 'Role Three',
		score: 90,
		provider: 'ollama'
	}
];

async function renderReports(items: ReportListItem[]) {
	const view = render(ReportsPage, { props: { data: { reports: items } } });
	await tick();
	return view;
}

function reportNames() {
	return screen
		.getAllByRole('row')
		.slice(1)
		.map((row) => {
			const link = within(row)
				.getAllByRole('link')
				.find((item) => item.getAttribute('aria-label') === null);
			return link?.textContent?.trim();
		});
}

async function chooseOption(label: string, value: string, optionName = value) {
	const control = screen.getByLabelText(label);
	if (control instanceof HTMLSelectElement) {
		await fireEvent.change(control, { target: { value } });
		await tick();
		return;
	}

	await fireEvent.click(control);
	const option = await screen.findByRole('option', { name: optionName });
	const pointer = {
		pointerId: 1,
		pointerType: 'mouse',
		button: 0,
		clientX: 1,
		clientY: 1
	};
	await fireEvent.pointerDown(option, pointer);
	await fireEvent.pointerUp(option, pointer);
	await tick();
}

describe('reports load', () => {
	afterEach(() => {
		vi.clearAllMocks();
	});

	it('loads reports and depends on the reports key', async () => {
		vi.mocked(listReports).mockResolvedValue(reports);
		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		await expect(load({ fetch: fetchImpl, depends })).resolves.toEqual({ reports });
		expect(depends).toHaveBeenCalledWith('app:reports');
		expect(listReports).toHaveBeenCalledWith(fetchImpl);
	});
});

describe('Analysis Reports page', () => {
	afterEach(() => {
		cleanup();
		vi.clearAllTimers();
		vi.useRealTimers();
		vi.clearAllMocks();
		deleteReport.mockReset();
		invalidate.mockReset();
		invalidate.mockResolvedValue(undefined);
		toast.success.mockReset();
		toast.error.mockReset();
	});

	it('filters rows 150ms after typing in Search reports', async () => {
		await renderReports(reports);
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });

		const search = screen.getByRole('searchbox', { name: 'Search reports' });
		await fireEvent.input(search, { target: { value: 'role two' } });

		expect(screen.getByRole('link', { name: 'Report 1' })).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Report 2' })).toBeTruthy();
		expect(screen.getByRole('link', { name: 'Report 3' })).toBeTruthy();

		await vi.advanceTimersByTimeAsync(149);
		expect(screen.getByRole('link', { name: 'Report 3' })).toBeTruthy();

		await vi.advanceTimersByTimeAsync(1);
		await tick();

		expect(screen.queryByRole('link', { name: 'Report 1' })).toBeNull();
		expect(screen.queryByRole('link', { name: 'Report 3' })).toBeNull();
		expect(screen.getByRole('link', { name: 'Report 2' })).toBeTruthy();
	});

	it('reorders by score and keeps tied scores in input order', async () => {
		await renderReports(reports);

		expect(screen.getByRole('link', { name: 'Report 1' }).getAttribute('href')).toBe('/reports/r1');
		expect(reportNames()).toEqual(['Report 3', 'Report 2', 'Report 1']);
		expect(screen.getByRole('button', { name: 'Sort descending' })).toBeTruthy();

		await chooseOption('Sort by', 'score', 'Score');
		expect(reportNames()).toEqual(['Report 3', 'Report 1', 'Report 2']);

		await fireEvent.click(screen.getByRole('button', { name: 'Sort descending' }));
		expect(screen.getByRole('button', { name: 'Sort ascending' })).toBeTruthy();
		expect(reportNames()).toEqual(['Report 1', 'Report 2', 'Report 3']);
	});

	it('filters by model and shows the empty-filter message', async () => {
		await renderReports(reports);
		await chooseOption('Model', 'beta', 'beta');
		expect(reportNames()).toEqual(['Report 2']);

		cleanup();
		await renderReports([]);
		expect(screen.getByRole('heading', { name: 'No reports available yet' })).toBeTruthy();
		expect(screen.queryByRole('heading', { name: 'No reports match your filters' })).toBeNull();
	});

	it('shows the provider for each report', async () => {
		await renderReports(reports);
		expect(screen.getByRole('columnheader', { name: 'Provider' })).toBeTruthy();
		expect(screen.getAllByRole('cell', { name: 'ollama' })).toHaveLength(2);
		expect(screen.getByRole('cell', { name: 'openai-compatible' })).toBeTruthy();
	});

	it('says when filters match nothing', async () => {
		await renderReports(reports);
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		await fireEvent.input(screen.getByRole('searchbox', { name: 'Search reports' }), {
			target: { value: 'missing report' }
		});
		await vi.advanceTimersByTimeAsync(150);
		await tick();
		expect(screen.getByRole('heading', { name: 'No reports match your filters' })).toBeTruthy();
	});

	it('shows an unparseable date and returns to descending order', async () => {
		await renderReports([{ ...reports[0], createdAt: 'not-a-date' }, reports[1], reports[2]]);
		expect(screen.getByRole('cell', { name: 'not-a-date' })).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Sort descending' }));
		expect(screen.getByRole('button', { name: 'Sort ascending' })).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Sort ascending' }));
		expect(screen.getByRole('button', { name: 'Sort descending' })).toBeTruthy();
	});

	it('does not apply a search after the page is gone', async () => {
		const view = await renderReports(reports);
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		await fireEvent.input(screen.getByRole('searchbox', { name: 'Search reports' }), {
			target: { value: 'missing' }
		});
		view.unmount();
		await vi.advanceTimersByTimeAsync(200);
	});

	it('links New Analysis from the header', async () => {
		await renderReports(reports);
		expect(screen.getByRole('link', { name: 'New Analysis' }).getAttribute('href')).toBe(
			'/analyze'
		);
	});

	it('links each row to the report and exposes view and delete actions', async () => {
		await renderReports(reports);

		expect(screen.getByRole('link', { name: 'Report 1' }).getAttribute('href')).toBe('/reports/r1');
		expect(screen.getByText('first.pdf')).toBeTruthy();
		expect(screen.getByRole('link', { name: 'View Report 1' }).getAttribute('href')).toBe(
			'/reports/r1'
		);
		expect(screen.getByRole('button', { name: 'Delete Report 1' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Delete Report 2' })).toBeTruthy();
	});

	it('asks before deleting a report from the list', async () => {
		deleteReport.mockResolvedValue({ ok: true });
		await renderReports(reports);

		await fireEvent.click(screen.getByRole('button', { name: 'Delete Report 1' }));
		expect(await screen.findByRole('alertdialog')).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Delete report' })).toBeTruthy();
		expect(screen.getByText('Are you sure you want to delete Report 1?')).toBeTruthy();

		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
		expect(deleteReport).not.toHaveBeenCalled();

		await fireEvent.click(screen.getByRole('button', { name: 'Delete Report 1' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(deleteReport).toHaveBeenCalledWith('r1');
		});
		expect(toast.success).toHaveBeenCalledWith('Report deleted');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('toasts when delete from the list fails', async () => {
		deleteReport.mockRejectedValueOnce(new ApiError(500, 'Database is locked'));
		await renderReports(reports);
		await fireEvent.click(screen.getByRole('button', { name: 'Delete Report 2' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Database is locked');
		});

		cleanup();
		deleteReport.mockRejectedValueOnce(new Error('offline'));
		await renderReports(reports);
		await fireEvent.click(screen.getByRole('button', { name: 'Delete Report 3' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not delete the report');
		});
		expect(invalidate).not.toHaveBeenCalled();
	});
});
