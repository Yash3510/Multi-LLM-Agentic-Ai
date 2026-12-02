import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import { createFakeSource } from '$lib/data/fake';
import AccessList from './AccessList.svelte';

const list = () => render(AccessList, { props: { source: createFakeSource({ pace: 0 }) } });

describe('the access roles list', () => {
  it('shows each person with their email, access roles, groups, last sign-in and lock', async () => {
    const { findByRole, getAllByRole } = list();
    const row = await findByRole('row', { name: /^4CE Administrator/ });
    for (const part of ['admin@4ce.local', 'Admin', 'No groups', '1m', 'Can sign in'])
      expect(row.textContent).toContain(part);
    const head = getAllByRole('columnheader').map((one) => one.textContent?.trim());
    expect(head).toEqual(
      expect.arrayContaining(['Person', 'Access roles', 'Groups', 'Last sign-in', 'Locked']),
    );
  });

  it('saves roles from the dialog, then shows them with the ledger entry', async () => {
    const { findByRole, getByRole } = list();
    await fireEvent.click(await findByRole('button', { name: 'Edit roles for 4CE Administrator' }));
    const dialog = await findByRole('dialog');
    expect(dialog.querySelectorAll('[role="checkbox"]')).toHaveLength(8);
    await fireEvent.click(getByRole('checkbox', { name: 'Reviewer' }));
    await fireEvent.click(getByRole('button', { name: 'Save roles' }));
    expect((await findByRole('status')).textContent).toBe(
      "4CE Administrator's access roles are saved: ledger entry 1043 (config.change).",
    );
    expect(getByRole('row', { name: /^4CE Administrator/ }).textContent).toContain(
      'Admin, Reviewer',
    );
  });

  it('asks before locking, locks, and shows a refusal for the last unlocked Admin', async () => {
    const { findByRole, getByRole } = list();
    await fireEvent.click(await findByRole('button', { name: 'Lock 4CE Administrator' }));
    expect((await findByRole('alertdialog')).textContent).toContain('config.change');
    await fireEvent.click(getByRole('button', { name: 'Lock' }));
    expect((await findByRole('status')).textContent).toContain('4CE Administrator is locked');
    expect(getByRole('row', { name: /^4CE Administrator/ }).textContent).toContain('Locked');
    await fireEvent.click(getByRole('button', { name: 'Lock Asha Rao' }));
    await fireEvent.click(await findByRole('button', { name: 'Lock' }));
    expect((await findByRole('alert')).textContent).toBe(
      'Asha Rao is the last unlocked Admin; make someone else an Admin first.',
    );
  });
});
