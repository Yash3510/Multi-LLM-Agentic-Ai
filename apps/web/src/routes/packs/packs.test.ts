import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type Pack, type User } from '$lib/data';
import Page from './+page.svelte';

const packs: Pack[] = [
  {
    id: 'core',
    title: 'Core',
    vocabulary: { subject: { one: 'Case', many: 'Cases' } },
    kind: 'cross-sector',
    version: '1.0.0',
    tier: 1,
    signatures: { author: '4CE', approver: 'Asha Rao' },
    tests: { passed: 24, failed: [] },
    active: true,
    dependencies: [],
  },
  {
    id: 'checks',
    title: 'Batch checks',
    vocabulary: { subject: { one: 'Batch', many: 'Batches' } },
    kind: 'sector',
    version: '0.3.0',
    tier: 2,
    signatures: { author: 'Example Labs' },
    tests: { passed: 11, failed: ['T3 · a limit with no unit'] },
    active: false,
    dependencies: ['core'],
  },
];
const admin: User = { id: 'u-1', name: 'Asha Rao', email: 'asha@example.test', role: 'admin' };
const page = (user: User) =>
  render(Page, { props: { data: { packs, user, chats: [] }, params: {} } });

describe('the pack registry', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows each pack with its kind, version, tier, signatures, tests, state and dependencies', () => {
    const { getByRole } = page(admin);
    const core = getByRole('row', { name: /^Core/ });
    for (const part of [
      'Cross-sector',
      '1.0.0',
      'Tier 1',
      '4CE',
      'Asha Rao',
      '24 passed',
      'Active',
    ])
      expect(core.textContent).toContain(part);
    const checks = getByRole('row', { name: /^Batch checks/ });
    for (const part of ['Sector', 'Not approved', '1 failing: T3 · a limit with no unit', 'core'])
      expect(checks.textContent).toContain(part);
  });

  it("opens each pack's detail from its title", () => {
    const { getByRole } = page(admin);
    expect(getByRole('link', { name: 'Batch checks' }).getAttribute('href')).toBe('/packs/checks');
  });

  it('asks before activating, naming the ledger entry, then shows a refusal with its reason', async () => {
    const refusal = "Batch checks has no approver's signature, so it can't be trusted.";
    vi.spyOn(data, 'setPackActive').mockRejectedValue(new Error(refusal));
    const { getByRole, findByRole } = page(admin);
    await fireEvent.click(getByRole('button', { name: 'Activate Batch checks' }));
    expect((await findByRole('alertdialog')).textContent).toContain('pack.activate');
    await fireEvent.click(getByRole('button', { name: 'Activate' }));
    expect((await findByRole('alert')).textContent).toBe(refusal);
  });

  it('shows the pack active, with its ledger entry, once activated', async () => {
    vi.spyOn(data, 'setPackActive').mockResolvedValue({
      pack: { ...packs[1], active: true },
      ledger: 1043,
    });
    const { getByRole, findByRole } = page(admin);
    await fireEvent.click(getByRole('button', { name: 'Activate Batch checks' }));
    await fireEvent.click(await findByRole('button', { name: 'Activate' }));
    expect((await findByRole('status')).textContent).toContain('ledger entry 1043');
    expect(getByRole('row', { name: /^Batch checks/ }).textContent).toContain('Active');
  });

  it('offers activating only to an Admin', () => {
    const { queryByRole } = page({ ...admin, role: 'user' });
    expect(queryByRole('button', { name: /^Activate/ })).toBeNull();
  });
});
