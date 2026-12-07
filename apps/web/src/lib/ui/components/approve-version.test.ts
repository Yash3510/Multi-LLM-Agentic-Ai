import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import type { DataSource } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import ApproveVersionDialog from './ApproveVersionDialog.svelte';

const dialog = (source: DataSource, onapproved = vi.fn()) =>
  render(ApproveVersionDialog, {
    props: {
      source,
      version: {
        packId: 'core',
        title: 'Core',
        version: '1.1.0',
        author: 'Asha Rao',
        ledger: 1044,
      },
      open: true,
      onapproved,
    },
  });

describe('approving a version', () => {
  it('releases only on the typed word approve, then shows the ledger entry', async () => {
    const source: DataSource = {
      ...createFakeSource({ pace: 0 }),
      approveVersion: vi.fn().mockResolvedValue({ ledger: 1046 }),
    };
    const onapproved = vi.fn();
    const { findByText, getByRole } = dialog(source, onapproved);
    const approve = getByRole('button', { name: 'Approve' });
    expect(approve.hasAttribute('disabled')).toBe(true);
    await fireEvent.input(getByRole('textbox', { name: 'Type approve to sign' }), {
      target: { value: 'approve' },
    });
    await fireEvent.click(approve);
    expect(source.approveVersion).toHaveBeenCalledWith('core', '1.1.0');
    expect(await findByText('Approved: ledger entry 1046.')).toBeTruthy();
    expect(onapproved).toHaveBeenCalled();
  });

  it('shows a refusal, saying why', async () => {
    const source: DataSource = {
      ...createFakeSource({ pace: 0 }),
      approveVersion: vi.fn().mockRejectedValue(new Error("Its author can't also approve it.")),
    };
    const { findByRole, getByRole } = dialog(source);
    await fireEvent.input(getByRole('textbox', { name: 'Type approve to sign' }), {
      target: { value: 'approve' },
    });
    await fireEvent.click(getByRole('button', { name: 'Approve' }));
    expect((await findByRole('alert')).textContent).toBe("Its author can't also approve it.");
  });
});
