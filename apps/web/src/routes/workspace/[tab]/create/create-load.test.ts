// The new-model page opens without the base models: a model server still loading its model can
// keep the list waiting for minutes (api.md, the model list).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { load } from './+page';

afterEach(() => vi.restoreAllMocks());

describe('the new-model page load', () => {
  it('does not wait for the base models', async () => {
    vi.spyOn(data, 'listBaseModels').mockReturnValue(new Promise<never>(() => {}));
    // The Knowledge picker's collections are waited for; a test build would ask a server for them.
    const collections = vi
      .spyOn(data, 'listCollections')
      .mockResolvedValue({ collections: [], mayCreate: true });
    const event = { params: { tab: 'models' }, fetch: vi.fn() };
    const loaded = await load(event as unknown as Parameters<typeof load>[0]);
    expect(loaded).toMatchObject({ tab: 'models' });
    // With the load's own fetch, or SvelteKit warns that window.fetch was used in a load.
    expect(collections).toHaveBeenCalledWith(event.fetch);
  });
});
