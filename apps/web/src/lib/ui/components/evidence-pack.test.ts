import { fireEvent, render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { DataSource } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import EvidencePackDialog from './EvidencePackDialog.svelte';

const dialog = (source: DataSource) =>
  render(EvidencePackDialog, { props: { source, runId: 'run-0142', open: true } });

describe('the evidence-pack dialog', () => {
  it('lists what the pack holds, then exports it to a file card with its ledger entry', async () => {
    const { findByText, getByRole, getByText } = dialog(createFakeSource({ pace: 0 }));
    expect(await findByText('CASE-0142 answer.docx')).toBeTruthy();
    for (const part of ['Ledger slice', 'Rule pack', 'Models', 'Verification report', 'Verifier'])
      expect(getByText(part)).toBeTruthy();
    expect(getByText('Entries 1041 to 1042')).toBeTruthy();
    expect(getByText('Internal')).toBeTruthy();
    await fireEvent.click(getByRole('button', { name: 'Export' }));
    expect(await findByText('run-0142 evidence pack.zip')).toBeTruthy();
    expect(getByText('Ledger entry 1043 (export).')).toBeTruthy();
    expect(getByRole('button', { name: 'Export' }).hasAttribute('disabled')).toBe(true);
  });

  it('names the policy and why when the export is denied, with Export disabled', async () => {
    const source = createFakeSource({ pace: 0 });
    const pack = await source.getEvidencePack('run-0142');
    if (!pack) throw new Error('The stored run has no evidence pack.');
    const denied: DataSource = {
      ...source,
      getEvidencePack: async () => ({
        ...pack,
        policy: { allowed: false, policy: 'Released work only', reason: 'Not released.' },
      }),
    };
    const { findByRole, getByRole } = dialog(denied);
    expect((await findByRole('alert')).textContent).toBe(
      'Denied by the policy Released work only: Not released.',
    );
    expect(getByRole('button', { name: 'Export' }).hasAttribute('disabled')).toBe(true);
  });
});
