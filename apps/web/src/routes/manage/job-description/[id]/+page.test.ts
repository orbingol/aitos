import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { load } from './+page';
import Page from './+page.svelte';

const { getJD, updateJD, invalidate, toast } = vi.hoisted(() => ({
	getJD: vi.fn(),
	updateJD: vi.fn(),
	invalidate: vi.fn(() => Promise.resolve()),
	toast: { success: vi.fn(), error: vi.fn() }
}));

vi.mock('#lib/api/jd', () => ({
	getJD,
	updateJD
}));

vi.mock('$app/navigation', () => ({
	invalidate
}));

vi.mock('svelte-sonner', () => ({
	toast
}));

const jd = {
	id: 'jd-1',
	title: 'Platform Engineer',
	description: 'Platform work',
	text: 'Alpha beta gamma',
	createdAt: '2024-05-06T12:30:00.000Z'
};

describe('job description detail page', () => {
	beforeEach(() => {
		getJD.mockReset();
		updateJD.mockReset();
		invalidate.mockReset();
		invalidate.mockResolvedValue(undefined);
		toast.success.mockReset();
		toast.error.mockReset();
	});

	afterEach(() => {
		cleanup();
	});

	it('loads one job description and depends on the JD key', async () => {
		const depends = vi.fn();
		const fetchFn = vi.fn();
		getJD.mockResolvedValue(jd);
		await expect(
			load({ fetch: fetchFn, depends, params: { id: 'jd-1' } } as unknown as Parameters<
				typeof load
			>[0])
		).resolves.toEqual({ jd });
		expect(depends).toHaveBeenCalledWith('app:jds');
		expect(getJD).toHaveBeenCalledWith('jd-1', fetchFn);
	});

	it('rejects when the job description cannot be loaded', async () => {
		const depends = vi.fn();
		getJD.mockRejectedValue(new ApiError(404, 'Job Description not found'));
		await expect(
			load({
				fetch: vi.fn(),
				depends,
				params: { id: 'missing' }
			} as unknown as Parameters<typeof load>[0])
		).rejects.toMatchObject({
			status: 404,
			body: { status: 404, message: 'Job Description not found' }
		});
		expect(depends).toHaveBeenCalledWith('app:jds');
	});

	it('shows the title, description, saved text, and character and word counts', () => {
		const view = render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });

		expect(screen.getByRole('heading', { level: 1, name: jd.title })).toBeTruthy();
		expect(screen.getByText('Platform work')).toBeTruthy();
		expect(screen.getByRole('region', { name: 'Job description' }).textContent).toBe(jd.text);
		expect(screen.getByText('Characters').parentElement?.textContent).toContain(
			String(jd.text.length)
		);
		expect(screen.getByText('Words').parentElement?.textContent).toContain('3');
		expect(view.container.querySelector(`time[datetime="${jd.createdAt}"]`)).toBeTruthy();
		expect(screen.getByText(jd.id)).toBeTruthy();
	});

	it('hides an empty description and uses a short id when the title is blank', () => {
		render(Page, {
			props: {
				params: { id: 'jd-1' },
				data: {
					jd: { ...jd, title: '   ', description: '   ', text: '' }
				}
			}
		});
		expect(screen.getByRole('heading', { level: 1, name: 'JD jd-1...' })).toBeTruthy();
		expect(screen.queryByText('Platform work')).toBeNull();
		expect(screen.getByText('Characters').parentElement?.textContent).toContain('0');
		expect(screen.getByText('Words').parentElement?.textContent).toContain('0');
	});

	it('saves the edited title, description, and text without changing the saved counts first', async () => {
		let release: (value: { ok: boolean }) => void = () => {};
		updateJD.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		const title = screen.getByLabelText('Job title');
		const blurb = screen.getByLabelText('Description (optional)');
		const description = screen.getByLabelText('Job description', { exact: true });
		expect((title as HTMLInputElement).value).toBe(jd.title);
		expect((blurb as HTMLInputElement).value).toBe(jd.description);
		expect((description as HTMLTextAreaElement).value).toBe(jd.text);

		await fireEvent.input(title, { target: { value: 'Staff Engineer' } });
		await fireEvent.input(blurb, { target: { value: '  Staff note  ' } });
		await fireEvent.input(description, { target: { value: 'One' } });
		expect(screen.getByText('Characters').parentElement?.textContent).toContain(
			String(jd.text.length)
		);
		expect(screen.getByText('Words').parentElement?.textContent).toContain('3');

		const pending = fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(await screen.findByText('Saving')).toBeTruthy();
		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();
		expect(updateJD).toHaveBeenCalledWith(jd.id, 'Staff Engineer', 'One', 'Staff note');

		release({ ok: true });
		await pending;
		await vi.waitFor(() => {
			expect(invalidate).toHaveBeenCalledWith('app:jds');
		});
		expect(toast.success).toHaveBeenCalledWith('Job description saved');
	});

	it('cancel restores the loaded title, description, and text', async () => {
		render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.input(screen.getByLabelText('Job title'), { target: { value: 'Other' } });
		await fireEvent.input(screen.getByLabelText('Description (optional)'), {
			target: { value: 'Nope blurb' }
		});
		await fireEvent.input(screen.getByLabelText('Job description', { exact: true }), {
			target: { value: 'Nope' }
		});
		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
		await tick();

		expect(screen.queryByLabelText('Job title')).toBeNull();
		expect(screen.getByRole('heading', { level: 1, name: jd.title })).toBeTruthy();
		expect(screen.getByText('Platform work')).toBeTruthy();
		expect(screen.getByRole('region', { name: 'Job description' }).textContent).toBe(jd.text);

		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		expect((screen.getByLabelText('Job title') as HTMLInputElement).value).toBe(jd.title);
		expect((screen.getByLabelText('Description (optional)') as HTMLInputElement).value).toBe(
			jd.description
		);
		expect(
			(screen.getByLabelText('Job description', { exact: true }) as HTMLTextAreaElement).value
		).toBe(jd.text);
		expect(updateJD).not.toHaveBeenCalled();
	});

	it('shows an unparseable created time', () => {
		render(Page, {
			props: {
				params: { id: 'jd-1' },
				data: { jd: { ...jd, createdAt: 'not-a-date' } }
			}
		});
		expect(document.querySelector('time')?.textContent).toBe('not-a-date');
	});

	it('toasts an API error and a fallback when save fails', async () => {
		updateJD.mockRejectedValueOnce(new ApiError(400, 'Title is empty'));
		render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Title is empty');
		});

		cleanup();
		updateJD.mockRejectedValueOnce(new Error('offline'));
		render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not save job description');
		});
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('ignores a second save while the first is in flight', async () => {
		let release: (value: { ok: boolean }) => void = () => {};
		updateJD.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, { props: { params: { id: 'jd-1' }, data: { jd } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		const pending = fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(await screen.findByText('Saving')).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(updateJD).toHaveBeenCalledTimes(1);
		release({ ok: true });
		await pending;
	});
});
