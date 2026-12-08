import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, FieldError, type Draft } from '$lib/data';
import { formatHashShort } from '$lib/ui/format';
import Page from './+page.svelte';

const draft: Draft = {
  packId: 'core',
  title: 'Core',
  base: { version: '1.0.0', hash: '3'.repeat(64) },
  rules: [],
  tests: [
    { id: 'T1', name: 'R2 passes at 80 %', rule: 'R2', value: 80, expect: 'PASS', got: 'PASS' },
    {
      id: 'T2',
      name: 'R2 passes at its limit, 85 %',
      rule: 'R2',
      value: 85,
      expect: 'PASS',
      got: 'PASS',
    },
  ],
  changes: [{ rule: 'R2', what: "Band 1's limit", before: '85 %', after: '90 %' }],
};
const page = (shown: Draft) =>
  render(Page, {
    props: { data: { draft: shown, user: undefined, chats: [] }, params: { packId: 'core' } },
  });

describe('saving and signing a version', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the changes, tests and next version, then signs and shows the version and entry', async () => {
    const hash = 'a'.repeat(64);
    const signed = vi
      .spyOn(data, 'signDraft')
      .mockResolvedValue({ version: '1.1.0', hash, ledger: 1044 });
    const { findByText, getByRole, getByText } = page(draft);
    expect(getByRole('listitem').textContent).toContain("R2 Band 1's limit: 85 % → 90 %");
    expect(getByText('2 of 2 tests pass')).toBeTruthy();
    expect(getByRole('textbox', { name: 'New version' })).toHaveProperty('value', '1.1.0');
    await fireEvent.click(getByRole('button', { name: 'Sign as author' }));
    expect(signed).toHaveBeenCalledWith('core', '1.1.0');
    expect(await findByText('Signed version 1.1.0 as its author.')).toBeTruthy();
    expect(getByText(formatHashShort(hash))).toBeTruthy();
    expect(getByRole('link', { name: 'Ledger entry 1044' }).getAttribute('href')).toBe(
      '/ledger?at=1044',
    );
    // The draft has closed, so the way back is to Pack Studio.
    expect(getByRole('link', { name: 'Back to Pack Studio' }).getAttribute('href')).toBe('/studio');
  });

  it('blocks signing while a test fails, naming it', () => {
    const failing: Draft = {
      ...draft,
      tests: [{ ...draft.tests[0], got: 'FAIL' }, draft.tests[1]],
    };
    const { getByRole, getByText } = page(failing);
    expect(getByText("T1 fails, so the draft can't be signed.")).toBeTruthy();
    expect(getByRole('button', { name: 'Sign as author' }).hasAttribute('disabled')).toBe(true);
  });

  it('blocks signing when nothing changed', () => {
    const { getByRole, getByText } = page({ ...draft, changes: [] });
    expect(getByText('Nothing changed, so there is nothing to sign.')).toBeTruthy();
    expect(getByRole('button', { name: 'Sign as author' }).hasAttribute('disabled')).toBe(true);
  });

  it('says why a version is refused, on its field', async () => {
    vi.spyOn(data, 'signDraft').mockRejectedValue(
      new FieldError('version', 'The new version must come after 1.0.0.'),
    );
    const { findByText, getByRole } = page(draft);
    await fireEvent.click(getByRole('button', { name: 'Sign as author' }));
    expect(await findByText('The new version must come after 1.0.0.')).toBeTruthy();
  });
});
