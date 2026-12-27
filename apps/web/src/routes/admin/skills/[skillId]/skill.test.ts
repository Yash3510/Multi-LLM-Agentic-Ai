import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type SkillDetail } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import { formatHashFull } from '$lib/ui/format';
import Page from './+page.svelte';

const fake = createFakeSource({ pace: 0 });
const detail = async (id = 'reference-lookup'): Promise<SkillDetail> => {
  const found = await fake.getInstalledSkill(id);
  if (!found) throw new Error(`The fake has no skill ${id}.`);
  return found;
};
const page = (found: Promise<SkillDetail | undefined>, skillId = 'reference-lookup') => {
  vi.spyOn(data, 'getInstalledSkill').mockReturnValue(found);
  return render(Page, { props: { data: { user: undefined, chats: [] }, params: { skillId } } });
};

// A fact's value beside its label, its text as a reader sees it.
const fact = (label: string) =>
  screen
    .getByText(label, { selector: 'dt' })
    .nextElementSibling?.textContent?.replace(/\s+/g, ' ')
    .trim();

describe("a skill's page", () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows where it came from, how far its approval is, what it may do and what the scan flagged', async () => {
    const { findByRole, getByRole } = page(detail());
    expect(await findByRole('heading', { level: 1, name: 'reference-lookup' })).toBeTruthy();
    const facts = {
      Source: 'Third-party, installed by Asha Rao 2 days ago',
      Status: 'Draft · needs two approvers',
      'Approved for': '—',
      'Approved by': '—',
      'What it may do': 'Runs a script · Reaches data.example.org',
    };
    for (const [label, value] of Object.entries(facts)) expect(fact(label)).toBe(value);
    const scan = getByRole('region', { name: 'What the scan found' });
    expect(within(scan).getAllByRole('listitem')).toHaveLength(2);
    expect(scan.textContent).toContain('Flagged');
    expect(scan.textContent).toContain('scripts/lookup.py');
    expect(scan.textContent).toContain('Reaches data.example.org over the network.');
  });

  it('shows a finding as written, as it may quote the skill', async () => {
    const quoted = { level: 'flag' as const, file: 'SKILL.md', text: 'It says “do\u202E it”.' };
    const { findByRole } = page(Promise.resolve({ ...(await detail()), findings: [quoted] }));
    const scan = await findByRole('region', { name: 'What the scan found' });
    expect(scan.textContent).toContain('It says “do{U+202E} it”.');
  });

  it('shows its instructions as text with their front matter, or the file as written', async () => {
    const found = await detail();
    const instructions = `${found.instructions}\n<img src="https://outside.example/a.png">\n`;
    const { container, findByRole, getByRole } = page(Promise.resolve({ ...found, instructions }));
    const panel = await findByRole('tabpanel', { name: 'Instructions' });
    expect(within(panel).getByRole('heading', { name: 'Look up reference data' })).toBeTruthy();
    expect(panel.querySelector('pre')?.textContent).toContain('network: data.example.org');
    expect(container.querySelector('img')).toBeNull();
    await fireEvent.click(getByRole('radio', { name: 'As written' }));
    expect(panel.querySelector('pre')?.textContent).toBe(instructions);
  });

  it('opens each of its files, and lists its tests, versions and ledger entries', async () => {
    const found = await detail();
    const { findByRole, getByRole } = page(
      Promise.resolve({
        ...found,
        tests: [
          ...found.tests,
          { name: 'Refuses an unknown name', passed: false },
          { name: 'tests/gaps.md' },
        ],
        ledger: [
          { seq: 1043, type: 'skill.approve', at: new Date().toISOString(), actor: 'Asha Rao' },
        ],
      }),
    );
    const open = async (name: string) => {
      await fireEvent.click(await findByRole('tab', { name: new RegExp(`^${name}`) }));
      return getByRole('tabpanel', { name: new RegExp(`^${name}`) });
    };
    const files = within(await open('Files'));
    await fireEvent.click(files.getByRole('button', { name: /^scripts\/lookup\.py/ }));
    const script = files.getByRole('button', { name: /^scripts\/lookup\.py/, expanded: true });
    expect(script.parentElement?.textContent).toContain('print(sys.argv[1])');
    const tests = await open('Tests');
    expect(within(tests).getByRole('row', { name: /^Finds a value by its name/ })).toBeTruthy();
    expect(
      within(tests).getByRole('row', { name: /^Refuses an unknown name/ }).textContent,
    ).toContain('Failed');
    expect(within(tests).getByRole('row', { name: /^tests\/gaps\.md/ }).textContent).toContain(
      'Not run',
    );
    expect((await open('Versions')).textContent).toContain(formatHashFull(found.versions[0].hash));
    const entry = within(await open('Ledger')).getByRole('link', { name: '1043' });
    expect(entry.getAttribute('href')).toBe('/ledger?at=1043');
  });

  it('says when nothing was flagged, and shows a disabled skill with whom it was approved for', async () => {
    const { findByText } = page(detail('weekly-summary'), 'weekly-summary');
    expect(await findByText('The scan flagged nothing.')).toBeTruthy();
    expect(fact('Status')).toBe('Disabled');
    expect(fact('Approved for')).toBe('The organisation');
    expect(fact('Approved by')).toBe('4CE Administrator');
  });

  it('shows skeleton rows while it loads, then no such skill or the refusal', async () => {
    const loading = page(new Promise(() => {}));
    expect(loading.container.querySelector('[aria-busy="true"]')).not.toBeNull();
    loading.unmount();
    const missing = page(Promise.resolve(undefined));
    expect(await missing.findByText('Skill not found')).toBeTruthy();
    missing.unmount();
    const refused = page(Promise.reject(new Error('The skills service is not reachable.')));
    expect((await refused.findByRole('alert')).textContent).toBe(
      'The skills service is not reachable.',
    );
  });
});
