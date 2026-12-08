import { render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { Verification } from '$lib/data';
import { formatHashFull } from '$lib/ui/format';
import Page from './+page.svelte';

const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';
const at = '2026-12-02T08:00:00.000Z';
const released: Verification = {
  fingerprint,
  result: 'released',
  entry: 1042,
  chain: { state: 'intact', to: 1042 },
  checkpoint: { seq: 1038, at },
  release: { runId: 'run-0142', subject: 'CASE-0142', approver: 'Asha Rao', at },
};
const page = (verification?: Verification, malformed = false) =>
  render(Page, {
    props: {
      data: {
        fingerprint: verification?.fingerprint ?? 'xyz',
        verification,
        malformed,
        user: undefined,
        chats: [],
      },
      params: { fingerprint: verification?.fingerprint ?? 'xyz' },
    },
  });

describe('the verification page', () => {
  it('shows a release as released and unchanged, with its fingerprint, entry, chain and details', () => {
    const { getByRole, getByText } = page(released);
    expect(getByRole('heading', { level: 1, name: 'Released, unchanged' })).toBeTruthy();
    expect(getByText(formatHashFull(fingerprint))).toBeTruthy();
    expect(getByRole('button', { name: 'Copy the fingerprint' })).toBeTruthy();
    expect(getByText('Ledger entry 1042')).toBeTruthy();
    expect(getByText('The chain is intact from entry 1042 through entry 1042.')).toBeTruthy();
    expect(
      getByText(/^No signed checkpoint covers it yet: the latest signs entry 1038/),
    ).toBeTruthy();
    expect(getByRole('link', { name: 'run-0142' }).getAttribute('href')).toBe('/runs/run-0142');
    for (const part of ['CASE-0142', 'Asha Rao']) expect(getByText(part)).toBeTruthy();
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
