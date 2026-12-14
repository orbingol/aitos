import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { load } from './+page';
import Page from './+page.svelte';

const { uploadCV, listCVs, deleteCV, invalidate, toast } = vi.hoisted(() => ({
	uploadCV: vi.fn(),
	listCVs: vi.fn(),
	deleteCV: vi.fn(),
	invalidate: vi.fn(() => Promise.resolve()),
	toast: { success: vi.fn(), error: vi.fn() }
}));

vi.mock('#lib/api/cv', () => ({
	uploadCV,
	listCVs,
	deleteCV
}));

vi.mock('$app/navigation', () => ({
	invalidate
}));

vi.mock('$app/paths', () => ({
	resolve: (path: string, params?: Record<string, string>) => {
		if (params === undefined) return path;
		let resolved = path;
		for (const [key, value] of Object.entries(params)) {
			resolved = resolved.replaceAll(`[${key}]`, value);
		}
		return resolved;
	}
}));

vi.mock('svelte-sonner', () => ({
	toast
}));

const cvs = [
	{
		id: 'cv-1',
		filename: 'ada.pdf',
		createdAt: '2024-03-01T15:04:00.000Z',
		preview: 'Ada'
	},
	{
		id: 'cv-2',
		filename: 'grace.docx',
		createdAt: '2024-04-02T08:00:00.000Z',
		preview: 'Grace'
	}
];

function chooseFile(input: HTMLElement, file: File) {
	const files = {
		0: file,
		length: 1,
		item: (index: number) => (index === 0 ? file : null)
	};
	Object.defineProperty(input, 'files', { configurable: true, value: files });
	return fireEvent.change(input, { target: { files: [file] } });
}

