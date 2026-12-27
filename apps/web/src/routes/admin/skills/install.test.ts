import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import Page from './+page.svelte';

// The page over a fake of its own, its install dialog open.
const open = async ({ pace = 0 } = {}) => {
  const fake = createFakeSource({ pace });
  vi.spyOn(data, 'listInstalledSkills').mockImplementation(fake.listInstalledSkills);
  const installing = vi.spyOn(data, 'installSkill').mockImplementation(fake.installSkill);
  const skills = fake.listInstalledSkills();
  render(Page, { props: { data: { user: undefined, chats: [], skills }, params: {} } });
  await fireEvent.click(await screen.findByRole('button', { name: 'Install a skill' }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Install a skill' }));
  const choose = (files: File[], from = "The skill's folder") =>
    fireEvent.change(dialog.getByLabelText(from), { target: { files } });
  // Each step as a reader sees it: its name, then what came of it.
  const steps = () =>
    [...dialog.getByRole('list', { name: 'Steps' }).children].map((step) =>
      step.textContent?.replace(/\s+/g, ' ').trim(),
    );
  return { fake, installing, dialog, choose, steps };
};
// A skill's folder, as the browser hands it over once it's chosen.
const folder = (more: Record<string, string> = {}) =>
  Object.entries({
    'SKILL.md':
      '---\nname: compare-bids\ndescription: A table of bids.\nversion: 1.0.0\nlicense: MIT\ntools: sheets.read\n---\n\nCompare each bid.\n',
    ...more,
  }).map(([path, text]) => {
    const file = new File([text], path);
    Object.defineProperty(file, 'webkitRelativePath', { value: `compare-bids/${path}` });
    return file;
  });

describe('installing a skill', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows each step with its result, then the draft, which joins the list', async () => {
    const { fake, dialog, choose, steps } = await open();
    await choose(folder({ 'scripts/table.py': 'print(1)\n' }));
    const link = await dialog.findByRole('link', { name: 'Open compare-bids' });
    expect(link.getAttribute('href')).toBe('/admin/skills/compare-bids');
    const { seq } = (await fake.listLedger()).entries.at(-1) ?? {};
    expect(steps()).toEqual([
      'Validate compare-bids 1.0.0, 2 files',
      'Scan 1 flagged, for its approver to weigh',
      'Permissions Uses the tool sheets.read · Runs a script',
      'Dependencies No packages to install',
      `Draft Installed as a draft: ledger entry ${seq} (skill.install). Only you can use it until it's approved. Open compare-bids`,
    ]);
    await fireEvent.click(dialog.getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    const row = await screen.findByRole('row', { name: /^compare-bids/ });
    expect(row.textContent).toContain('Draft · needs two approvers');
  });

  it('says at the step under way why it was refused, and takes another choice', async () => {
    const { fake, dialog, choose, steps } = await open();
    await choose(folder({ 'requirements.txt': 'openpyxl==3.1.5\n' }));
    const refusal =
      "requirements.txt names packages the skill doesn't bring with it. Nothing was installed.";
    expect((await dialog.findByRole('alert')).textContent).toBe(refusal);
    expect(steps()).toEqual([
      'Validate compare-bids 1.0.0, 2 files',
      'Scan Nothing flagged',
      'Permissions Uses the tool sheets.read',
      `Dependencies ${refusal}`,
      'Draft',
    ]);
    expect(await fake.getInstalledSkill('compare-bids')).toBeUndefined();
    await choose(folder());
    expect(await dialog.findByRole('link', { name: 'Open compare-bids' })).toBeTruthy();
    expect(dialog.queryByRole('alert')).toBeNull();
  });

  it('takes a zip too, and shows a refusal as written, as it may quote the skill', async () => {
    const { dialog, choose } = await open();
    await choose([new File(['not a zip'], 'compare-bids.zip')], 'A zip of the skill');
    expect((await dialog.findByRole('alert')).textContent).toBe(
      "The zip couldn't be read. Nothing was installed.",
    );
    await choose(folder({ 'notes\u200B.md': 'Read me.' }));
    await vi.waitFor(() =>
      expect(dialog.getByRole('alert').textContent).toBe(
        "notes{U+200B}.md isn't a path inside the skill. Nothing was installed.",
      ),
    );
  });

  it('works on one step at a time, and keeps nothing if it is left before the last', async () => {
    const { fake, installing, dialog, choose, steps } = await open({ pace: 0.2 });
    await choose(folder());
    expect(steps()).toEqual(['Validate', 'Scan', 'Permissions', 'Dependencies', 'Draft']);
    const list = dialog.getByRole('list', { name: 'Steps' });
    const current = () =>
      [...list.querySelectorAll('[aria-current="step"]')].map((step) => step.textContent?.trim());
    expect(current()).toEqual(['Validate']);
    // A second choice waits for the first to end.
    expect(dialog.getByRole('button', { name: 'Choose a zip' }).hasAttribute('disabled')).toBe(
      true,
    );
    await vi.waitFor(() => expect(current()).toEqual(['Scan']));
    await fireEvent.click(dialog.getByRole('button', { name: 'Close' }));
    expect(installing.mock.calls[0]?.[1]?.aborted).toBe(true);
    expect(await fake.getInstalledSkill('compare-bids')).toBeUndefined();
  });
});
