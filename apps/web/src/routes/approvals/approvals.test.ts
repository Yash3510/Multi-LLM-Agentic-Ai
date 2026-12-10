import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { ApprovalQueue, Pack } from '$lib/data';
import { working } from '$lib/ui/working-pack.svelte';
import Page from './+page.svelte';

const ago = (hours: number) => new Date(Date.now() - hours * 3_600_000).toISOString();
const queue: ApprovalQueue = {
  roles: ['admin', 'reviewer'],
  approvals: [
    {
      runId: 'run-1',
      question: 'Is R2 within the limit?',
      subject: 'CASE-0143',
      pack: { name: 'Core', version: '1.0.0' },
      classification: 'Internal',
      gateRole: 'reviewer',
      requestedBy: 'Ravi Kumar',
      since: ago(2),
      state: 'pending',
      forMe: true,
      mine: false,
    },
    {
      runId: 'run (draft)',
      question: 'Review the duration readings',
      pack: { name: 'Core', version: '1.0.0' },
      gateRole: 'reviewer',
      requestedBy: 'Asha Rao',
      since: ago(1),
      state: 'second-person',
      forMe: false,
      mine: true,
    },
    {
      runId: 'run-3',
      question: 'Is the batch size within the limit?',
      pack: { name: 'Core', version: '1.0.0' },
      gateRole: 'reviewer',
      requestedBy: 'Asha Rao',
      since: ago(0.5),
      state: 'higher-role',
      higherRole: 'Approver',
      forMe: false,
      mine: true,
    },
  ],
};
const page = (shown: ApprovalQueue) =>
  render(Page, { props: { data: { queue: shown, user: undefined, chats: [] }, params: {} } });

describe('the approval queue', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows each approval with its pack, classification, gate role, requester, wait and state', () => {
    const { getByRole } = page(queue);
    const first = getByRole('row', { name: /^Is R2 within the limit/ });
    for (const part of ['CASE-0143', 'Core@1.0.0', 'Internal', 'Reviewer', 'Ravi Kumar', '2h'])
      expect(first.textContent).toContain(part);
    expect(first.textContent).toContain('Pending');
    expect(getByRole('link', { name: /^Is R2 within the limit/ }).getAttribute('href')).toBe(
      '/runs/run-1/sign-off',
    );
    const second = getByRole('row', { name: /^Review the duration readings/ });
    expect(second.textContent).toContain('Needs a second person');
    expect(getByRole('row', { name: /^Is the batch size/ }).textContent).toContain(
      'Needs a higher role: Approver',
    );
    expect(getByRole('link', { name: /^Review the duration/ }).getAttribute('href')).toBe(
      '/runs/run%20(draft)/sign-off',
    );
  });

  it("names the gate role in the run's own pack's words, whatever the working pack", () => {
    const batch = {
      name: 'Batch checks',
      version: '0.3.0',
      roles: { reviewer: 'Release reviewer' },
    };
    const asked = { ...queue, approvals: [{ ...queue.approvals[0], pack: batch }] };
    const { getByRole, unmount } = page(asked);
    expect(getByRole('row', { name: /^Is R2 within the limit/ }).textContent).toContain(
      'Release reviewer',
    );
    unmount();
    const pack: Pack = {
      id: 'batch-checks',
      title: 'Batch checks',
      vocabulary: {
        subject: { one: 'Batch', many: 'Batches' },
        roles: { reviewer: 'Release reviewer' },
      },
      kind: 'sector',
      version: '0.3.0',
      tier: 2,
      signatures: { author: 'Example Labs', approver: 'Asha Rao' },
      tests: { passed: 18, failed: [] },
      active: true,
      dependencies: ['core'],
    };
    // With Batch checks the working pack, a run asked under Core keeps Core's name for the role.
    vi.spyOn(working, 'pack', 'get').mockReturnValue(pack);
    const row = page(queue).getByRole('row', { name: /^Is R2 within the limit/ });
    expect(row.textContent).toContain('Reviewer');
    expect(row.textContent).not.toContain('Release reviewer');
  });

  it('shows what is for the person to decide, and what they asked for', async () => {
    const { getByRole, queryByRole } = page(queue);
    await fireEvent.click(getByRole('radio', { name: 'For me to decide' }));
    expect(getByRole('row', { name: /^Is R2 within the limit/ })).toBeTruthy();
    expect(queryByRole('row', { name: /^Review the duration readings/ })).toBeNull();
    await fireEvent.click(getByRole('radio', { name: 'I asked for' }));
    expect(getByRole('row', { name: /^Review the duration readings/ })).toBeTruthy();
    expect(queryByRole('row', { name: /^Is R2 within the limit/ })).toBeNull();
  });

  it('says when nothing waits, naming the roles it checked', () => {
    const { getByText } = page({ approvals: [], roles: ['admin', 'author'] });
    expect(getByText('Nothing is waiting for you.')).toBeTruthy();
    expect(getByText('Checked against your roles: Admin, Author.')).toBeTruthy();
  });
});
