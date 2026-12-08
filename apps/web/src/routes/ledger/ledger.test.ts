import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { LedgerGroup, LedgerRecord, LedgerView } from '$lib/data';
import { formatHashFull, formatHashShort } from '$lib/ui/format';
import Page from './+page.svelte';

const hex = (digit: string) => digit.repeat(64);
const entry = (seq: number, more: Partial<LedgerRecord>): LedgerRecord => ({
  seq,
  at: '2026-12-02T08:00:00.000Z',
  type: 'identity.signin.success',
  group: 'administration',
  actor: 'Asha Rao',
  refs: {},
  prev: hex(String(seq - 1).slice(-1)),
  hash: hex(String(seq).slice(-1)),
  sealed: false,
  ...more,
});
const view: LedgerView = {
  entries: [
    entry(1038, { type: 'file.write', group: 'evidence', outputs: hex('c'), sealed: true }),
    entry(1042, {
      type: 'approval.decision',
      group: 'sign-off',
      run: 'run-0142',
      case: 'case-0142',
      refs: { outcome: 'released' },
    }),
  ],
  chain: { state: 'intact', to: 1042 },
  checkpoint: { seq: 1038, at: '2026-12-02T07:30:00.000Z' },
};
type Filters = { group?: LedgerGroup; run?: string; case?: string; pack?: string };
const page = (shown: LedgerView, at?: number, chosen: Filters = {}) => {
  const filters = { group: undefined, run: undefined, case: undefined, pack: undefined, ...chosen };
  return render(Page, {
    props: { data: { ledger: shown, at, filters, user: undefined, chats: [] }, params: {} },
  });
};

describe('the ledger', () => {
  it("shows the chain's state and each entry's columns", () => {
    const { getByRole, getByText } = page(view);
    expect(getByText(/^The chain is intact through entry 1042/)).toBeTruthy();
    expect(getByText(/Signed up to entry 1038/)).toBeTruthy();
    const decision = getByRole('row', { name: /^1042/ });
    // The row has the previous hash; its own opens with the row (web-screens.md, /ledger).
    for (const part of ['approval.decision', 'Asha Rao', 'run-0142', formatHashShort(hex('1'))])
      expect(decision.textContent).toContain(part);
    expect(decision.textContent).not.toContain(formatHashShort(hex('2')));
    expect(getByRole('row', { name: /^1038/ }).textContent).toContain('Sealed');
    expect(
      getByRole('link', { name: `Previous: ${formatHashShort(hex('1'))}` }).getAttribute('href'),
    ).toBe('/ledger?at=1041');
  });

  it('opens an entry to its full hashes and refs', async () => {
    const { getByRole, getByText } = page(view);
    await fireEvent.click(getByRole('button', { name: 'Open entry 1042' }));
    expect(getByText(formatHashFull(hex('2')))).toBeTruthy();
    expect(getByText('outcome')).toBeTruthy();
    expect(getByText('released')).toBeTruthy();
  });

  it('opens the entry named in the address', () => {
    const { getByRole } = page(view, 1038);
    expect(getByRole('button', { name: 'Close entry 1038' }).getAttribute('aria-expanded')).toBe(
      'true',
    );
  });

  it('shows a broken entry as a stop row, and says where the chain breaks', () => {
    const { getByRole } = page({ ...view, chain: { state: 'broken', at: 1042 } });
    expect(getByRole('alert').textContent).toContain('The chain is broken at entry 1042.');
    expect(getByRole('row', { name: /^1042/ }).getAttribute('data-broken')).not.toBeNull();
  });

  it("shows only the entries matching the address's filters", () => {
    const { getByRole, queryByRole } = page(view, undefined, { group: 'sign-off' });
    expect(getByRole('row', { name: /^1042/ })).toBeTruthy();
    expect(queryByRole('row', { name: /^1038/ })).toBeNull();
  });

  it('names the filters when nothing matches, and offers every entry again', () => {
    const { getByRole, getByText } = page(view, undefined, { group: 'packs', run: 'run-0142' });
    expect(getByText('No entries match these filters: group Packs, run run-0142.')).toBeTruthy();
    expect(getByRole('link', { name: 'Show every entry' }).getAttribute('href')).toBe('/ledger');
  });
});
