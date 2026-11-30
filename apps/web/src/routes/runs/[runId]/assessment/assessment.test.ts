import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { Assessment } from '$lib/data';
import Page from './+page.svelte';

const run = {
  id: 'run-1',
  chatId: 'c-1',
  question: 'Is R1 within its limits?',
  events: [],
  finished: true,
};
const assessment: Assessment = {
  runId: 'run-1',
  pack: { name: 'Core', version: '1.0.0', hash: '3f9a21c07be4d8152c6a0d9e4b7f13a8' },
  verdicts: [
    {
      rule: 'R1',
      type: 'band',
      parameter: 'Ratio',
      value: '82.5',
      unit: '%',
      observation: { evidenceId: 'ev-1', index: 2 },
      limits: '80 to 90 %',
      verdict: 'PASS',
      clause: '1.1',
      disposition: 'ACCEPT',
      definition: ['Below 80 %: FAIL, clause 1.2', '80 to 90 %: PASS, clause 1.1'],
    },
    {
      rule: 'R5',
      type: 'presence',
      parameter: 'Signature',
      verdict: 'NO DATA',
      clause: '5.1',
      definition: ['Not read: NO DATA'],
    },
  ],
};
const page = (found?: Assessment) =>
  render(Page, {
    props: {
      data: { run, assessment: found, user: undefined, chats: [] },
      params: { runId: 'run-1' },
    },
  });

describe('the assessment', () => {
  it('shows each verdict with its value, limits, clause and pack, the value linking to its box', () => {
    const { getByRole, getByText } = page(assessment);
    const row = getByRole('row', { name: /^R1 Ratio/ });
    expect(row.textContent).toContain('80 to 90 %');
    expect(row.textContent).toContain('Pass');
    expect(row.textContent).toContain('1.1');
    expect(row.textContent).toContain('ACCEPT');
    expect(getByRole('link', { name: '82.5 %' }).getAttribute('href')).toBe('/evidence/ev-1?box=2');
    expect(getByRole('row', { name: /^R5 Signature/ }).textContent).toContain('Not read');
    expect(getByText(/Core@1\.0\.0/)).toBeTruthy();
  });

  it('expands a row to show its rule as written', async () => {
    const { getByRole, getByText, queryByText } = page(assessment);
    const toggle = getByRole('button', { name: 'Rule R1 as written' });
    expect(queryByText('Below 80 %: FAIL, clause 1.2')).toBeNull();
    await fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(getByText('Below 80 %: FAIL, clause 1.2')).toBeTruthy();
  });

  it('encodes odd ids in its links, so each opens what it names', () => {
    const [ratio] = assessment.verdicts;
    const odd = {
      ...assessment,
      verdicts: [{ ...ratio, observation: { evidenceId: '(draft) #1', index: 2 } }],
    };
    const { getByRole } = render(Page, {
      props: {
        data: { run: { ...run, id: 'run [y]?' }, assessment: odd, user: undefined, chats: [] },
        params: { runId: 'run [y]?' },
      },
    });
    expect(getByRole('link', { name: 'Back to the run' }).getAttribute('href')).toBe(
      '/runs/run%20%5By%5D%3F',
    );
    expect(getByRole('link', { name: '82.5 %' }).getAttribute('href')).toBe(
      '/evidence/(draft)%20%231?box=2',
    );
  });

  it('shows each calculation step by step with units, and the authority result', () => {
    const full: Assessment = {
      ...assessment,
      calculations: [
        {
          name: 'Duration in minutes',
          inputs: [{ name: 'Duration', value: '42', unit: 's' }],
          steps: ['minutes = duration ÷ 60 s/min', 'minutes = 0.7 min'],
          output: { value: '0.7', unit: 'min' },
          workbook: 'CASE-1 calculations.xlsx',
        },
      ],
      authority: {
        rule: 'R6',
        parameter: 'Batch size',
        value: '1,200',
        unit: 'units',
        row: 'Up to 10,000 units: Approver',
        clause: '6.2',
        role: 'Approver',
      },
    };
    const { getByRole } = page(full);
    const calculation = getByRole('region', { name: 'Duration in minutes' });
    for (const part of [
      'Duration',
      '42 s',
      'minutes = duration ÷ 60 s/min',
      '0.7 min',
      'CASE-1 calculations.xlsx',
    ])
      expect(calculation.textContent).toContain(part);
    const authority = getByRole('region', { name: 'Authority result' });
    for (const part of [
      'Batch size',
      '1,200 units',
      'Up to 10,000 units: Approver',
      '6.2',
      'Approver',
    ])
      expect(authority.textContent).toContain(part);
  });

  it('says when no rules applied to the run, and links back to it', () => {
    const { getByText, getByRole, queryByRole } = page(undefined);
    expect(getByText('No rules applied to this run.')).toBeTruthy();
    expect(getByRole('link', { name: 'Back to the run' }).getAttribute('href')).toBe('/runs/run-1');
    expect(queryByRole('table')).toBeNull();
  });
});
