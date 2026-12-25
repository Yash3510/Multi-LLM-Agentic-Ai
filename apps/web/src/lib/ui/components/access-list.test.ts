import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Pack } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import { working } from '$lib/ui/working-pack.svelte';
import AccessList from './AccessList.svelte';

const list = (source = createFakeSource({ pace: 0 })) => render(AccessList, { props: { source } });
const pack: Pack = {
  id: 'core',
  title: 'Core',
  vocabulary: { subject: { one: 'Case', many: 'Cases' }, roles: { admin: 'Workspace admin' } },
  kind: 'cross-sector',
  version: '1.0.0',
  tier: 1,
  signatures: { author: '4CE', approver: 'Asha Rao' },
  tests: { passed: 24, failed: [] },
  active: true,
  dependencies: [],
};

describe('the access roles list', () => {
  afterEach(() => vi.restoreAllMocks());

  it("shows the working pack's names for the roles, with the core role under a renamed one", async () => {
    vi.spyOn(working, 'pack', 'get').mockReturnValue(pack);
    const { findByRole, getByRole } = list();
    expect((await findByRole('row', { name: /^4CE Administrator/ })).textContent).toContain(
      'Workspace admin',
    );
    await fireEvent.click(getByRole('button', { name: 'Edit roles for 4CE Administrator' }));
    const renamed = await findByRole('checkbox', { name: 'Workspace admin' });
    const described = renamed.getAttribute('aria-describedby') ?? '';
    expect(document.getElementById(described)?.textContent?.trim()).toBe('Admin');
  });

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

  it('names no ledger entry when the source gives none', async () => {
    const source = createFakeSource({ pace: 0 });
    const admin = (await source.listAccess()).find((one) => one.id === 'u-admin')!;
    vi.spyOn(source, 'setAccessRoles').mockResolvedValue({ person: admin });
    const { findByRole, getByRole } = list(source);
    await fireEvent.click(await findByRole('button', { name: 'Edit roles for 4CE Administrator' }));
    await fireEvent.click(await findByRole('checkbox', { name: 'Reviewer' }));
    await fireEvent.click(getByRole('button', { name: 'Save roles' }));
    expect((await findByRole('status')).textContent).toBe(
      "4CE Administrator's access roles are saved.",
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