describe('CV list page', () => {
	beforeEach(() => {
		uploadCV.mockReset();
		listCVs.mockReset();
		deleteCV.mockReset();
		invalidate.mockReset();
		invalidate.mockResolvedValue(undefined);
		toast.success.mockReset();
		toast.error.mockReset();
	});

	afterEach(() => {
		vi.clearAllTimers();
		vi.useRealTimers();
		cleanup();
	});

	it('loads the CV list and depends on the CV key', async () => {
		const depends = vi.fn();
		const fetchFn = vi.fn();
		listCVs.mockResolvedValue(cvs);
		await expect(
			load({ fetch: fetchFn, depends } as unknown as Parameters<typeof load>[0])
		).resolves.toEqual({
			cvs
		});
		expect(depends).toHaveBeenCalledWith('app:cvs');
		expect(listCVs).toHaveBeenCalledWith(fetchFn);
	});

	it('links each CV and shows the filename, date, and count', () => {
		render(Page, { props: { params: {}, data: { cvs } } });

		expect(screen.getByRole('heading', { level: 1, name: 'Manage CVs and Resumes' })).toBeTruthy();
		expect(
			screen.getByText('PDF and Word resumes, and the text extracted from them.')
		).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'CVs (2)' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Add New CV' })).toBeTruthy();
		expect(screen.getByLabelText('Upload CV')).toBeTruthy();
		expect(screen.queryByText('Uploading')).toBeNull();

		const ada = screen.getByRole('link', { name: /ada\.pdf/ });
		expect(ada.getAttribute('href')).toBe('/manage/cv/cv-1');
		expect(ada.querySelector('time')?.getAttribute('datetime')).toBe('2024-03-01T15:04:00.000Z');
		expect(screen.getByRole('link', { name: /grace\.docx/ }).getAttribute('href')).toBe(
			'/manage/cv/cv-2'
		);
		expect(screen.getByRole('button', { name: 'Delete ada.pdf' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Delete grace.docx' })).toBeTruthy();
	});

	it('shows an empty state when no CVs are uploaded', () => {
		render(Page, { props: { params: {}, data: { cvs: [] } } });

		expect(screen.getByRole('heading', { name: 'CVs (0)' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'No CVs uploaded yet' })).toBeTruthy();
		expect(screen.queryByRole('link')).toBeNull();
	});

	it('uploads when the file list only exposes index access', async () => {
		uploadCV.mockResolvedValue({ id: 'cv-3', filename: 'ada.pdf', preview: 'Ada' });
		render(Page, { props: { params: {}, data: { cvs } } });
		const input = screen.getByLabelText('Upload CV');
		const file = new File(['%PDF'], 'ada.pdf', { type: 'application/pdf' });
		const files = { 0: file, length: 1 };
		Object.defineProperty(input, 'files', { configurable: true, value: files });
		await fireEvent.change(input, { target: { files } });

		await vi.waitFor(() => {
			expect(uploadCV).toHaveBeenCalledWith(file);
		});
		expect(toast.success).toHaveBeenCalledWith('Uploaded ada.pdf');
	});

	it('skips upload when the file input is empty', async () => {
		render(Page, { props: { params: {}, data: { cvs } } });
		const input = screen.getByLabelText('Upload CV');
		Object.defineProperty(input, 'files', { configurable: true, value: { length: 0 } });
		await fireEvent.change(input, { target: { files: { length: 0 } } });
		expect(uploadCV).not.toHaveBeenCalled();
	});

	it('uploads a chosen file and shows Uploading while the request is pending', async () => {
		let release: (value: { id: string; filename: string; preview: string }) => void = () => {};
		uploadCV.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, { props: { params: {}, data: { cvs } } });
		const input = screen.getByLabelText('Upload CV');
		expect(input.getAttribute('accept')).toBe('.pdf,.docx,.doc');
		expect((input as HTMLInputElement).disabled).toBe(false);

		const file = new File(['%PDF'], 'ada.pdf', { type: 'application/pdf' });
		const pending = chooseFile(input, file);
		expect(await screen.findByText('Uploading')).toBeTruthy();
		expect((screen.getByRole('button', { name: 'Add New CV' }) as HTMLButtonElement).disabled).toBe(
			true
		);
		expect((input as HTMLInputElement).disabled).toBe(true);
		expect(uploadCV).toHaveBeenCalledWith(file);
		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();

		release({ id: 'cv-3', filename: 'ada.pdf', preview: 'Ada' });
		await pending;
		await vi.waitFor(() => {
			expect(screen.queryByText('Uploading')).toBeNull();
		});
		expect(toast.success).toHaveBeenCalledWith('Uploaded ada.pdf');
		expect(invalidate).toHaveBeenCalledWith('app:cvs');
	});

	it('toasts an API error when upload fails', async () => {
		uploadCV.mockRejectedValue(new ApiError(415, 'Unsupported file'));
		render(Page, { props: { params: {}, data: { cvs: [] } } });
		const file = new File(['nope'], 'notes.txt', { type: 'text/plain' });
		await chooseFile(screen.getByLabelText('Upload CV'), file);

		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Unsupported file');
		});
		expect((screen.getByRole('button', { name: 'Add New CV' }) as HTMLButtonElement).disabled).toBe(
			false
		);
		expect(screen.queryByText('Uploading')).toBeNull();
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('toasts a fallback when upload fails for another reason', async () => {
		uploadCV.mockRejectedValue(new Error('socket hang up'));
		render(Page, { props: { params: {}, data: { cvs: [] } } });
		await chooseFile(
			screen.getByLabelText('Upload CV'),
			new File(['x'], 'resume.pdf', { type: 'application/pdf' })
		);

		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not upload CV');
		});
	});

	it('filters filenames after the search debounce', async () => {
		render(Page, { props: { params: {}, data: { cvs } } });
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		try {
			const search = screen.getByLabelText('Search CVs');
			await fireEvent.input(search, { target: { value: 'ADA' } });
			expect(screen.getByText('grace.docx')).toBeTruthy();
			await vi.advanceTimersByTimeAsync(149);
			await tick();
			expect(screen.getByText('grace.docx')).toBeTruthy();
			await vi.advanceTimersByTimeAsync(1);
			await tick();
			expect(screen.queryByText('grace.docx')).toBeNull();
			expect(screen.getByText('ada.pdf')).toBeTruthy();
			expect(screen.getByRole('heading', { name: 'CVs (1)' })).toBeTruthy();

			await fireEvent.input(search, { target: { value: 'missing' } });
			await vi.advanceTimersByTimeAsync(150);
			await tick();
			expect(screen.getByRole('heading', { name: 'No CVs match your search' })).toBeTruthy();
			expect(screen.getByRole('heading', { name: 'CVs (0)' })).toBeTruthy();
		} finally {
			vi.useRealTimers();
		}
	});

	it('asks before deleting a CV', async () => {
		deleteCV.mockResolvedValue({ ok: true });
		render(Page, { props: { params: {}, data: { cvs } } });

		await fireEvent.click(screen.getByRole('button', { name: 'Delete ada.pdf' }));
		expect(await screen.findByRole('alertdialog')).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Delete CV' })).toBeTruthy();
		expect(screen.getByText('Are you sure you want to delete ada.pdf?')).toBeTruthy();

		await fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(deleteCV).toHaveBeenCalledWith('cv-1');
		});
		expect(toast.success).toHaveBeenCalledWith('Deleted ada.pdf');
		expect(invalidate).toHaveBeenCalledWith('app:cvs');
	});

	it('does not delete when confirmation is cancelled', async () => {
		render(Page, { props: { params: {}, data: { cvs } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete grace.docx' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
		expect(deleteCV).not.toHaveBeenCalled();
	});

	it('shows an unparseable created time as the original text', () => {
		render(Page, {
			props: {
				params: {},
				data: { cvs: [{ ...cvs[0], createdAt: 'not-a-date' }] }
			}
		});

		expect(screen.getByRole('link', { name: /ada\.pdf/ }).textContent).toContain('not-a-date');
	});

	it('toasts when delete fails', async () => {
		deleteCV.mockRejectedValueOnce(new ApiError(409, 'CV is in use'));
		render(Page, { props: { params: {}, data: { cvs } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete ada.pdf' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('CV is in use');
		});

		cleanup();
		deleteCV.mockRejectedValueOnce(new Error('offline'));
		render(Page, { props: { params: {}, data: { cvs } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete grace.docx' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not delete CV');
		});
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('does not apply a search after the page is gone', async () => {
		const view = render(Page, { props: { params: {}, data: { cvs } } });
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		await fireEvent.input(screen.getByLabelText('Search CVs'), { target: { value: 'missing' } });
		view.unmount();
		await vi.advanceTimersByTimeAsync(200);
	});
});
