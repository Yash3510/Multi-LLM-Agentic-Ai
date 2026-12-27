import { afterEach, describe, expect, it, vi } from 'vitest';
import { createFakeSource } from './fake';
import { chooseSource } from './source';

describe('chooseSource', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('stays on the fake source throughout in a demo build', async () => {
    const fetch = vi.fn<typeof globalThis.fetch>();
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: true, demo: true });
    expect(await source.signIn('asha@example.org', 'x')).toMatchObject({ role: 'admin' });
    expect(fetch).not.toHaveBeenCalled();
  });

  it('signs in through the server in a dev build and keeps the fake data for the rest', async () => {
    const user = { id: 'u-1', email: 'ada@example.com', display_name: 'Ada', roles: [], org: 'x' };
    const body = JSON.stringify({ user, token: 't', expires_at: '2026-11-17T20:00:00Z' });
    const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(body));
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: false, demo: false });
    expect(await source.signIn('ada@example.com', 'x')).toMatchObject({ name: 'Ada' });
    expect((await source.listChats()).length).toBeGreaterThan(0);
    expect(fetch).toHaveBeenCalledOnce();
  });

  it('lists people and their access roles from the server in a dev build', async () => {
    const fetch = vi.fn<typeof globalThis.fetch>(async () => new Response('[]'));
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: false, demo: false });
    expect(await source.listAccess()).toEqual([]);
    // The stand-in people are nobody on this server.
    expect(await source.listUsers()).toEqual([]);
    expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/api/admin/users', '/api/admin/users']);
  });

  it("goes by the person's own access roles in a dev build, the stand-in data's checks too", async () => {
    let roles = ['Skill Approver'];
    const fetch = vi.fn<typeof globalThis.fetch>(async () => {
      const user = { id: 'u-1', email: 'ada@example.com', display_name: 'Ada', roles, org: 'x' };
      return new Response(JSON.stringify(user));
    });
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: false, demo: false });
    expect(await source.myAccessRoles()).toEqual(['skill-approver']);
    const draft = (await source.listInstalledSkills()).find((one) => one.status === 'draft');
    expect((await source.getInstalledSkill(draft?.id ?? ''))?.mayApprove).toBe(true);
    // Taken away on the server, gone from the next check.
    roles = ['Viewer'];
    expect((await source.getInstalledSkill(draft?.id ?? ''))?.mayApprove).toBe(false);
    expect((await source.listInstalledSkills()).every((one) => one.status === 'approved')).toBe(
      true,
    );
    for (const [url] of fetch.mock.calls) expect(url).toBe('/api/auth/session');
  });

  it("reads the sign-up switch from the server in a dev build, over the stand-in's panel", async () => {
    const body = JSON.stringify({ signup: 'off', server_signup: 'approval' });
    const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(body));
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: false, demo: false });
    expect(await source.getAdminSettings('authentication')).toMatchObject({ ENABLE_SIGNUP: false });
    expect(fetch.mock.calls[0][0]).toBe('/api/admin/settings');
  });

  it('lists the base models from the server in a dev build', async () => {
    const models = [{ id: 'chat-model', context_length: null }];
    const body = JSON.stringify({ reachable: true, kind: 'generic', models });
    const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(body));
    vi.stubGlobal('fetch', fetch);
    const source = chooseSource({ production: false, demo: false });
    expect(await source.listBaseModels()).toEqual([{ id: 'chat-model', name: 'chat-model' }]);
    expect(fetch.mock.calls[0][0]).toBe('/api/models');
  });

  it('reads collections from the server in a dev build, and never in a demo build', async () => {
    const body = JSON.stringify({ collections: [], may_create: true });
    const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(body));
    vi.stubGlobal('fetch', fetch);
    const demo = chooseSource({ production: true, demo: true });
    expect((await demo.listCollections()).collections.length).toBeGreaterThan(0);
    expect(fetch).not.toHaveBeenCalled();
    const source = chooseSource({ production: false, demo: false });
    expect(await source.listCollections()).toEqual({ collections: [], mayCreate: true });
    expect(fetch.mock.calls[0][0]).toBe('/api/collections');
  });

  it('refuses to start a production build on the fake source', () => {
    expect(() => chooseSource({ production: true, demo: false })).toThrow(
      /fake data source is for dev and demo builds only/,
    );
  });
});

describe('fake session', () => {
  it('signs in without keeping the password anywhere', async () => {
    const source = createFakeSource({ pace: 0 });
    const secret = 'correct-horse-7781';
    const user = await source.signIn('asha@example.org', secret);
    expect(user).toMatchObject({ email: 'asha@example.org', role: 'admin' });
    expect(JSON.stringify(user)).not.toContain(secret);
    expect(JSON.stringify(await source.currentUser())).not.toContain(secret);
    const stored = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage });
    expect(stored).not.toContain(secret);
  });

  it('signs out, signs up and sets up the first account', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.signIn('asha@example.org', 'x');
    await source.signOut();
    expect(await source.currentUser()).toBeUndefined();
    expect((await source.signUp('Ravi Iyer', 'ravi@example.org', 'y')).name).toBe('Ravi Iyer');
    expect(await source.setupStatus()).toEqual({ firstAccount: false, signUp: false });
    const first = await source.createFirstAccount('Meera', 'meera@example.org', 'z', 'code');
    expect(first.role).toBe('admin');
  });

  it('signs in as the demo person with that email, keeping their id, name and access roles', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setAccessRoles('u-admin', ['admin', 'reviewer']);
    await source.signOut();
    expect(await source.signIn(' Admin@4ce.local', 'x')).toEqual({
      id: 'u-admin',
      name: '4CE Administrator',
      email: 'admin@4ce.local',
      role: 'admin',
    });
    expect((await source.listAccess())[0]).toMatchObject({
      id: 'u-admin',
      roles: ['admin', 'reviewer'],
    });
    // Whoever signed out keeps their account, and signs in again as themselves.
    await source.signOut();
    expect(await source.signIn('asha@example.org', 'y')).toMatchObject({
      id: 'u-asha',
      name: 'Asha Rao',
    });
    expect((await source.listUsers()).map((one) => one.id)).toEqual(['u-asha', 'u-admin']);
  });

  it("makes a new person only for an email it doesn't know, and keeps their account", async () => {
    const source = createFakeSource({ pace: 0 });
    const ravi = await source.signIn('ravi@example.test', 'x');
    expect(ravi).toMatchObject({ name: 'ravi', email: 'ravi@example.test', role: 'admin' });
    await source.signOut();
    expect((await source.signIn('RAVI@example.test', 'y')).id).toBe(ravi.id);
    expect((await source.listUsers()).map((one) => one.name)).toEqual([
      'ravi',
      '4CE Administrator',
      'Asha Rao',
    ]);
  });

  it('refuses to sign in a locked person, as locking them says', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setLocked('u-admin', true);
    await source.signOut();
    await expect(source.signIn('admin@4ce.local', 'x')).rejects.toThrow(
      "This account is locked, so it can't sign in until it's unlocked.",
    );
    expect(await source.currentUser()).toBeUndefined();
    await source.signIn('asha@example.org', 'y');
    await source.setLocked('u-admin', false);
    await source.signOut();
    expect(await source.signIn('admin@4ce.local', 'x')).toMatchObject({ id: 'u-admin' });
  });

  it('refuses to sign up an email that already has an account', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.signOut();
    await expect(source.signUp('Asha', 'ASHA@example.org', 'x')).rejects.toThrow(
      'An account with ASHA@example.org already exists.',
    );
    expect(await source.currentUser()).toBeUndefined();
  });
});
