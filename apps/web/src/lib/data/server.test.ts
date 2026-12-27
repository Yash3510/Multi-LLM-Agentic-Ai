import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FieldError } from './errors';
import {
  ServerError,
  serverAccess,
  serverAdminSettings,
  serverKnowledge,
  serverModels,
  serverPeople,
  serverSession,
  sessionEvents,
} from './server';

const ADA = {
  id: '6f1c2f7e-5b1a-4c37-9d0e-2a4b8c6d1e3f',
  email: 'ada@example.com',
  display_name: 'Ada Lovelace',
  roles: ['Admin'],
  org: 'default',
};
const SIGNED_IN = { user: ADA, token: 'for-scripts', expires_at: '2026-11-17T20:00:00Z' };

const answer = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
const refusal = (status: number, code: string, message: string) =>
  answer(status, { error: { code, message } });

/** Stubs fetch with these outcomes, one per call, and returns it to inspect the calls. */
function serve(...outcomes: (Response | Error)[]) {
  const fetch = vi.fn<typeof globalThis.fetch>();
  for (const outcome of outcomes)
    if (outcome instanceof Error) fetch.mockRejectedValueOnce(outcome);
    else fetch.mockResolvedValueOnce(outcome);
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = 'fource_csrf=; max-age=0; path=/';
});

describe('signing in on the server', () => {
  it('posts the email and password as JSON and answers the person', async () => {
    const secret = 'correct-horse-7781';
    const fetch = serve(answer(200, SIGNED_IN));
    const user = await serverSession().signIn('ada@example.com', secret);
    expect(user).toEqual({ id: ADA.id, name: 'Ada Lovelace', email: ADA.email, role: 'admin' });
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/auth/signin', 'POST']);
    expect(JSON.parse(String(init?.body))).toEqual({ email: ADA.email, password: secret });
    // The password goes into that body only: no answer, storage or address holds it.
    const kept =
      JSON.stringify(user) +
      JSON.stringify({ ...localStorage }) +
      JSON.stringify({ ...sessionStorage }) +
      window.location.href;
    expect(kept).not.toContain(secret);
  });

  it('names a person without a display name by email, and only Admin as an admin', async () => {
    serve(answer(200, { ...SIGNED_IN, user: { ...ADA, display_name: '', roles: ['Reviewer'] } }));
    expect(await serverSession().signIn(ADA.email, 'x')).toMatchObject({
      name: ADA.email,
      role: 'user',
    });
  });

  it('counts a person with no role as waiting for approval', async () => {
    serve(answer(200, { ...ADA, roles: [] }));
    expect(await serverSession().currentUser()).toMatchObject({ role: 'pending' });
  });

  it.each([
    { status: 401, code: 'invalid_credentials', message: 'The email or password is wrong.' },
    {
      status: 423,
      code: 'account_locked',
      message: 'Too many failed sign-ins. Try again in 15 minutes.',
    },
    {
      status: 429,
      code: 'rate_limited',
      message: 'Too many sign-in attempts from this address. Try again in a minute.',
    },
    {
      status: 503,
      code: 'rate_limit_unavailable',
      message:
        "Signing in is paused: the server can't check its rate limit. Try again in a minute.",
    },
  ])('shows the server message for $code', async ({ status, code, message }) => {
    serve(refusal(status, code, message));
    const error = await serverSession()
      .signIn(ADA.email, 'x')
      .catch((failure: unknown) => failure);
    expect(error).toBeInstanceOf(ServerError);
    expect(error).toMatchObject({ code, status, message });
  });

  it('says the server cannot be reached when no 4CE answer comes back', async () => {
    // No answer at all, then the dev proxy's empty 500 while the server is down.
    serve(new TypeError('Failed to fetch'), new Response('', { status: 500 }));
    for (const attempt of [1, 2])
      await expect(serverSession().signIn(ADA.email, 'x'), `attempt ${attempt}`).rejects.toEqual(
        expect.objectContaining({
          code: 'unreachable',
          message: "Can't reach the 4CE server. Check that it's running, then try again.",
        }),
      );
  });
});

