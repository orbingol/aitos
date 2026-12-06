import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ConfirmDialog from './ConfirmDialog.svelte';

describe('ConfirmDialog', () => {
	afterEach(() => {
		cleanup();
	});

	it('calls onConfirm from the confirm button and uses the destructive variant', async () => {
		const onConfirm = vi.fn();
		render(ConfirmDialog, {
			props: {
				open: true,
				title: 'Delete CV',
				description: 'This CV will be removed.',
				confirmLabel: 'Delete',
				destructive: true,
				onConfirm
			}
		});

		expect(screen.getByText('Delete CV')).toBeTruthy();
		expect(screen.getByText('This CV will be removed.')).toBeTruthy();

		const confirm = await screen.findByRole('button', { name: 'Delete' });
		expect(confirm.getAttribute('class')).toContain('text-destructive');
		await fireEvent.click(confirm);
		expect(onConfirm).toHaveBeenCalledOnce();
	});

	it('closes on cancel without calling onConfirm', async () => {
		const onConfirm = vi.fn();
		render(ConfirmDialog, {
			props: {
				open: true,
				title: 'Delete CV',
				description: 'This CV will be removed.',
				onConfirm
			}
		});

		await fireEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
		expect(onConfirm).not.toHaveBeenCalled();

		const dialog = screen.queryByRole('alertdialog');
		if (dialog) {
			expect(dialog.getAttribute('data-state')).toBe('closed');
		}
	});
});
