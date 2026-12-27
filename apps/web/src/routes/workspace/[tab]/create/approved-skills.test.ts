// The skills the new-model page offers (WP-SK-05, part 9): the approved ones. A draft is only its
// installer's to use, and disabling a skill takes it out of every picker at once.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { load } from './+page';

afterEach(() => vi.restoreAllMocks());

describe("the new-model page's skills", () => {
  it('are the approved ones, without the draft and the disabled one', async () => {
    vi.spyOn(data, 'listBaseModels').mockResolvedValue([]);
    vi.spyOn(data, 'listCollections').mockResolvedValue({ collections: [], mayCreate: true });
    const event = { params: { tab: 'models' }, fetch: vi.fn() };
    const loaded = await load(event as unknown as Parameters<typeof load>[0]);
    expect(loaded).toMatchObject({
      editor: { skills: [{ name: 'cite-sources' }, { name: 'summarise-document' }] },
    });
  });
});
