import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '#lib/api/client';
import { load } from './+page';
import Page from './+page.svelte';

const { getCV, updateCV, invalidate, toast } = vi.hoisted(() => ({
	getCV: vi.fn(),
	updateCV: vi.fn(),
	invalidate: vi.fn(() => Promise.resolve()),
	toast: { success: vi.fn(), error: vi.fn() }
}));

vi.mock('#lib/api/cv', () => ({
	getCV,
	updateCV
}));

vi.mock('$app/navigation', () => ({
	invalidate
}));

vi.mock('svelte-sonner', () => ({
	toast
}));

const cv = {
	id: 'cv-1',
	filename: 'ada.pdf',
	content: 'binary-ish',
	text: 'Ada Lovelace built engines',
	createdAt: '2024-03-01T15:04:00.000Z'
};

describe('CV detail page', () => {
	beforeEach(() => {
		getCV.mockReset();
		updateCV.mockReset();
		invalidate.mockReset();
		invalidate.mockResolvedValue(undefined);
		toast.success.mockReset();
		toast.error.mockReset();
	});

	afterEach(() => {
		cleanup();
	});

	it('loads one CV and depends on the CV key', async () => {
		const depends = vi.fn();
		const fetchFn = vi.fn();
		getCV.mockResolvedValue(cv);
		await expect(
			load({ fetch: fetchFn, depends, params: { id: 'cv-1' } } as unknown as Parameters<
				typeof load
			>[0])
		).resolves.toEqual({ cv });
		expect(depends).toHaveBeenCalledWith('app:cvs');
		expect(getCV).toHaveBeenCalledWith('cv-1', fetchFn);
	});

	it('rejects when the CV cannot be loaded', async () => {
		getCV.mockRejectedValue(new ApiError(404, 'CV not found'));
		await expect(
			load({
				fetch: vi.fn(),
				depends: vi.fn(),
				params: { id: 'missing' }
			} as unknown as Parameters<typeof load>[0])
		).rejects.toMatchObject({
			status: 404,
			body: { status: 404, message: 'CV not found' }
		});
	});

	it('shows the filename, id, created date, and text field', () => {
		const view = render(Page, { props: { params: { id: 'cv-1' }, data: { cv } } });

		expect(screen.getByRole('heading', { level: 1, name: cv.filename })).toBeTruthy();
		expect(screen.getByText(cv.id)).toBeTruthy();
		expect(view.container.querySelector(`time[datetime="${cv.createdAt}"]`)).toBeTruthy();
		expect(screen.getByRole('region', { name: 'CV text' }).textContent).toBe(cv.text);
		expect(screen.queryByText(cv.content)).toBeNull();
		expect(screen.getByRole('button', { name: 'Edit' })).toBeTruthy();
	});

	it('saves edited text', async () => {
		let release: (value: { ok: boolean }) => void = () => {};
		updateCV.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, { props: { params: { id: 'cv-1' }, data: { cv } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		const textbox = screen.getByLabelText('CV text');
		expect((textbox as HTMLTextAreaElement).value).toBe(cv.text);
		await fireEvent.input(textbox, { target: { value: 'Updated resume' } });

		const pending = fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(await screen.findByText('Saving')).toBeTruthy();
		expect(document.querySelector('[data-slot="skeleton"]')).toBeTruthy();
		expect(updateCV).toHaveBeenCalledWith(cv.id, 'Updated resume');

		release({ ok: true });
		await pending;
		await vi.waitFor(() => {
			expect(invalidate).toHaveBeenCalledWith('app:cvs');
		});
		expect(toast.success).toHaveBeenCalledWith('CV saved');
	});

	it('cancel restores the loaded text', async () => {
		render(Page, { props: { params: { id: 'cv-1' }, data: { cv } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.input(screen.getByLabelText('CV text'), { target: { value: 'Changed' } });
		await fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
		await tick();

		expect(screen.queryByRole('textbox', { name: 'CV text' })).toBeNull();
		expect(screen.getByRole('region', { name: 'CV text' }).textContent).toBe(cv.text);
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		expect((screen.getByLabelText('CV text') as HTMLTextAreaElement).value).toBe(cv.text);
		expect(updateCV).not.toHaveBeenCalled();
	});

	it('toasts an API error when save fails', async () => {
		updateCV.mockRejectedValue(new ApiError(400, 'Text is empty'));
		render(Page, { props: { params: { id: 'cv-1' }, data: { cv } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Text is empty');
		});
		expect(screen.getByLabelText('CV text')).toBeTruthy();
		expect(invalidate).not.toHaveBeenCalled();
	});

	it('toasts a fallback when save fails for another reason', async () => {
		updateCV.mockRejectedValue(new Error('offline'));
		render(Page, { props: { params: { id: 'cv-1' }, data: { cv } } });
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		await vi.waitFor(() => {
			expect(toast.error).toHaveBeenCalledWith('Could not save CV');
		});
	});

	it('shows an unparseable created time and ignores a second save', async () => {
		let release: (value: { ok: boolean }) => void = () => {};
		updateCV.mockImplementation(
			() =>
				new Promise((resolve) => {
					release = resolve;
				})
		);
		render(Page, {
			props: {
				params: { id: 'cv-1' },
				data: { cv: { ...cv, createdAt: 'not-a-date' } }
			}
		});
		expect(document.querySelector('time')?.textContent).toBe('not-a-date');
		await fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
		const pending = fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(await screen.findByText('Saving')).toBeTruthy();
		await fireEvent.click(screen.getByRole('button', { name: 'Save' }));
		expect(updateCV).toHaveBeenCalledTimes(1);
		release({ ok: true });
		await pending;
	});
});
