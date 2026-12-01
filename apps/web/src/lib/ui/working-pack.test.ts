import { afterEach, describe, expect, it, vi } from 'vitest';
import { invalidateAll } from '$app/navigation';
import { data } from '$lib/data';
import { chooseWorkingPack, loadWorkingPack, working } from './working-pack.svelte';

vi.mock('$app/navigation', () => ({ invalidateAll: vi.fn() }));

describe('the working pack', () => {
  afterEach(() => vi.restoreAllMocks());

  it('loads the working pack and the active ones', async () => {
    await loadWorkingPack();
    expect(working.pack?.id).toBe('core');
    expect(working.active.map((one) => one.id)).toEqual(['core']);
  });

  it("reloads the pages' data before it swaps the words, and keeps the pack when a switch fails", async () => {
    await data.setPackActive('batch-checks', true);
    await loadWorkingPack();
    const atReload: (string | undefined)[] = [];
    vi.mocked(invalidateAll).mockImplementation(async () => {
      atReload.push(working.pack?.id);
    });
    await chooseWorkingPack('batch-checks');
    expect(atReload).toEqual(['core']);
    expect(working.pack?.vocabulary.subject.many).toBe('Batches');
    vi.spyOn(data, 'setWorkingPack').mockRejectedValueOnce(new Error('The pack could not load.'));
    await expect(chooseWorkingPack('core')).rejects.toThrow('could not load');
    expect(working.pack?.id).toBe('batch-checks');
  });
});
