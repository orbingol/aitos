import { goto, invalidate } from '$app/navigation';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { toast } from 'svelte-sonner';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { listCVs } from '#lib/api/cv';
import { listJDs } from '#lib/api/jd';
import { getModels } from '#lib/api/ollama';
import { analyzeCV } from '#lib/api/report';
import { load } from './+page';
import AnalyzePage from './+page.svelte';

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

vi.mock('#lib/api/cv', () => ({
	listCVs: vi.fn()
}));

vi.mock('#lib/api/jd', () => ({
	listJDs: vi.fn()
}));

vi.mock('#lib/api/ollama', () => ({
	getModels: vi.fn()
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

const ada = {
	id: 'cv-1',
	filename: 'Ada Lovelace.pdf',
	createdAt: '2024-01-01T00:00:00.000Z',
	preview: 'Mathematician'
};

const grace = {
	id: 'cv-2',
	filename: 'Grace Hopper.pdf',
	createdAt: '2024-01-02T00:00:00.000Z',
	preview: 'Compiler'
};

const engineer = {
	id: 'jd-1',
	title: 'Staff Engineer',
	preview: 'Systems',
	createdAt: '2024-02-01T00:00:00.000Z'
};

const researcher = {
	id: 'jd-2',
	title: 'Researcher',
	preview: 'Papers',
	createdAt: '2024-02-02T00:00:00.000Z'
};

const llama = {
	name: 'llama3',
	size: 10,
	modified_at: '2024-03-01T00:00:00.000Z',
	details: { family: 'llama' }
};

const qwen = {
	name: 'qwen',
	size: 20,
	modified_at: '2024-03-02T00:00:00.000Z',
	details: {}
};

function pageData(
	overrides: Partial<{
		cvs: (typeof ada)[];
		jds: (typeof engineer)[];
		models: (typeof llama)[];
	}> = {}
) {
	return {
		cvs: [ada, grace],
		jds: [engineer, researcher],
		models: [llama, qwen],
		...overrides
	};
}

async function renderPage(data: ReturnType<typeof pageData>) {
	const view = render(AnalyzePage, { props: { data } });
	await tick();
	return view;
}

function startButton() {
	return screen.getByRole('button', { name: 'Start Analysis' }) as HTMLButtonElement;
}

function summary(term: string) {
	return screen.getByText(term).parentElement?.textContent ?? '';
}

describe('analyze load', () => {
	afterEach(() => {
		vi.clearAllMocks();
	});

	it('loads CVs, job descriptions, and models together', async () => {
		let release: () => void = () => {};
		const gate = new Promise<void>((resolve) => {
			release = resolve;
		});
		vi.mocked(listCVs).mockImplementation(async () => {
			await gate;
			return [ada];
		});
		vi.mocked(listJDs).mockImplementation(async () => {
			await gate;
			return [engineer];
		});
		vi.mocked(getModels).mockImplementation(async () => {
			await gate;
			return { models: [llama] };
		});

		const depends = vi.fn();
		const fetchImpl = vi.fn() as unknown as typeof fetch;
		const pending = load({ fetch: fetchImpl, depends });

		expect(depends.mock.calls).toEqual([['app:cvs'], ['app:jds'], ['app:models']]);
		expect(listCVs).toHaveBeenCalledWith(fetchImpl);
		expect(listJDs).toHaveBeenCalledWith(fetchImpl);
		expect(getModels).toHaveBeenCalledWith(fetchImpl);

		release();
		await expect(pending).resolves.toEqual({
			cvs: [ada],
			jds: [engineer],
			models: [llama]
		});
	});
});

describe('Start a New Analysis page', () => {
	beforeEach(() => {
		vi.mocked(goto).mockResolvedValue(undefined);
		vi.mocked(invalidate).mockResolvedValue(undefined);
		vi.mocked(analyzeCV).mockResolvedValue({ reportId: 'report-1' });
	});

	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
	});

	it('disables Start Analysis until a CV, a job description, and a model are selected', async () => {
		await renderPage(pageData());

		expect(startButton().disabled).toBe(true);
		expect(summary('CV')).toContain('None selected');
		expect(summary('Job description')).toContain('None selected');
		expect(summary('Model')).toContain('llama3');
		expect(screen.getByRole('combobox', { name: 'AI Model' })).toBeTruthy();

		await fireEvent.click(screen.getByRole('radio', { name: 'Ada Lovelace.pdf' }));
		expect(startButton().disabled).toBe(true);

		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(false);
	});

	it('stays disabled when the CV is not selected', async () => {
		await renderPage(pageData());
		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(true);
	});

	it('stays disabled when no model is installed', async () => {
		await renderPage(pageData({ models: [] }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Ada Lovelace.pdf' }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Staff Engineer' }));
		expect(startButton().disabled).toBe(true);
		expect(screen.getByText('No models are available.')).toBeTruthy();
		expect(summary('CV')).toContain('Ada Lovelace.pdf');
		expect(summary('Job description')).toContain('Staff Engineer');
		expect(summary('Model')).toContain('None selected');
	});

	it('shows empty states when nothing is available to choose', async () => {
		await renderPage(pageData({ cvs: [], jds: [], models: [] }));
		expect(screen.getByRole('heading', { name: 'No CVs available' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'No Job Descriptions available' })).toBeTruthy();
		expect(startButton().disabled).toBe(true);
	});

	it('toasts an API error and stays on the page', async () => {
		vi.mocked(analyzeCV).mockRejectedValue(new ApiError(503, 'Ollama is offline'));
		await renderPage(pageData());
		await fireEvent.click(screen.getByRole('radio', { name: 'Grace Hopper.pdf' }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Researcher' }));
		await fireEvent.click(startButton());

		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Ollama is offline');
		});
		expect(goto).not.toHaveBeenCalled();
		expect(invalidate).not.toHaveBeenCalled();
		expect(startButton().disabled).toBe(false);
	});

	it('starts analysis and opens the new report', async () => {
		let finish: (value: { reportId: string }) => void = () => {};
		vi.mocked(analyzeCV).mockImplementation(
			() =>
				new Promise((resolve) => {
					finish = resolve;
				})
		);

		await renderPage(pageData());
		await fireEvent.click(screen.getByRole('radio', { name: 'Grace Hopper.pdf' }));
		await fireEvent.click(screen.getByRole('radio', { name: 'Researcher' }));
		await fireEvent.click(startButton());

		const pending = screen.getByRole('button', { name: 'Analyzing' }) as HTMLButtonElement;
		expect(pending.disabled).toBe(true);
		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();
		expect(analyzeCV).toHaveBeenCalledWith('cv-2', 'jd-2', 'llama3');

		finish({ reportId: 'report-9' });
		await vi.waitFor(() => {
			expect(goto).toHaveBeenCalledWith('/reports/report-9');
		});
		expect(toast.success).toHaveBeenCalledWith('Analysis complete');
		expect(invalidate).toHaveBeenCalledWith('app:reports');
	});
});
