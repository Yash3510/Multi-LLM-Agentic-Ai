// Admin, Evaluations counts without waiting for the base models, and says once why the list was
// refused, though the page and its leaderboard both ask for it.
import { render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data as source } from '$lib/data';
import { dismiss, toasts } from '$lib/ui/toast.svelte';
import Page from './[tab]/+page.svelte';

const page = (tab: 'leaderboard' | 'feedback') =>
  render(Page, { props: { data: { tab, user: undefined, chats: [] }, params: { tab } } });
const rated = () =>
  vi
    .spyOn(source, 'leaderboard')
    .mockResolvedValue([{ modelId: 'm-1', rating: 1016, won: 1, lost: 0, tags: [] }]);

afterEach(() => {
  vi.restoreAllMocks();
  for (const one of [...toasts.list]) dismiss(one.id);
});

describe('the Evaluations counts', () => {
  it('counts the rated models while the list is on its way', async () => {
    vi.spyOn(source, 'listBaseModels').mockReturnValue(new Promise<never>(() => {}));
    rated();
    const view = page('feedback');
    const tab = await view.findByRole('link', { name: /Leaderboard/ });
    await waitFor(() => expect(tab.textContent).toContain('1'));
  });

  it('shows a refused list once', async () => {
    const listing = vi
      .spyOn(source, 'listBaseModels')
      .mockRejectedValue(new Error('Sign in again.'));
    rated();
    const view = page('leaderboard');
    expect(await view.findByText('m-1')).toBeTruthy();
    await waitFor(() => expect(listing).toHaveBeenCalledTimes(2));
    expect(toasts.list.map((one) => one.message)).toEqual(['Sign in again.']);
  });
});
