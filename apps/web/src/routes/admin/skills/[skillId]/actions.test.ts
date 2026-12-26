import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type DataSource } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import Page from './+page.svelte';

// The page over a fake of its own, for one skill. Asha starts as an Admin only.
const open = async (skillId: string, { approver = true } = {}) => {
  const fake = createFakeSource({ pace: 0 });
  const [asha] = await fake.listAccess();
  if (approver) await fake.setAccessRoles(asha.id, ['admin', 'skill-approver']);
  vi.spyOn(data, 'getInstalledSkill').mockImplementation(fake.getInstalledSkill);
  vi.spyOn(data, 'approveSkill').mockImplementation(fake.approveSkill);
  vi.spyOn(data, 'disableSkill').mockImplementation(fake.disableSkill);
  vi.spyOn(data, 'uninstallSkill').mockImplementation(fake.uninstallSkill);
  vi.spyOn(data, 'listGroups').mockImplementation(fake.listGroups);
  const { unmount } = render(Page, {
    props: { data: { user: undefined, chats: [] }, params: { skillId } },
  });
  await screen.findByRole('tablist');
  return { fake, unmount };
};
const press = async (name: string) => fireEvent.click(await screen.findByRole('button', { name }));
const offered = (name: string) => screen.queryByRole('button', { name }) !== null;
const lastEntry = async (fake: DataSource) => (await fake.listLedger()).entries.at(-1);
const newGroup = (fake: DataSource, name: string) =>
  fake.createGroup({ name, description: '', share: 'members', permissions: {} });

describe("a skill's actions", () => {
  afterEach(() => vi.restoreAllMocks());

  it('approves for the organisation once that is chosen, and names the ledger entry', async () => {
    const { fake } = await open('weekly-summary');
    await press('Approve');
    const dialog = within(
      await screen.findByRole('dialog', { name: 'Approve Weekly summary 1.1.0' }),
    );
    // Nobody is chosen beforehand, so nothing is approved for more people than meant.
    await fireEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    expect((await dialog.findByRole('alert')).textContent).toBe(
      'Choose the organisation or at least one group.',
    );
    await fireEvent.click(dialog.getByRole('radio', { name: 'The whole organisation' }));
    await fireEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    const said = await screen.findByRole('status');
    const entry = await lastEntry(fake);
    expect(entry?.type).toBe('skill.approve');
    expect(said.textContent).toBe(
      `Weekly summary is approved: ledger entry ${entry?.seq} (skill.approve).`,
    );
    expect(offered('Disable')).toBe(true);
    expect(offered('Approve')).toBe(false);
  });

  it('approves for chosen groups', async () => {
    const { fake } = await open('weekly-summary');
    await newGroup(fake, 'Analysts');
    await press('Approve');
    const dialog = within(await screen.findByRole('dialog'));
    const groups = await dialog.findByRole('radio', { name: /^Chosen groups/ });
    await vi.waitFor(() => expect(groups.hasAttribute('disabled')).toBe(false));
    await fireEvent.click(groups);
    await fireEvent.click(await dialog.findByRole('checkbox', { name: 'Analysts' }));
    await fireEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    await screen.findByRole('status');
    expect((await fake.getInstalledSkill('weekly-summary'))?.skill.scope).toEqual(['Analysts']);
  });

  it('asks two people for a skill that runs a script, the second for what the first approved', async () => {
    const { fake, unmount } = await open('reference-lookup');
    await press('Approve');
    let dialog = within(await screen.findByRole('dialog'));
    expect(dialog.getByText(/It needs two approvers/)).toBeTruthy();
    await fireEvent.click(dialog.getByRole('radio', { name: 'The whole organisation' }));
    await fireEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    const { seq } = (await lastEntry(fake)) ?? {};
    expect((await screen.findByRole('status')).textContent).toBe(
      `Your approval is recorded: ledger entry ${seq} (skill.approve). It needs a second approver.`,
    );
    // Asked again, the same person is refused; what the first approver chose comes filled in.
    await press('Approve');
    dialog = within(await screen.findByRole('dialog'));
    expect(dialog.getByText(/Asha Rao approved it first/)).toBeTruthy();
    expect(
      dialog.getByRole('radio', { name: 'The whole organisation' }).getAttribute('aria-checked'),
    ).toBe('true');
    await fireEvent.click(dialog.getByRole('button', { name: 'Approve' }));
    expect((await dialog.findByRole('alert')).textContent).toBe(
      'A second approver must be someone else.',
    );
    unmount();
  });

  it('says that approving needs the role, to an Admin without it', async () => {
    await open('reference-lookup', { approver: false });
    expect(screen.getByText('Approving it needs the Skill Approver role.')).toBeTruthy();
    expect(offered('Approve')).toBe(false);
  });

  it('disables a built-in skill after a question, and never offers to uninstall it', async () => {
    const { fake } = await open('cite-sources');
    expect(offered('Uninstall')).toBe(false);
    await press('Disable');
    const question = within(await screen.findByRole('alertdialog'));
    expect(question.getByText('Disable Cite sources 1.0.0?')).toBeTruthy();
    await fireEvent.click(question.getByRole('button', { name: 'Cancel' }));
    expect((await fake.getInstalledSkill('cite-sources'))?.skill.status).toBe('approved');
    await press('Disable');
    await fireEvent.click(
      within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Disable' }),
    );
    const said = await screen.findByRole('status');
    expect(said.textContent).toBe(
      `Cite sources is disabled: ledger entry ${(await lastEntry(fake))?.seq} (skill.disable).`,
    );
    expect(offered('Approve')).toBe(true);
  });

  it('uninstalls after a question, leaving only the entry and the way back; or says why not', async () => {
    const { fake } = await open('reference-lookup');
    vi.spyOn(data, 'uninstallSkill').mockRejectedValueOnce(new Error('It is in use.'));
    const uninstall = async () => {
      await press('Uninstall');
      const question = within(await screen.findByRole('alertdialog'));
      await fireEvent.click(question.getByRole('button', { name: 'Uninstall' }));
    };
    await uninstall();
    expect((await screen.findByRole('alert')).textContent).toBe('It is in use.');
    await uninstall();
    const said = await screen.findByRole('status');
    expect(said.textContent).toBe(
      `Look up reference data is uninstalled: ledger entry ${(await lastEntry(fake))?.seq} (skill.uninstall).`,
    );
    expect(screen.queryByRole('tablist')).toBeNull();
    expect(screen.getByRole('link', { name: 'Back to Skills' })).toBeTruthy();
  });
});
