import { render } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { data, type User, type Verification } from '$lib/data';
import { formatHashFull } from '$lib/ui/format';
import Page from './+page.svelte';
import { load } from './+page';

const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';
const at = '2026-12-02T08:00:00.000Z';
const asha: User = { id: 'u-asha', name: 'Asha Rao', email: 'asha@example.com', role: 'admin' };
// What anyone sees of a release; the run, its subject and its approver are for a signed-in person.
const seen: Verification = {
  fingerprint,
  result: 'released',
  entry: 1042,
  chain: { state: 'intact', to: 1042 },
  checkpoint: { seq: 1038, at },
  releasedAt: at,
};
const released: Verification = {
  ...seen,
  release: { runId: 'run-0142', subject: 'CASE-0142', approver: 'Asha Rao' },
};
const waiting: User = { ...asha, role: 'pending' };
const page = (verification?: Verification, malformed = false, user: User | null = asha) =>
  render(Page, {
    props: {
      data: {
        fingerprint: verification?.fingerprint ?? 'xyz',
        verification,
        malformed,
        user: user ?? undefined,
        chats: [],
      },
      params: { fingerprint: verification?.fingerprint ?? 'xyz' },
    },
  });

describe('the verification page', () => {
  it('shows a release as released and unchanged, with its fingerprint, entry, chain and details', () => {
    const { container, getByRole, getByText, queryByRole } = page(released);
    expect(getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeTruthy();
    expect(getByText(formatHashFull(fingerprint))).toBeTruthy();
    expect(getByRole('button', { name: 'Copy the fingerprint' })).toBeTruthy();
    expect(getByRole('link', { name: 'Ledger entry 1042' }).getAttribute('href')).toBe(
      '/ledger?at=1042',
    );
    expect(getByText('The chain is intact from entry 1042 through entry 1042.')).toBeTruthy();
    expect(
      getByText(/^No signed checkpoint covers it yet: the latest signs entry 1038/),
    ).toBeTruthy();
    expect(getByRole('link', { name: 'run-0142' }).getAttribute('href')).toBe('/runs/run-0142');
    for (const part of ['CASE-0142', 'Asha Rao', 'Released']) expect(getByText(part)).toBeTruthy();
    expect(container.querySelector(`time[datetime="${at}"]`)).toBeTruthy();
    expect(queryByRole('link', { name: 'Sign in' })).toBeNull();
  });

  it('signed out, shows the result, the entry, the chain and when, and offers sign-in for the rest', () => {
    const { container, getByRole, getByText, queryByRole, queryByText } = page(seen, false, null);
    expect(getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeTruthy();
    expect(getByText(formatHashFull(fingerprint))).toBeTruthy();
    // The ledger needs signing in, so the entry is named but not linked.
    expect(getByText('Ledger entry 1042')).toBeTruthy();
    expect(queryByRole('link', { name: 'Ledger entry 1042' })).toBeNull();
    expect(getByText('The chain is intact from entry 1042 through entry 1042.')).toBeTruthy();
    expect(getByText('Released')).toBeTruthy();
    expect(container.querySelector(`time[datetime="${at}"]`)).toBeTruthy();
    expect(queryByText('Approved by')).toBeNull();
    expect(getByRole('link', { name: 'Sign in' }).getAttribute('href')).toBe('/auth');
    // Nor the egress pill, which opens a signed-in page.
    expect(container.querySelector('a[href="/sovereignty"]')).toBeNull();
  });

  it('gives an account waiting for approval no more than someone signed out', async () => {
    const { getByText, queryByRole, container } = page(seen, false, waiting);
    expect(getByText('Ledger entry 1042')).toBeTruthy();
    expect(queryByRole('link', { name: 'Ledger entry 1042' })).toBeNull();
    expect(container.querySelector('a[href="/sovereignty"]')).toBeNull();
    // They are signed in already, so signing in isn't offered.
    expect(queryByRole('link', { name: 'Sign in' })).toBeNull();

    vi.spyOn(data, 'verifyRelease').mockResolvedValueOnce({ ...released });
    const loaded = await load({
      params: { fingerprint },
      url: new URL(`http://localhost/verify/${fingerprint}`),
      parent: async () => ({ user: waiting }),
    } as unknown as Parameters<typeof load>[0]);
    expect(loaded).toMatchObject({ verification: seen });
    expect(loaded).not.toHaveProperty('verification.release');
  });

  it('says when there is no record of the fingerprint', () => {
    const { getByRole } = page({ fingerprint, result: 'unknown' });
    expect(getByRole('heading', { level: 1, name: 'No record of this fingerprint' })).toBeTruthy();
  });

  it('says when the ledger could not be checked, never that it is valid', () => {
    const { getByRole, queryByText } = page({ fingerprint, result: 'unchecked' });
    expect(getByRole('heading', { level: 1, name: 'Could not check' })).toBeTruthy();
    expect(queryByText(/unchanged/)).toBeNull();
  });

  it('shows a broken chain as a stop row', () => {
    const { getByRole } = page({ ...released, chain: { state: 'broken', at: 1042 } });
    expect(getByRole('alert').textContent).toBe('Entry 1042 was changed after it was written.');
  });

  it('says a malformed fingerprint is malformed, without asking the ledger', () => {
    const { getByRole } = page(undefined, true);
    expect(getByRole('heading', { level: 1, name: "This isn't a fingerprint" })).toBeTruthy();
  });
});
