import { fireEvent, render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type Draft, type StudioHome } from '$lib/data';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
const { goto } = await import('$app/navigation');

const home: StudioHome = {
  author: true,
  approver: false,
  waiting: [],
  packs: [
    {
      id: 'core',
      title: 'Core',
      version: '1.0.0',
      draft: { base: '1.0.0', changes: 1, failing: 1 },
    },
    { id: 'batch-checks', title: 'Batch checks', version: '0.3.0' },
  ],
};
const page = (shown: StudioHome) =>
  render(Page, { props: { data: { home: shown, user: undefined, chats: [] }, params: {} } });

describe("Pack Studio's home", () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows each pack with its signed version and its draft', () => {
    const { getByRole } = page(home);
    const core = getByRole('row', { name: /^Core/ });
    for (const part of ['1.0.0', 'Draft from 1.0.0: 1 change, 1 failing test'])
      expect(core.textContent).toContain(part);
    expect(getByRole('link', { name: 'Continue the draft of Core' }).getAttribute('href')).toBe(
      '/studio/core',
    );
    expect(getByRole('row', { name: /^Batch checks/ }).textContent).toContain('No draft');
  });

  it('starts a draft from the signed version, then opens it', async () => {
    const fresh: Draft = {
      packId: 'batch-checks',
      title: 'Batch checks',
      base: { version: '0.3.0', hash: '3'.repeat(64) },
      rules: [],
      tests: [],
      changes: [],
    };
    const started = vi.spyOn(data, 'startDraft').mockResolvedValue(fresh);
    const { getByRole } = page(home);
    await fireEvent.click(
      getByRole('button', { name: 'Start a draft of Batch checks from version 0.3.0' }),
    );
    expect(started).toHaveBeenCalledWith('batch-checks');
    await waitFor(() => expect(goto).toHaveBeenCalledWith('/studio/batch-checks'));
  });

  it('shows a Pack Approver the versions waiting for their signature, each opening Approve', async () => {
    const { findByRole, getByRole } = page({
      packs: [],
      author: false,
      approver: true,
      waiting: [
        { packId: 'core', title: 'Core', version: '1.1.0', author: 'Asha Rao', ledger: 1044 },
      ],
    });
    const row = getByRole('row', { name: /^Core/ });
    for (const part of ['1.1.0', 'Asha Rao', '1044']) expect(row.textContent).toContain(part);
    await fireEvent.click(getByRole('button', { name: 'Approve Core 1.1.0' }));
    expect((await findByRole('dialog')).textContent).toContain('Its author, Asha Rao, signed it.');
  });

  it('says the Pack Author role is needed, for someone without it', () => {
    const { getByText, queryByRole } = page({
      packs: [],
      author: false,
      approver: false,
      waiting: [],
    });
    expect(
      getByText('Pack Studio is for people with the Pack Author or Pack Approver role.'),
    ).toBeTruthy();
    expect(queryByRole('table')).toBeNull();
  });
});
