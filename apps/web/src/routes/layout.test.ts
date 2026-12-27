// Where the root load sends each person (web-screens.md, /waiting).
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type User } from '$lib/data';
import { load } from './+layout';

const ada: User = { id: 'u-ada', name: 'Ada Lovelace', email: 'ada@example.com', role: 'admin' };
const waiting: User = { ...ada, role: 'pending' };

const open = (id: string, user: User | undefined, address = id) => {
  vi.spyOn(data, 'currentUser').mockResolvedValue(user);
  const url = new URL(address, 'http://localhost');
  const untrack = <T>(read: () => T) => read();
  return load({ route: { id }, url, untrack, fetch } as unknown as Parameters<typeof load>[0]);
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

  it('sends a signed-out visitor to sign in, keeping the address to come back to', async () => {
    await expect(open('/ledger', undefined, '/ledger?at=3')).rejects.toMatchObject({
      location: '/auth?return=%2Fledger%3Fat%3D3',
    });
    // Signing in leads home anyway.
    await expect(open('/', undefined)).rejects.toMatchObject({ location: '/auth' });
  });
});
