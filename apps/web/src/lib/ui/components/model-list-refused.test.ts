// A model list the server refuses (signed out, waiting for approval, unreachable) shows its message
// on the screens that offer base models, and the rest of each screen still loads (ADR-0046, point 4).
import { render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Feedback } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import { dismiss, toasts } from '$lib/ui/toast.svelte';
import AdminModels from './AdminModels.svelte';
import AdminSettings from './AdminSettings.svelte';
import AutomationEditor from './AutomationEditor.svelte';
import Leaderboard from './Leaderboard.svelte';
import PlaygroundChat from './PlaygroundChat.svelte';
import SettingsUsage from './SettingsUsage.svelte';

const REFUSAL = 'Sign in again.';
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
const refused = () => ({
  ...createFakeSource({ pace: 0, feedback: [rated] }),
  listBaseModels: vi.fn().mockRejectedValue(new Error(REFUSAL)),
});
const shown = () => toasts.list.map(({ message, kind }) => ({ message, kind }));
const said = () => waitFor(() => expect(shown()).toEqual([{ message: REFUSAL, kind: 'error' }]));

afterEach(() => {
  for (const one of [...toasts.list]) dismiss(one.id);
});

describe('a refused model list', () => {
  it('shows on Admin, Models, which still reads its stored settings', async () => {
    const source = refused();
    const read = vi.spyOn(source, 'getAdminSettings');
    const view = render(AdminModels, { props: { source } });
    await said();
    await waitFor(() => expect(read).toHaveBeenCalledWith('models'));
    expect(view.getByText('No models found')).toBeTruthy();
  });

  it('shows on the leaderboard, which keeps its rated models by their IDs', async () => {
    const view = render(Leaderboard, { props: { source: refused() } });
    await said();
    expect(await view.findByText('4ce-tony')).toBeTruthy();
    expect(view.getByText('qwen/qwen3-1.7b')).toBeTruthy();
  });

  it('shows on the usage page, beside the figures', async () => {
    const view = render(SettingsUsage, { props: { source: refused() } });
    await said();
    expect(view.getByText('Token activity')).toBeTruthy();
  });

  it('shows in the playground', async () => {
    render(PlaygroundChat, { props: { source: refused() } });
    await said();
  });

  it('shows in the automation editor, which then picks no model', async () => {
    const view = render(AutomationEditor, { props: { source: refused(), onsaved: vi.fn() } });
    await said();
    expect((view.getByLabelText('Model') as HTMLSelectElement).value).toBe('');
  });

  it('shows in the admin settings', async () => {
    render(AdminSettings, { props: { source: refused(), panel: 'interface' } });
    await said();
  });
});
