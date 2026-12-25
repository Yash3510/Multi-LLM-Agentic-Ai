// Where the root load sends each person (web-screens.md, /waiting).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type User } from '$lib/data';
import { load } from './+layout';

const ada: User = { id: 'u-ada', name: 'Ada Lovelace', email: 'ada@example.com', role: 'admin' };
const waiting: User = { ...ada, role: 'pending' };

const open = (id: string, user: User | undefined) => {
  vi.spyOn(data, 'currentUser').mockResolvedValue(user);
  return load({ route: { id }, fetch } as unknown as Parameters<typeof load>[0]);
};

afterEach(() => vi.restoreAllMocks());

describe('the root load', () => {
  it('sends a waiting account to the waiting page, asking for none of its chats', async () => {
    const chats = vi.spyOn(data, 'listChats');
    await expect(open('/ledger', waiting)).rejects.toMatchObject({ location: '/waiting' });
    await expect(open('/waiting', waiting)).resolves.toEqual({ user: waiting, chats: [] });
    // The open pages stay open to it.
    await expect(open('/error', waiting)).resolves.toEqual({ user: waiting, chats: [] });
    expect(chats).not.toHaveBeenCalled();
  });

  it('keeps everyone else off the waiting page', async () => {
    await expect(open('/waiting', ada)).rejects.toMatchObject({ location: '/' });
    await expect(open('/waiting', undefined)).rejects.toMatchObject({ location: '/auth' });
  });
});
