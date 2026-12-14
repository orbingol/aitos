import { goto, invalidate } from '$app/navigation';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { toast } from 'svelte-sonner';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { listProviderModels, listProviders, type Provider } from '#lib/api/providers';
import { deleteReport, getReport, updateReport, type Report } from '#lib/api/report';
import { submitReanalyze } from '../reanalyze';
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
	updateReport: vi.fn(),
	deleteReport: vi.fn()
}));

vi.mock('#lib/api/providers', () => ({
	listProviders: vi.fn(),
	listProviderModels: vi.fn()
}));

vi.mock('../reanalyze', () => ({
	submitReanalyze: vi.fn()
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
		name: 'Report 1',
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
		provider: 'ollama',
		...overrides
	};
}

function ollamaProvider(overrides: Partial<Provider> = {}): Provider {
	return {
		id: 'ollama',
		label: 'Ollama',
		kind: 'ollama',
		remote: false,
		canPull: true,
		canDelete: true,
		healthy: true,
		...overrides
	};
}

async function renderReport(
	value: Report,
	extra: { remote?: boolean; providerLabel?: string } = {}
) {
	const view = render(ReportPage, {
		props: {
			data: {
				report: value,
				remote: extra.remote ?? false,
				providerLabel: extra.providerLabel ?? 'Ollama'
			}
		}
	});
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
		vi.mocked(listProviders).mockResolvedValue({ providers: [ollamaProvider()] });
		vi.mocked(listProviderModels).mockResolvedValue({
			models: [{ name: 'llama3', remote: false }]
		});
		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		await expect(load({ fetch: fetchImpl, depends, params: { id: 'report-1' } })).resolves.toEqual({
			report: fixture,
			remote: false,
			providerLabel: 'Ollama'
		});
		expect(depends).toHaveBeenCalledWith('app:reports');
		expect(getReport).toHaveBeenCalledWith('report-1', fetchImpl);
		expect(listProviders).toHaveBeenCalledWith(fetchImpl);
		expect(listProviderModels).toHaveBeenCalledWith('ollama', fetchImpl);
	});

	it('marks the report remote when the model or the provider is remote', async () => {
		vi.mocked(getReport).mockResolvedValue(report({ model: 'gemma3:cloud' }));
		vi.mocked(listProviders).mockResolvedValue({ providers: [ollamaProvider()] });
		vi.mocked(listProviderModels).mockResolvedValue({
			models: [{ name: 'gemma3:cloud', remote: true }]
		});
		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		await expect(
			load({ fetch: fetchImpl, depends, params: { id: 'report-1' } })
		).resolves.toMatchObject({ remote: true, providerLabel: 'Ollama' });

		vi.mocked(getReport).mockResolvedValue(
			report({ provider: 'openai-compatible', model: 'mock-compat' })
		);
		vi.mocked(listProviders).mockResolvedValue({
			providers: [
				ollamaProvider({
					id: 'openai-compatible',
					label: 'OpenAI-compatible',
					kind: 'openai-compatible',
					remote: true,
					canPull: false,
					canDelete: false
				})
			]
		});
		vi.mocked(listProviderModels).mockResolvedValue({
			models: [{ name: 'mock-compat', remote: false }]
		});
		await expect(
			load({ fetch: fetchImpl, depends, params: { id: 'report-1' } })
		).resolves.toMatchObject({ remote: true, providerLabel: 'OpenAI-compatible' });
	});

	it('still loads the report when the provider list fails', async () => {
		const fixture = report();
		vi.mocked(getReport).mockResolvedValue(fixture);
		vi.mocked(listProviders).mockRejectedValue(new ApiError(500, 'providers down'));
		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		await expect(load({ fetch: fetchImpl, depends, params: { id: 'report-1' } })).resolves.toEqual({
			report: fixture,
			remote: false,
			providerLabel: 'ollama'
		});
	});

	it('rejects a missing report id', async () => {
		const depends = vi.fn();
		await expect(load({ fetch: vi.fn(), depends, params: {} })).rejects.toThrow(
			'Missing report id'
		);
		await expect(load({ fetch: vi.fn(), depends, params: { id: '' } })).rejects.toThrow(
			'Missing report id'
		);
		expect(getReport).not.toHaveBeenCalled();
	});

	it('rejects when the report cannot be loaded', async () => {
		vi.mocked(getReport).mockRejectedValue(new ApiError(404, 'Report not found'));
		await expect(
			load({ fetch: vi.fn(), depends: vi.fn(), params: { id: 'missing' } })
		).rejects.toMatchObject({
			status: 404,
			body: { status: 404, message: 'Report not found' }
		});
	});

	it('keeps the provider id when that provider is not listed', async () => {
		vi.mocked(getReport).mockResolvedValue(report({ provider: 'other' }));
		vi.mocked(listProviders).mockResolvedValue({ providers: [ollamaProvider()] });
		await expect(
			load({ fetch: vi.fn(), depends: vi.fn(), params: { id: 'report-1' } })
		).resolves.toMatchObject({ remote: false, providerLabel: 'other' });
		expect(listProviderModels).not.toHaveBeenCalled();
	});

	it('stays local when the model list fails or the model is absent', async () => {
		vi.mocked(getReport).mockResolvedValue(report());
		vi.mocked(listProviders).mockResolvedValue({ providers: [ollamaProvider()] });
		vi.mocked(listProviderModels).mockRejectedValue(new ApiError(500, 'models down'));
		await expect(
			load({ fetch: vi.fn(), depends: vi.fn(), params: { id: 'report-1' } })
		).resolves.toMatchObject({ remote: false, providerLabel: 'Ollama' });

		vi.mocked(listProviderModels).mockResolvedValue({ models: [{ name: 'other', remote: true }] });
		await expect(
			load({ fetch: vi.fn(), depends: vi.fn(), params: { id: 'report-1' } })
		).resolves.toMatchObject({ remote: false, providerLabel: 'Ollama' });
	});
});

