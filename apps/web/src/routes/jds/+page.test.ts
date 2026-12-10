import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { load } from './+page';
import Page from './+page.svelte';

const { createJD, listJDs, deleteJD, invalidate, toast } = vi.hoisted(() => ({
	createJD: vi.fn(),
	listJDs: vi.fn(),
	deleteJD: vi.fn(),
	invalidate: vi.fn(() => Promise.resolve()),
	toast: { success: vi.fn(), error: vi.fn() }
}));

vi.mock('#lib/api/jd', () => ({
	createJD,
	listJDs,
	deleteJD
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

const jds = [
	{
		id: 'jd-1',
		title: 'Platform Engineer',
		preview: 'Build reliable systems',
		createdAt: '2024-05-06T12:30:00.000Z'
	},
	{
		id: 'abcdef123456',
		title: '   ',
		preview: 'Whitespace title',
		createdAt: '2024-06-07T09:15:00.000Z'
	}
];

describe('job description list page', () => {
	beforeEach(() => {
		createJD.mockReset();
		listJDs.mockReset();
		deleteJD.mockReset();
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

	it('loads job descriptions and depends on the JD key', async () => {
		const depends = vi.fn();
		const fetchFn = vi.fn();
		listJDs.mockResolvedValue(jds);
		await expect(
			load({ fetch: fetchFn, depends } as unknown as Parameters<typeof load>[0])
		).resolves.toEqual({
			jds
		});
		expect(depends).toHaveBeenCalledWith('app:jds');
		expect(listJDs).toHaveBeenCalledWith(fetchFn);
	});

	it('links each job description and shows the title, preview, and date', () => {
		render(Page, { props: { params: {}, data: { jds } } });

		expect(screen.getByRole('heading', { level: 1, name: 'Manage Job Descriptions' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'Job Descriptions (2)' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Create New JD' })).toBeTruthy();

		const titled = screen.getByRole('link', { name: /Platform Engineer/ });
		expect(titled.getAttribute('href')).toBe('/jds/jd-1');
		expect(titled.textContent).toContain('Build reliable systems');
		expect(titled.querySelector('time')?.getAttribute('datetime')).toBe('2024-05-06T12:30:00.000Z');

		const untitled = screen.getByRole('link', { name: /JD abcdef12\.\.\./ });
		expect(untitled.getAttribute('href')).toBe('/jds/abcdef123456');
		expect(untitled.textContent).toContain('Whitespace title');
		expect(screen.getByRole('button', { name: 'Delete Platform Engineer' })).toBeTruthy();
		expect(screen.getByRole('button', { name: 'Delete JD abcdef12...' })).toBeTruthy();
	});

	it('shows an empty state when no job descriptions exist', () => {
		render(Page, { props: { params: {}, data: { jds: [] } } });
		expect(screen.getByRole('heading', { name: 'Job Descriptions (0)' })).toBeTruthy();
		expect(screen.getByRole('heading', { name: 'No job descriptions created yet' })).toBeTruthy();
		expect(screen.queryByRole('link')).toBeNull();
	});

	it('creates a job description from trimmed title and text', async () => {
		createJD.mockResolvedValue({ id: 'jd-9' });
		render(Page, { props: { params: {}, data: { jds: [] } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const dialog = await screen.findByRole('dialog');
		expect(
			within(dialog).getByRole('heading', { name: 'Create New Job Description' })
		).toBeTruthy();

		const title = within(dialog).getByLabelText('Job title');
		const description = within(dialog).getByLabelText('Job description');
		const create = within(dialog).getByRole('button', { name: 'Create JD' });
		expect((create as HTMLButtonElement).disabled).toBe(true);

		await fireEvent.input(title, { target: { value: '   ' } });
		await fireEvent.input(description, { target: { value: '   ' } });
		expect((create as HTMLButtonElement).disabled).toBe(true);

		await fireEvent.input(title, { target: { value: '  Engineer  ' } });
		expect((create as HTMLButtonElement).disabled).toBe(true);

		await fireEvent.input(description, { target: { value: '  Build things  ' } });
		expect((create as HTMLButtonElement).disabled).toBe(false);

		await fireEvent.click(create);
		expect(createJD).toHaveBeenCalledWith('Engineer', 'Build things');
		await vi.waitFor(() => {
			expect(invalidate).toHaveBeenCalledWith('app:jds');
		});
		expect(toast.success).toHaveBeenCalledWith('Job description created');
		await vi.waitFor(() => {
			expect(screen.queryByRole('dialog')).toBeNull();
		});
	});

	it('keeps the dialog open and toasts when create fails', async () => {
		createJD.mockRejectedValue(new ApiError(400, 'Title is taken'));
		render(Page, { props: { params: {}, data: { jds: [] } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const dialog = await screen.findByRole('dialog');
		await fireEvent.input(within(dialog).getByLabelText('Job title'), {
			target: { value: 'Engineer' }
		});
		await fireEvent.input(within(dialog).getByLabelText('Job description'), {
			target: { value: 'Build things' }
		});
		await fireEvent.click(within(dialog).getByRole('button', { name: 'Create JD' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Title is taken');
		});
		expect(screen.getByRole('dialog')).toBeTruthy();
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('filters by title, preview, and id after the search debounce', async () => {
		render(Page, { props: { params: {}, data: { jds } } });
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		try {
			const search = screen.getByLabelText('Search job descriptions');
			await fireEvent.input(search, { target: { value: 'reliable' } });
			expect(screen.getByText('JD abcdef12...')).toBeTruthy();
			await vi.advanceTimersByTimeAsync(150);
			await tick();
			expect(screen.queryByText('JD abcdef12...')).toBeNull();
			expect(screen.getByText('Platform Engineer')).toBeTruthy();

			await fireEvent.input(search, { target: { value: 'whitespace' } });
			await vi.advanceTimersByTimeAsync(150);
			await tick();
			expect(screen.queryByText('Platform Engineer')).toBeNull();
			expect(screen.getByText('JD abcdef12...')).toBeTruthy();

			await fireEvent.input(search, { target: { value: 'abcdef123456' } });
			await vi.advanceTimersByTimeAsync(150);
			await tick();
			expect(screen.getByText('JD abcdef12...')).toBeTruthy();
			expect(screen.queryByText('Platform Engineer')).toBeNull();

			await fireEvent.input(search, { target: { value: 'no-such-role' } });
			await vi.advanceTimersByTimeAsync(150);
			await tick();
			expect(
				screen.getByRole('heading', { name: 'No job descriptions match your search' })
			).toBeTruthy();
		} finally {
			vi.useRealTimers();
		}
	});

	it('asks before deleting a job description', async () => {
		deleteJD.mockResolvedValue({ ok: true });
		render(Page, { props: { params: {}, data: { jds } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete Platform Engineer' }));
		expect(await screen.findByRole('alertdialog')).toBeTruthy();
		expect(screen.getByText('Are you sure you want to delete Platform Engineer?')).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(deleteJD).toHaveBeenCalledWith('jd-1');
		});
		expect(toast.success).toHaveBeenCalledWith('Deleted Platform Engineer');
		expect(invalidate).toHaveBeenCalledWith('app:jds');
	});

	it('shows a placeholder preview and an unparseable created time', () => {
		render(Page, {
			props: {
				params: {},
				data: {
					jds: [{ ...jds[0], preview: '   ', createdAt: 'not-a-date' }]
				}
			}
		});

		const link = screen.getByRole('link', { name: /Platform Engineer/ });
		expect(link.textContent).toContain('No preview available');
		expect(link.textContent).toContain('not-a-date');
	});

	it('cancels creation and ignores an empty submit', async () => {
		render(Page, { props: { params: {}, data: { jds: [] } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const dialog = await screen.findByRole('dialog');
		await fireEvent.input(within(dialog).getByLabelText('Job title'), {
			target: { value: 'Engineer' }
		});
		await fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
		await vi.waitFor(() => {
			expect(screen.queryByRole('dialog')).toBeNull();
		});
		expect(createJD).not.toHaveBeenCalled();

		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const reopened = await screen.findByRole('dialog');
		expect((within(reopened).getByLabelText('Job title') as HTMLInputElement).value).toBe('');
		const form = reopened.querySelector('form');
		expect(form).toBeTruthy();
		await fireEvent.submit(form as HTMLFormElement);
		expect(createJD).not.toHaveBeenCalled();
	});

	it('shows Creating and toasts a non-API failure', async () => {
		let release: (value: { id: string }) => void = () => {};
		createJD.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, { props: { params: {}, data: { jds: [] } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const dialog = await screen.findByRole('dialog');
		await fireEvent.input(within(dialog).getByLabelText('Job title'), {
			target: { value: 'Engineer' }
		});
		await fireEvent.input(within(dialog).getByLabelText('Job description'), {
			target: { value: 'Build things' }
		});
		const pending = fireEvent.click(within(dialog).getByRole('button', { name: 'Create JD' }));
		expect(await within(dialog).findByText('Creating')).toBeTruthy();
		await fireEvent.submit(dialog.querySelector('form') as HTMLFormElement);
		expect(createJD).toHaveBeenCalledTimes(1);

		release({ id: 'jd-9' });
		await pending;
		await vi.waitFor(() => {
			expect(screen.queryByRole('dialog')).toBeNull();
		});

		cleanup();
		createJD.mockRejectedValue(new Error('offline'));
		render(Page, { props: { params: {}, data: { jds: [] } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Create New JD' }));
		const failed = await screen.findByRole('dialog');
		await fireEvent.input(within(failed).getByLabelText('Job title'), {
			target: { value: 'Engineer' }
		});
		await fireEvent.input(within(failed).getByLabelText('Job description'), {
			target: { value: 'Build things' }
		});
		await fireEvent.click(within(failed).getByRole('button', { name: 'Create JD' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not create job description');
		});
	});

	it('toasts when delete fails and names a blank title by id', async () => {
		deleteJD.mockRejectedValueOnce(new Error('offline'));
		render(Page, { props: { params: {}, data: { jds } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete JD abcdef12...' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not delete job description');
		});

		cleanup();
		deleteJD.mockResolvedValue({ ok: true });
		render(Page, { props: { params: {}, data: { jds } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Delete JD abcdef12...' }));
		await fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
		await vi.waitFor(() => {
			expect(toast.success).toHaveBeenCalledWith('Deleted JD abcdef12...');
		});
	});

	it('does not apply a search after the page is gone', async () => {
		const view = render(Page, { props: { params: {}, data: { jds } } });
		vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
		await fireEvent.input(screen.getByLabelText('Search job descriptions'), {
			target: { value: 'missing' }
		});
		view.unmount();
		await vi.advanceTimersByTimeAsync(200);
	});
});