describe('the session on the server', () => {
  it('is the person on 200, and nobody on 401 or when the server is out of reach', async () => {
    const fetch = serve(
      answer(200, ADA),
      refusal(401, 'not_authenticated', 'Sign in again.'),
      new TypeError('Failed to fetch'),
    );
    const session = serverSession();
    expect(await session.currentUser()).toMatchObject({ email: ADA.email, role: 'admin' });
    expect(fetch.mock.calls[0][0]).toBe('/api/auth/session');
    expect(await session.currentUser()).toBeUndefined();
    expect(await session.currentUser()).toBeUndefined();
  });

  it("asks with a load function's own fetch when given one", async () => {
    const global = serve();
    const load = vi.fn<typeof globalThis.fetch>().mockResolvedValue(answer(200, ADA));
    expect(await serverSession().currentUser(load)).toMatchObject({ email: ADA.email });
    expect(load.mock.calls[0][0]).toBe('/api/auth/session');
    expect(global).not.toHaveBeenCalled();
  });

  it("gives the person's own access roles, and none to anyone who isn't signed in", async () => {
    const load = vi
      .fn<typeof globalThis.fetch>()
      .mockResolvedValueOnce(answer(200, { ...ADA, roles: ['Skill Approver', 'Author', 'New'] }))
      .mockResolvedValueOnce(answer(200, { ...ADA, roles: [] }))
      .mockResolvedValueOnce(refusal(401, 'not_authenticated', 'Sign in again.'))
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(refusal(503, 'setup_incomplete', 'Run just migrate.'));
    const session = serverSession();
    expect(await session.myAccessRoles(load)).toEqual(['author', 'skill-approver']);
    expect(load.mock.calls[0][0]).toBe('/api/auth/session');
    // Waiting for approval, signed out, and no server to ask.
    for (let time = 0; time < 3; time += 1) expect(await session.myAccessRoles(load)).toEqual([]);
    await expect(session.myAccessRoles(load)).rejects.toThrow('Run just migrate.');
  });
});

describe('signing out on the server', () => {
  it('sends the CSRF cookie as it is at that moment', async () => {
    const fetch = serve(answer(204), answer(204));
    const session = serverSession();
    document.cookie = 'fource_csrf=first-value; path=/';
    await session.signOut();
    // Signing in again replaces the cookie.
    document.cookie = 'fource_csrf=second-value; path=/';
    await session.signOut();
    const sent = fetch.mock.calls.map(([url, init]) => [
      url,
      init?.method,
      new Headers(init?.headers).get('X-CSRF-Token'),
    ]);
    expect(sent).toEqual([
      ['/api/auth/signout', 'POST', 'first-value'],
      ['/api/auth/signout', 'POST', 'second-value'],
    ]);
  });

  it('counts a session that already ended as signed out, and rejects anything else', async () => {
    serve(
      refusal(401, 'not_authenticated', 'Sign in first.'),
      refusal(403, 'csrf_failed', 'Reload the page and try again.'),
      new TypeError('Failed to fetch'),
    );
    const session = serverSession();
    await expect(session.signOut()).resolves.toBeUndefined();
    await expect(session.signOut()).rejects.toMatchObject({
      code: 'csrf_failed',
      message: 'Reload the page and try again.',
    });
    await expect(session.signOut()).rejects.toMatchObject({ code: 'unreachable' });
  });
});

