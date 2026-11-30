import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { CaseList } from '$lib/data';
import { formatDateTime } from '$lib/ui/format';
import Page from './+page.svelte';

const pack = { name: 'Core', version: '1.0.0' };
const list: CaseList = {
  subject: { one: 'Case', many: 'Cases' },
  cases: [
    {
      id: 'c-3',
      identifier: 'CASE-0143',
      type: 'Batch',
      pack,
      awaiting: true,
      activity: '2026-10-09T05:10:00.000Z',
    },
    {
      id: 'c-2',
      identifier: 'CASE-0142',
      type: 'Batch',
      pack,
      verdict: 'REVIEW',
      awaiting: false,
      activity: '2026-10-08T08:35:00.000Z',
    },
  ],
};
const page = (cases: CaseList) =>
  render(Page, { props: { data: { cases, user: undefined, chats: [] }, params: {} } });

describe('the case list', () => {
  it("shows each case's type, pack, latest verdict, sign-off and last activity", () => {
    const { getByRole } = page(list);
    const decided = getByRole('row', { name: /^CASE-0142/ });
    for (const part of [
      'Batch',
      'Core@1.0.0',
      'Review',
      formatDateTime('2026-10-08T08:35:00.000Z'),
    ])
      expect(decided.textContent).toContain(part);
    const waiting = getByRole('row', { name: /^CASE-0143/ });
    expect(waiting.textContent).toContain('Awaiting');
    expect(waiting.textContent).toContain('None yet');
    expect(getByRole('link', { name: 'CASE-0142' }).getAttribute('href')).toBe('/cases/c-2');
  });

  it('narrows to the cases awaiting sign-off', async () => {
    const { getByRole, queryByRole } = page(list);
    await fireEvent.click(getByRole('radio', { name: 'Awaiting sign-off' }));
    expect(getByRole('row', { name: /^CASE-0143/ })).toBeTruthy();
    expect(queryByRole('row', { name: /^CASE-0142/ })).toBeNull();
  });

  it("says when there are none yet, in the pack's word", () => {
    const { getByText, queryByRole } = page({ ...list, cases: [] });
    expect(getByText('No cases yet')).toBeTruthy();
    expect(queryByRole('table')).toBeNull();
  });
});
