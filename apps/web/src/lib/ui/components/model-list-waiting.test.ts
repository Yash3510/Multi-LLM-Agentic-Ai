// The screens don't wait for the base models: a model server still loading its model can keep the
// list for minutes (api.md, the model list).
import { render, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import type { Feedback, WorkspaceItem } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import AdminModels from './AdminModels.svelte';
import Leaderboard from './Leaderboard.svelte';

const rated: Feedback = {
  id: 'f1',
  userId: 'u-asha',
  userName: 'Asha Rao',
  modelId: '4ce-tony',
  siblings: ['qwen/qwen3-1.7b'],
  result: 1,
  tags: [],
  prompt: 'What changed?',
  response: 'The torque spec.',
  created: new Date(),
  updated: new Date(),
};

/** A leaderboard whose model list arrives when the test says. */
const open = (feedback: Feedback[]) => {
  let arrive: (models: WorkspaceItem[]) => void = () => {};
  const listing = new Promise<WorkspaceItem[]>((resolve) => (arrive = resolve));
  const source = { ...createFakeSource({ pace: 0, feedback }), listBaseModels: () => listing };
  const oncount = vi.fn();
  return { arrive, oncount, ...render(Leaderboard, { props: { source, oncount } }) };
};

describe('the leaderboard while the model list is on its way', () => {
  it('shows the rated models by their IDs, then names them and lists the rest', async () => {
    const view = open([rated]);
    expect(await view.findByText('4ce-tony')).toBeTruthy();
    expect(view.oncount).toHaveBeenLastCalledWith(2);
    view.arrive([
      { id: '4ce-tony', name: 'Tony' },
      { id: 'unrated', name: 'Unrated' },
    ]);
    expect(await view.findByText('Tony')).toBeTruthy();
    expect(view.getByText('Unrated')).toBeTruthy();
    expect(view.oncount).toHaveBeenLastCalledWith(3);
  });

  it('says it is loading, not that there are none, when nothing is rated yet', async () => {
    const view = open([]);
    expect(await view.findByText('Loading…')).toBeTruthy();
    expect(view.queryByText('No models found')).toBeNull();
    expect(view.oncount).not.toHaveBeenCalled();
    view.arrive([]);
    await waitFor(() => expect(view.getByText('No models found')).toBeTruthy());
    expect(view.queryByText('Loading…')).toBeNull();
  });
});

describe('Admin, Models while the model list is on its way', () => {
  it('reads its stored settings', async () => {
    const source = createFakeSource({ pace: 0 });
    source.listBaseModels = () => new Promise<never>(() => {});
    const read = vi.spyOn(source, 'getAdminSettings');
    render(AdminModels, { props: { source } });
    await waitFor(() => expect(read).toHaveBeenCalledWith('models'));
  });
});