describe('first-run setup on the server', () => {
  const CODE = '7Q4M-0K2D-9XHT-B3VN';

  it('asks whether the server needs its first account and takes sign-ups', async () => {
    const fetch = serve(
      answer(200, { first_account: true, sign_up: false }),
      answer(200, { first_account: false, sign_up: true }),
    );
    const session = serverSession();
    expect(await session.setupStatus()).toEqual({ firstAccount: true, signUp: false });
    expect(await session.setupStatus()).toEqual({ firstAccount: false, signUp: true });
    expect(fetch.mock.calls[0][0]).toBe('/api/setup');
  });

  it('posts the code with the account, keeps neither secret and answers the admin', async () => {
    const secret = 'correct-horse-7781';
    const fetch = serve(answer(200, SIGNED_IN));
    document.cookie = 'fource_csrf=setup-value; path=/';
    const user = await serverSession().createFirstAccount(
      ADA.display_name,
      ADA.email,
      secret,
      CODE,
    );
    expect(user).toMatchObject({ name: ADA.display_name, role: 'admin' });
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/setup', 'POST']);
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json');
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('setup-value');
    expect(JSON.parse(String(init?.body))).toEqual({
      code: CODE,
      email: ADA.email,
      password: secret,
      name: ADA.display_name,
    });
    const kept =
      JSON.stringify(user) +
      JSON.stringify({ ...localStorage }) +
      JSON.stringify({ ...sessionStorage }) +
      window.location.href;
    expect(kept).not.toContain(secret);
    expect(kept).not.toContain(CODE);
  });

  it.each([
    ['setup_code_wrong', 'That setup code is wrong.', 'code'],
    ['invalid_email', "That doesn't look like an email address.", 'email'],
    ['email_taken', 'An account with this email already exists.', 'email'],
    ['weak_password', 'A password needs 12 to 1024 characters.', 'password'],
    ['validation_failed', 'code: String should have at most 64 characters', 'code'],
    ['validation_failed', 'name: String should have at most 200 characters', 'name'],
    ['validation_failed', 'email: String should have at most 320 characters', 'email'],
    ['validation_failed', 'password: String should have at most 1024 characters', 'password'],
    ['validation_failed', 'A display name is plain text of up to 200 characters.', 'name'],
    ['validation_failed', 'request: Field required', 'password'],
  ])('puts %s, "%s", on the %s field', async (code, message, field) => {
    serve(refusal(422, code, message));
    const error = await serverSession()
      .createFirstAccount('Ada', ADA.email, 'x', CODE)
      .catch((failure: unknown) => failure);
    expect(error).toBeInstanceOf(FieldError);
    expect(error).toMatchObject({ field, message });
  });

  it('keeps a refusal about no field as a ServerError', async () => {
    serve(refusal(409, 'setup_done', 'This server is already set up. Sign in instead.'));
    const error = await serverSession()
      .createFirstAccount('Ada', ADA.email, 'x', CODE)
      .catch((failure: unknown) => failure);
    expect(error).toBeInstanceOf(ServerError);
    expect(error).toMatchObject({ code: 'setup_done' });
  });
});

describe('sign-up on the server', () => {
  it('posts the account with the CSRF token and answers a person who waits', async () => {
    const secret = 'correct-horse-7781';
    const fetch = serve(answer(200, { ...SIGNED_IN, user: { ...ADA, roles: [] } }));
    document.cookie = 'fource_csrf=signup-value; path=/';
    const user = await serverSession().signUp(ADA.display_name, ADA.email, secret);
    expect(user).toEqual({ id: ADA.id, name: ADA.display_name, email: ADA.email, role: 'pending' });
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/auth/signup', 'POST']);
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json');
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('signup-value');
    expect(JSON.parse(String(init?.body))).toEqual({
      email: ADA.email,
      password: secret,
      name: ADA.display_name,
    });
    const kept =
      JSON.stringify(user) +
      JSON.stringify({ ...localStorage }) +
      JSON.stringify({ ...sessionStorage }) +
      window.location.href;
    expect(kept).not.toContain(secret);
  });

  it('marks the email when it already has an account', async () => {
    const message = 'An account with this email already exists.';
    serve(refusal(409, 'email_taken', message));
    const error = await serverSession()
      .signUp('Ada', ADA.email, 'x')
      .catch((failure: unknown) => failure);
    expect(error).toBeInstanceOf(FieldError);
    expect(error).toMatchObject({ field: 'email', message });
  });

  it.each([
    [403, 'signup_closed', "This server doesn't take sign-ups. Ask an admin for an account."],
    [409, 'setup_needed', 'This server has no account yet. Set it up with its setup code first.'],
  ])('keeps a %i %s as a ServerError', async (status, code, message) => {
    serve(refusal(status, code, message));
    const error = await serverSession()
      .signUp('Ada', ADA.email, 'x')
      .catch((failure: unknown) => failure);
    expect(error).toBeInstanceOf(ServerError);
    expect(error).toMatchObject({ code, message });
  });
});

