import { render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import { createFakeSource } from '$lib/data/fake';
import type { SkillList } from '$lib/data';
import Page from './+page.svelte';

const show = (skills: Promise<SkillList>) =>
  render(Page, { props: { data: { user: undefined, chats: [], skills }, params: {} } });

describe('the Skills page', () => {
  it('lists each skill with its source, version, status, whom it is approved for and what it may do', async () => {
    const { findByRole, getAllByRole } = show(createFakeSource({ pace: 0 }).listInstalledSkills());
    await findByRole('table');
    const rows = getAllByRole('row').map((row) =>
      [...row.querySelectorAll('th, td')].map((cell) => cell.textContent?.trim()),
    );
    expect(rows).toEqual([
      ['Skill', 'Source', 'Version', 'Status', 'Approved for', 'What it may do'],
      ['Cite sources', 'Built-in', '1.0.0', 'Approved', 'The organisation', 'Instructions only'],
      [
        'Summarise a document',
        'Built-in',
        '1.0.0',
        'Approved',
        'The organisation',
        'Instructions only',
      ],
      [
        'Look up reference data',
        'Third-party',
        '0.3.0',
        'Draft · needs two approvers',
        '—',
        'Runs a script · Reaches data.example.org',
      ],
      [
        'Weekly summary',
        'Organisation',
        '1.1.0',
        'Disabled',
        'The organisation',
        'Needs Core (tier 1)',
      ],
    ]);
  });

  it('shows skeleton rows while the list loads, then the refusal when it does not load', async () => {
    const loading = show(new Promise(() => {}));
    expect(loading.container.querySelector('[aria-busy="true"]')).not.toBeNull();
    loading.unmount();
    const refused = show(Promise.reject(new Error('The skills service is not reachable.')));
    expect((await refused.findByRole('alert')).textContent).toContain(
      'The skills service is not reachable.',
    );
  });

  it('says when only the built-in skills are installed', async () => {
    const list = await createFakeSource({ pace: 0 }).listInstalledSkills();
    const { findByText } = show(
      Promise.resolve({ ...list, skills: list.skills.filter((one) => one.source === 'built-in') }),
    );
    expect(await findByText('Only the built-in skills are installed')).toBeTruthy();
  });
});
