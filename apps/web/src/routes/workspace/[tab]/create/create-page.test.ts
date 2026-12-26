// The new-model page asks for the base models itself and hands them to the editor's picker; a list
// the server refuses shows its message and leaves the picker empty.
import { fireEvent, render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data as source } from '$lib/data';
import { dismiss, toasts } from '$lib/ui/toast.svelte';
import Page from './+page.svelte';

const open = async () => {
  const data = {
    tab: 'models' as const,
    editor: { knowledge: [], tools: [], skills: [] },
    user: undefined,
    chats: [],
    counts: { models: 0, prompts: 0, skills: 0, tools: 0 },
  };
  const view = render(Page, { props: { data, params: { tab: 'models' } } });
  await fireEvent.click(view.getByRole('button', { name: /Select a base model/ }));
  return view;
};

afterEach(() => {
  vi.restoreAllMocks();
  for (const one of [...toasts.list]) dismiss(one.id);
});

describe("the new-model page's base models", () => {
  it('offers the listed models', async () => {
    vi.spyOn(source, 'listBaseModels').mockResolvedValue([{ id: 'chat-model', name: 'Chat' }]);
    const view = await open();
    expect(await view.findByRole('option', { name: /Chat/ })).toBeTruthy();
  });

  it('shows why the list was refused, and offers none', async () => {
    vi.spyOn(source, 'listBaseModels').mockRejectedValue(new Error('Sign in again.'));
    const view = await open();
    await waitFor(() =>
      expect(toasts.list.map(({ message, kind }) => ({ message, kind }))).toEqual([
        { message: 'Sign in again.', kind: 'error' },
      ]),
    );
    expect(await view.findByText('No results found')).toBeTruthy();
  });
});