/** Ada as an Admin's people list gives her, and someone deactivated who waits. */
const LISTED = {
  ...ADA,
  is_active: true,
  locked_until: '2026-12-25T14:00:00Z',
  last_signin_at: '2026-12-25T13:51:05.362516Z',
  created_at: '2026-12-25T13:00:00Z',
};
const GRACE = {
  ...LISTED,
  id: '01a2ad78-3292-74ae-a677-7369c733eb0b',
  email: 'grace@example.com',
  display_name: '',
  roles: [],
  is_active: false,
  last_signin_at: null,
};

describe('access roles on the server', () => {
  it('lists each person with the roles the web knows, their lock and last sign-in', async () => {
    const names = 'Admin,Author,Reviewer,Viewer,Auditor,Pack Author,Pack Approver,Skill Approver';
    const roles = 'admin,author,reviewer,viewer,auditor,pack-author,pack-approver,skill-approver';
    const fetch = serve(answer(200, [{ ...LISTED, roles: [...names.split(','), 'New'] }, GRACE]));
    const people = await serverAccess().listAccess();
    expect(fetch.mock.calls[0][0]).toBe('/api/admin/users');
    // A lockout that passes on its own isn't shown; a deactivated account is locked.
    expect(people).toEqual([
      {
        id: ADA.id,
        name: 'Ada Lovelace',
        email: ADA.email,
        roles: roles.split(','),
        groups: [],
        lastSignIn: new Date(LISTED.last_signin_at),
        locked: false,
      },
      { id: GRACE.id, name: GRACE.email, email: GRACE.email, roles: [], groups: [], locked: true },
    ]);
  });

  it("sends the server's role names with the CSRF token and answers the entry", async () => {
    document.cookie = 'fource_csrf=token-1; path=/';
    const fetch = serve(answer(200, { ...LISTED, roles: ['Viewer', 'Pack Author'], ledger: 5 }));
    const saved = await serverAccess().setAccessRoles('a/b', ['pack-author', 'viewer']);
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/admin/users/a%2Fb', 'PATCH']);
    expect(init?.headers).toEqual({
      'Content-Type': 'application/json',
      'X-CSRF-Token': 'token-1',
    });
    expect(JSON.parse(String(init?.body))).toEqual({ roles: ['Viewer', 'Pack Author'] });
    expect(saved.ledger).toBe(5);
    expect(saved.person).toMatchObject({ name: 'Ada Lovelace', roles: ['viewer', 'pack-author'] });
    expect(saved.person).not.toHaveProperty('ledger');
  });

  it('names no ledger entry when the server wrote none', async () => {
    serve(answer(200, { ...LISTED, ledger: null }));
    const saved = await serverAccess().setAccessRoles(ADA.id, ['admin']);
    expect(saved).not.toHaveProperty('ledger');
    expect(saved.person.roles).toEqual(['admin']);
  });

  it.each([
    { status: 409, code: 'last_admin', message: 'This would leave no active Admin.' },
    { status: 404, code: 'not_found', message: 'No such person.' },
  ])("rejects with the server's message for $code", async ({ status, code, message }) => {
    serve(refusal(status, code, message));
    await expect(serverAccess().setAccessRoles(ADA.id, [])).rejects.toMatchObject({
      name: 'ServerError',
      code,
      message,
    });
  });

  it('keeps the role a forbidden refusal needs', async () => {
    const error = { code: 'forbidden', message: 'This needs the Admin role.', role: 'Admin' };
    serve(answer(403, { error }));
    await expect(serverAccess().listAccess()).rejects.toMatchObject(error);
  });

  it('asks nothing of the server to lock, which it cannot do yet', async () => {
    const fetch = serve();
    await expect(serverAccess().setLocked(ADA.id, true)).rejects.toThrow(
      "Locking an account isn't on the server yet.",
    );
    expect(fetch).not.toHaveBeenCalled();
  });
});