describe('Report page', () => {
	beforeEach(() => {
		vi.mocked(goto).mockResolvedValue(undefined);
		vi.mocked(invalidate).mockResolvedValue(undefined);
		vi.mocked(submitReanalyze).mockResolvedValue({ id: 'report-1', status: 'ok' });
		vi.mocked(deleteReport).mockResolvedValue({ ok: true });
		vi.mocked(updateReport).mockResolvedValue({ ok: true });
	});

	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
	});

	it('shows the score, both report tabs, and the source documents', async () => {
		await renderReport(report());

		expect(screen.getByRole('heading', { level: 1, name: 'Report 1' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Report name' })).toBeTruthy();
		expect(screen.getByRole('img', { name: '82% Excellent' })).toBeTruthy();
		expect(screen.getByText('Excellent')).toBeTruthy();
		expect(screen.getByRole('tab', { name: 'Human report' })).toBeTruthy();
		expect(screen.getByRole('tab', { name: 'JSON report' })).toBeTruthy();
		expect(screen.getByText('Great fit for the role.')).toBeTruthy();
		expect(screen.queryByText('report-1')).toBeNull();
		expect(screen.getByText('llama3')).toBeTruthy();
		expect(screen.getByText('ollama')).toBeTruthy();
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

	it('renames the report after confirmation of the draft', async () => {
		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Edit name' }));
		await fireEvent.input(screen.getByLabelText('Name'), {
			target: { value: 'Staff match' }
		});
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(updateReport).toHaveBeenCalledWith('report-1', 'Staff match');
		});
		expect(toast.success).toHaveBeenCalledWith('Report name saved');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('toasts when rename fails or the draft is blank', async () => {
		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Edit name' }));
		await fireEvent.input(screen.getByLabelText('Name'), { target: { value: '   ' } });
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(updateReport).not.toHaveBeenCalled();
		expect(toast.error).toHaveBeenCalledWith('Name is required');

		await fireEvent.input(screen.getByLabelText('Name'), {
			target: { value: 'Kept name' }
		});
		vi.mocked(updateReport).mockRejectedValueOnce(new ApiError(500, 'Database is locked'));
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Database is locked');
		});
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
		vi.mocked(submitReanalyze).mockImplementation(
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
		expect(submitReanalyze).toHaveBeenCalledWith('report-1', 'llama3', 'ollama');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});

	it('asks before reanalyzing a remote model and does not send until confirm', async () => {
		await renderReport(report({ model: 'gemma3:cloud', provider: 'ollama' }), {
			remote: true,
			providerLabel: 'Ollama'
		});

		await fireEvent.click(screen.getByRole('button', { name: 'Reanalyze' }));
		expect(submitReanalyze).not.toHaveBeenCalled();
		expect(screen.getByText('Send this resume to Ollama?')).toBeTruthy();
		expect(screen.getByText(/gemma3:cloud runs outside this machine through Ollama/)).toBeTruthy();

		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
		expect(submitReanalyze).not.toHaveBeenCalled();

		await fireEvent.click(screen.getByRole('button', { name: 'Reanalyze' }));
		await fireEvent.click(screen.getByRole('button', { name: 'Continue' }));
		await vi.waitFor(() => {
			expect(submitReanalyze).toHaveBeenCalledWith('report-1', 'gemma3:cloud', 'ollama');
		});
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

	it('toasts a fallback when reanalysis or deletion fails for another reason', async () => {
		vi.mocked(submitReanalyze).mockRejectedValue(new Error('offline'));
		await renderReport(report());
		await fireEvent.click(screen.getByRole('button', { name: 'Reanalyze' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Reanalysis failed');
		});

		vi.mocked(deleteReport).mockRejectedValue(new Error('offline'));
		await fireEvent.click(screen.getByRole('button', { name: 'Delete report' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not delete the report');
		});
	});
});
