import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { Case } from '$lib/data';
import Page from './+page.svelte';

const found: Case = {
  id: 'c-2',
  identifier: 'CASE-0142',
  type: 'Batch',
  pack: { name: 'Core', version: '1.0.0' },
  attributes: [{ label: 'Batch', value: 'Second' }],
  timeline: [
    {
      at: '2026-11-30T09:00:00.000Z',
      kind: 'approval',
      text: 'Released by Asha Rao',
      runId: 'run-1',
    },
    {
      at: '2026-11-30T08:00:00.000Z',
      kind: 'evidence',
      text: 'Added the report',
      evidenceId: 'ev 1',
    },
  ],
  evidence: [{ id: 'ev 1', name: 'The report', kind: 'Batch report', pages: 2, observations: 5 }],
  runs: [
    {
      id: 'run-1',
      question: 'Is R2 within the limit?',
      outcome: 'released',
      at: '2026-11-30T08:05:00.000Z',
    },
  ],
  observations: [],
  deliverables: [],
};
const page = (shown: Case) =>
  render(Page, {
    props: { data: { case: shown, user: undefined, chats: [] }, params: { caseId: shown.id } },
  });

describe('the case page', () => {
  it('shows the subject with its attributes, and its history newest first, each entry linking', () => {
    const { getByRole, getByText, getAllByRole } = page(found);
    expect(getByRole('heading', { level: 1, name: 'CASE-0142' })).toBeTruthy();
    expect(getByText(/Core@1\.0\.0/)).toBeTruthy();
    expect(getByText('Second')).toBeTruthy();
    const history = getAllByRole('listitem').filter((item) => item.closest('ol'));
    expect(history[0]?.textContent).toContain('Released by Asha Rao');
    expect(getByRole('link', { name: 'Released by Asha Rao' }).getAttribute('href')).toBe(
      '/runs/run-1',
    );
    expect(getByRole('link', { name: 'Added the report' }).getAttribute('href')).toBe(
      '/evidence/ev%201',
    );
  });

  it('lists its evidence and its runs on their tabs, each linking to where it opens', async () => {
    const { getByRole, getByText } = page(found);
    expect(getByRole('link', { name: 'The report' }).getAttribute('href')).toBe('/evidence/ev%201');
    expect(getByText(/2 pages · 5 observations/)).toBeTruthy();
    await fireEvent.click(getByRole('tab', { name: /^Runs/ }));
    expect(getByRole('link', { name: 'Is R2 within the limit?' }).getAttribute('href')).toBe(
      '/runs/run-1',
    );
    expect(getByText(/^Released · /)).toBeTruthy();
  });

  it('lists observations with their rule and verdict, each opening its box, and deliverables as file cards', async () => {
    const withMore: Case = {
      ...found,
      observations: [
        {
          evidenceId: 'ev 1',
          index: 2,
          parameter: 'Ratio',
          value: '82.5',
          unit: '%',
          rule: 'R2',
          verdict: 'PASS',
        },
        { evidenceId: 'ev 1', index: 1, parameter: 'Batch', value: 'Second' },
      ],
      deliverables: [
        { name: 'CASE-0142 answer.docx', kind: 'docx', size: 18874, hash: 'abc', state: 'ready' },
      ],
    };
    const { getByRole, getByText } = page(withMore);
    await fireEvent.click(getByRole('tab', { name: /^Observations/ }));
    const ratio = getByRole('row', { name: /^Ratio/ });
    expect(ratio.textContent).toContain('R2');
    expect(ratio.textContent).toContain('Pass');
    expect(getByRole('link', { name: '82.5 %' }).getAttribute('href')).toBe(
      '/evidence/ev%201?box=2',
    );
    expect(getByRole('row', { name: /^Batch/ }).textContent).toContain('No rule');
    await fireEvent.click(getByRole('tab', { name: /^Deliverables/ }));
    expect(getByText('CASE-0142 answer.docx')).toBeTruthy();
  });

  it('says when a case has no evidence yet', () => {
    const { getByText } = page({ ...found, timeline: [], evidence: [], runs: [] });
    expect(getByText('No evidence yet')).toBeTruthy();
  });
});