describe('the people list on the server', () => {
  it('lists everyone, when they joined and last signed in, with no last activity', async () => {
    const reviewer = { ...LISTED, id: 'r', roles: ['Reviewer'] };
    const fetch = serve(answer(200, [LISTED, reviewer, GRACE]));
    const people = await serverPeople().listUsers();
    expect(fetch.mock.calls[0][0]).toBe('/api/admin/users');
    const ada = {
      id: ADA.id,
      name: 'Ada Lovelace',
      email: ADA.email,
      role: 'admin',
      created: new Date(LISTED.created_at),
      lastSignIn: new Date(LISTED.last_signin_at),
    };
    expect(people).toEqual([
      ada,
      { ...ada, id: 'r', role: 'user' },
      {
        ...ada,
        id: GRACE.id,
        name: GRACE.email,
        email: GRACE.email,
        role: 'pending',
        lastSignIn: undefined,
      },
    ]);
    for (const one of people) expect(one).not.toHaveProperty('lastActive');
  });

  it('asks nothing of the server to add, edit or delete a person, which it cannot do', async () => {
    const fetch = serve();
    const people = serverPeople();
    const ravi = { name: 'Ravi', email: 'ravi@example.com', role: 'user' as const };
    await expect(people.addUser({ ...ravi, password: 'x' })).rejects.toThrow(
      "Adding a person isn't on the server yet.",
    );
    await expect(people.updateUser(ADA.id, ravi)).rejects.toThrow(
      "Editing a person isn't on the server yet. Change their roles on Access roles.",
    );
    const kept = "The server doesn't delete people. To end their access, remove their roles";
    await expect(people.deleteUser(ADA.id)).rejects.toThrow(kept);
    await expect(people.restoreUser(ADA.id)).rejects.toThrow(kept);
    expect(fetch).not.toHaveBeenCalled();
  });
});

describe('the sign-up switch on the server', () => {
  const standIn = () => ({
    getAdminSettings: vi.fn(async () => ({ JWT_EXPIRES_IN: '1h' })),
    saveAdminSettings: vi.fn(async () => {}),
  });

  it.each([
    { signup: 'approval', server_signup: 'off', on: true },
    { signup: 'off', server_signup: 'approval', on: false },
  ])('reads a $signup switch and a $server_signup server', async ({ on, ...answered }) => {
    const fetch = serve(answer(200, answered));
    expect(await serverAdminSettings(standIn()).getAdminSettings('authentication')).toEqual({
      JWT_EXPIRES_IN: '1h',
      ENABLE_SIGNUP: on,
      SERVER_SIGNUP: answered.server_signup,
    });
    expect(fetch.mock.calls[0][0]).toBe('/api/admin/settings');
  });

  it('leaves every other panel to the stand-in data', async () => {
    const fetch = serve();
    const fake = standIn();
    const settings = serverAdminSettings(fake);
    expect(await settings.getAdminSettings('general')).toEqual({ JWT_EXPIRES_IN: '1h' });
    await settings.saveAdminSettings('general', { ENABLE_SIGNUP: false });
    expect(fake.saveAdminSettings).toHaveBeenCalledWith('general', { ENABLE_SIGNUP: false });
    expect(fetch).not.toHaveBeenCalled();
  });

  it('sends the switch with the CSRF token and keeps only the rest', async () => {
    document.cookie = 'fource_csrf=token-2; path=/';
    const fetch = serve(answer(200, { signup: 'off', server_signup: 'approval' }));
    const fake = standIn();
    const values = { ENABLE_SIGNUP: false, SERVER_SIGNUP: 'approval', JWT_EXPIRES_IN: '1d' };
    await serverAdminSettings(fake).saveAdminSettings('authentication', values);
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/admin/settings', 'PATCH']);
    expect(init?.headers).toEqual({
      'Content-Type': 'application/json',
      'X-CSRF-Token': 'token-2',
    });
    expect(JSON.parse(String(init?.body))).toEqual({ signup: 'off' });
    expect(fake.saveAdminSettings).toHaveBeenCalledWith('authentication', {
      JWT_EXPIRES_IN: '1d',
    });
  });

  it('turns sign-up on as approval, and leaves a switch it was not given', async () => {
    const fetch = serve(answer(200, { signup: 'approval', server_signup: 'approval' }));
    const settings = serverAdminSettings(standIn());
    await settings.saveAdminSettings('authentication', { ENABLE_SIGNUP: true });
    await settings.saveAdminSettings('authentication', { JWT_EXPIRES_IN: '1d' });
    expect(fetch).toHaveBeenCalledOnce();
    expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({ signup: 'approval' });
  });

  it('keeps nothing when the server refuses the change', async () => {
    const error = { code: 'forbidden', message: 'This needs the Admin role.', role: 'Admin' };
    serve(answer(403, { error }));
    const fake = standIn();
    await expect(
      serverAdminSettings(fake).saveAdminSettings('authentication', { ENABLE_SIGNUP: true }),
    ).rejects.toMatchObject(error);
    expect(fake.saveAdminSettings).not.toHaveBeenCalled();
  });
});

