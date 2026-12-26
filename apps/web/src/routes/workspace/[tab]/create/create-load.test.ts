// The new-model page opens without the base models: a model server still loading its model can
// keep the list waiting for minutes (api.md, the model list).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { load } from './+page';

afterEach(() => vi.restoreAllMocks());

describe('the new-model page load', () => {
  it('does not wait for the base models', async () => {
    const list = new Promise<never>(() => {});
    vi.spyOn(data, 'listBaseModels').mockReturnValue(list);
    const loaded = await load({ params: { tab: 'models' } } as unknown as Parameters<
      typeof load
    >[0]);
    expect(loaded).toMatchObject({ tab: 'models' });
    expect(loaded && 'editor' in loaded && loaded.editor.baseModels).toBe(list);
  });
});