describe('the model list on the server', () => {
  const served = {
    reachable: true,
    kind: 'ollama',
    models: [
      { id: 'chat-model:latest', context_length: 4096 },
      { id: 'vision-model:latest', context_length: null },
    ],
  };

  it('names each of the model server’s chat models by its id', async () => {
    const fetch = serve(answer(200, served));
    expect(await serverModels().listBaseModels()).toEqual([
      { id: 'chat-model:latest', name: 'chat-model:latest' },
      { id: 'vision-model:latest', name: 'vision-model:latest' },
    ]);
    expect(fetch.mock.calls[0][0]).toBe('/api/models');
  });

  it('is empty when the model server can’t be used', async () => {
    serve(answer(200, { reachable: false, kind: null, models: [] }));
    expect(await serverModels().listBaseModels()).toEqual([]);
  });

  it('rejects a refusal with the server’s message', async () => {
    serve(refusal(403, 'approval_pending', 'Waiting for approval.'));
    await expect(serverModels().listBaseModels()).rejects.toMatchObject({
      code: 'approval_pending',
      message: 'Waiting for approval.',
    });
  });
});

describe('a session that changed under the app', () => {
  const changed = vi.fn();
  beforeEach(() => sessionEvents.addEventListener('change', changed));
  afterEach(() => {
    sessionEvents.removeEventListener('change', changed);
    changed.mockClear();
  });

  const standIn = { getAdminSettings: async () => ({}), saveAdminSettings: async () => {} };
  const admin: Record<string, () => Promise<unknown>> = {
    'the people list': () => serverAccess().listAccess(),
    'the People page': () => serverPeople().listUsers(),
    'a role change': () => serverAccess().setAccessRoles(ADA.id, []),
    'reading the switch': () => serverAdminSettings(standIn).getAdminSettings('authentication'),
    'saving the switch': () =>
      serverAdminSettings(standIn).saveAdminSettings('authentication', { ENABLE_SIGNUP: true }),
  };

  it.each([
    ['the people list', 401, 'not_authenticated'],
    ['the People page', 403, 'forbidden'],
    ['a role change', 403, 'approval_pending'],
    ['reading the switch', 401, 'not_authenticated'],
    ['saving the switch', 403, 'forbidden'],
  ])('is announced when %s is refused with %i %s', async (call, status, code) => {
    serve(refusal(status, code, 'Refused.'));
    await expect(admin[call]()).rejects.toMatchObject({ code, message: 'Refused.' });
    expect(changed).toHaveBeenCalledOnce();
  });

  it('is not announced for a refusal that is about something else', async () => {
    serve(refusal(409, 'last_admin', 'Refused.'), new TypeError('Failed to fetch'));
    await expect(admin['a role change']()).rejects.toThrow();
    await expect(admin['the people list']()).rejects.toThrow();
    expect(changed).not.toHaveBeenCalled();
  });

  it('is never announced by the session calls, whose answer the reload asks for', async () => {
    const ended = () => refusal(401, 'not_authenticated', 'Sign in again.');
    serve(ended(), ended(), ended());
    await serverSession().currentUser();
    await serverSession().myAccessRoles();
    await serverSession().signOut();
    expect(changed).not.toHaveBeenCalled();
  });
});

/** The first values of a watch, stopping it after `count`. */
async function first<T>(watch: AsyncIterable<T>, count = 1) {
  const values: T[] = [];
  for await (const value of watch) if (values.push(value) === count) break;
  return values;
}
const HANDBOOKS = {
  id: '01a2ad78-3292-74ae-a677-7369c733eb0b',
  name: 'Handbooks',
  description: 'How the team works.',
  classification: 'INTERNAL',
  owner: { id: ADA.id, name: 'Ada Lovelace' },
  documents: 1,
  ingesting: 1,
  last_parsed_at: '2026-12-20T09:00:00Z',
};
const LEAVE = {
  id: '01a2ad90-1111-7000-8000-000000000001',
  name: 'Leave.txt',
  kind: 'txt',
  size: 22,
  sha256: '4be2a91c07d3',
  state: 'scanning',
  reason_code: null,
  reason: null,
  scan: null,
  ocr_pages: null,
  added_at: '2026-12-27T08:30:00Z',
  added_by: 'Ada Lovelace',
};
const VIEW = {
  collection: HANDBOOKS,
  documents: [LEAVE],
  limits: { kinds: ['.txt', '.md'], max_bytes: 52428800 },
  may_upload: true,
};

describe('collections on the server', () => {
  afterEach(() => vi.useRealTimers());

  it('lists them, with no last ingest before the first', async () => {
    const empty = { ...HANDBOOKS, name: 'Empty', last_parsed_at: null };
    const fetch = serve(answer(200, { collections: [empty, HANDBOOKS], may_create: true }));
    const list = await serverKnowledge().listCollections();
    expect(fetch.mock.calls[0][0]).toBe('/api/collections');
    expect(list.mayCreate).toBe(true);
    expect(list.collections[0]).not.toHaveProperty('lastIngest');
    expect(list.collections[1]).toEqual({
      id: HANDBOOKS.id,
      name: 'Handbooks',
      description: 'How the team works.',
      documents: 1,
      ingesting: 1,
      lastIngest: new Date('2026-12-20T09:00:00Z'),
      owner: HANDBOOKS.owner,
    });
  });

  it('lists them with the fetch a load function passes', async () => {
    const global = serve();
    const passed = vi.fn<typeof globalThis.fetch>();
    passed.mockResolvedValue(answer(200, { collections: [], may_create: true }));
    expect(await serverKnowledge().listCollections(passed)).toMatchObject({ mayCreate: true });
    expect(passed.mock.calls[0][0]).toBe('/api/collections');
    expect(global).not.toHaveBeenCalled();
  });

  it('watches one, its documents, limits and whether the person may upload', async () => {
    const fetch = serve(answer(200, VIEW));
    const [view] = await first(serverKnowledge().watchCollection(HANDBOOKS.id));
    expect(fetch.mock.calls[0][0]).toBe(`/api/collections/${HANDBOOKS.id}`);
    expect(view).toMatchObject({
      collection: { name: 'Handbooks' },
      limits: { kinds: ['txt', 'md'], maxBytes: 52428800 },
      mayUpload: true,
    });
    expect(view?.documents).toEqual([
      {
        id: LEAVE.id,
        name: 'Leave.txt',
        kind: 'txt',
        size: 22,
        hash: '4be2a91c07d3',
        state: 'scanning',
        added: new Date('2026-12-27T08:30:00Z'),
        addedBy: 'Ada Lovelace',
      },
    ]);
  });

  it.each([
    [404, 'collection_not_found'],
    [422, 'validation_failed'],
  ])('watches one it answers %i %s for as nothing, once', async (status, code) => {
    const fetch = serve(refusal(status, code, 'No such collection.'));
    expect(await first(serverKnowledge().watchCollection('gone'), 2)).toEqual([undefined]);
    expect(fetch).toHaveBeenCalledOnce();
  });

  it('reads again every 2 seconds, gives only what changed, and stops when aborted', async () => {
    vi.useFakeTimers();
    const list = (ingesting: number) =>
      answer(200, { collections: [{ ...HANDBOOKS, ingesting }], may_create: true });
    const fetch = serve(list(1), list(1), list(0));
    const stop = new AbortController();
    const seen: number[] = [];
    const watched = (async () => {
      for await (const next of serverKnowledge().watchCollections(stop.signal))
        seen.push(next.collections[0].ingesting);
    })();
    await vi.advanceTimersByTimeAsync(1999);
    expect(fetch).toHaveBeenCalledOnce();
    await vi.advanceTimersByTimeAsync(1);
    expect([fetch.mock.calls.length, seen]).toEqual([2, [1]]);
    await vi.advanceTimersByTimeAsync(2000);
    expect([fetch.mock.calls.length, seen]).toEqual([3, [1, 0]]);
    stop.abort();
    await watched;
    await vi.advanceTimersByTimeAsync(10_000);
    expect(fetch).toHaveBeenCalledTimes(3);
  });

  it('creates one, sending JSON with the CSRF header', async () => {
    document.cookie = 'fource_csrf=tok-1; path=/';
    const fetch = serve(answer(201, HANDBOOKS));
    const input = { name: 'Handbooks', description: 'How the team works.' };
    expect(await serverKnowledge().createCollection(input)).toMatchObject({ id: HANDBOOKS.id });
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual(['/api/collections', 'POST']);
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('tok-1');
    expect(JSON.parse(String(init?.body))).toEqual(input);
  });

  it.each([
    [409, 'collection_name_taken', 'That name is taken.', 'That name is taken.'],
    [422, 'validation_failed', 'name: Value error, a name is needed', 'A name is needed'],
  ])('puts a name refused with %i %s on its field', async (status, code, message, shown) => {
    serve(refusal(status, code, message));
    const made = serverKnowledge().createCollection({ name: 'x', description: '' });
    await expect(made).rejects.toThrow(FieldError);
    serve(refusal(status, code, message));
    await expect(
      serverKnowledge().createCollection({ name: 'x', description: '' }),
    ).rejects.toMatchObject({ field: 'name', message: shown });
  });

  it('announces a session that changed, but not a refusal about the collection', async () => {
    const changed = vi.fn();
    sessionEvents.addEventListener('change', changed);
    for (const [status, code] of [
      [401, 'not_authenticated'],
      [403, 'approval_pending'],
      [403, 'not_collection_owner'],
    ] as const) {
      serve(refusal(status, code, 'Refused.'));
      await expect(serverKnowledge().listCollections()).rejects.toMatchObject({ code });
    }
    expect(changed).toHaveBeenCalledTimes(2);
    sessionEvents.removeEventListener('change', changed);
  });
});

describe('uploading to the server', () => {
  const file = new File(['Twenty days a year.\n'], 'Leave & pay.txt', { type: 'text/plain' });

  it.each([
    [201, false],
    [200, true],
  ])('sends the file itself as the body, answered %i', async (status, duplicate) => {
    document.cookie = 'fource_csrf=tok-1; path=/';
    const fetch = serve(answer(status, { document: LEAVE, duplicate }));
    const sent = await serverKnowledge().uploadDocument(HANDBOOKS.id, file);
    expect(sent).toMatchObject({ duplicate, document: { id: LEAVE.id, hash: LEAVE.sha256 } });
    const [url, init] = fetch.mock.calls[0];
    expect([url, init?.method]).toEqual([
      `/api/collections/${HANDBOOKS.id}/documents?name=Leave%20%26%20pay.txt`,
      'POST',
    ]);
    expect(init?.body).toBe(file);
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('tok-1');
  });

  it.each([
    [403, 'not_collection_owner', "Only the collection's owner or an Admin may add to it."],
    [413, 'file_too_large', 'A document may be at most 50 MiB.'],
    [415, 'unsupported_file_type', 'A collection takes these files: .txt, .md, .csv.'],
  ])('rejects %i %s with the server’s message', async (status, code, message) => {
    serve(refusal(status, code, message));
    await expect(serverKnowledge().uploadDocument(HANDBOOKS.id, file)).rejects.toMatchObject({
      code,
      message,
    });
  });
});
