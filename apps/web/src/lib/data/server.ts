// First-run setup, sign-up, sign-in, the session, sign-out, the people list, access roles, the
// sign-up switch, the base models and collections on the 4CE server (docs/architecture/api.md).
// Every other DataSource call still comes from the fake replay until the server serves it
// (ADR-0046). The browser keeps the HttpOnly session cookie itself, so the token in an answer that
// signs someone in is ignored.
import { FieldError } from './errors';
import type {
  AccessRole,
  Collection,
  CollectionDocument,
  CollectionList,
  CollectionView,
  DataSource,
  IngestState,
  User,
  UserAccess,
} from './types';

/** What the server refused, by its error code, or `unreachable` when no 4CE answer came back. */
export class ServerError extends Error {
  code: string;
  status: number | undefined;
  /** The role the request needs, on `forbidden` only. */
  role: string | undefined;

  constructor(code: string, message: string, status?: number, role?: string) {
    super(message);
    this.name = 'ServerError';
    this.code = code;
    this.status = status;
    this.role = role;
  }
}

/** A person as the server describes them (UserOut in the OpenAPI document). */
interface ServerUser {
  id: string;
  email: string;
  display_name: string;
  roles: string[];
}

const UNREACHABLE = "Can't reach the 4CE server. Check that it's running, then try again.";

/** An account with no role is waiting for an Admin's approval (ADR-0048, point 6). */
const person = (user: ServerUser): User => ({
  id: user.id,
  name: user.display_name || user.email,
  email: user.email,
  role: user.roles.length === 0 ? 'pending' : user.roles.includes('Admin') ? 'admin' : 'user',
});

/** The server's error envelope, {"error": {"code", "message"}}, when the body is one. */
function refusal(body: unknown): { code: string; message: string; role?: string } | undefined {
  if (typeof body !== 'object' || body === null || !('error' in body)) return;
  const { error } = body;
  if (typeof error !== 'object' || error === null) return;
  const code = 'code' in error ? error.code : undefined;
  const message = 'message' in error ? error.message : undefined;
  const role = 'role' in error && typeof error.role === 'string' ? error.role : undefined;
  if (typeof code === 'string' && typeof message === 'string') return { code, message, role };
}

/** Sends one request; anything but a success is thrown as a ServerError. A failure without the
 * envelope (no answer, or a proxy's own error page) didn't come from 4CE, so it is unreachable. */
async function send(path: string, init?: RequestInit, using = fetch): Promise<Response> {
  const response = await using(path, init).catch(() => undefined);
  if (response?.ok) return response;
  const refused = refusal(await response?.json().catch(() => undefined));
  if (refused) throw new ServerError(refused.code, refused.message, response?.status, refused.role);
  throw new ServerError('unreachable', UNREACHABLE, response?.status);
}

/** Read for each request, because signing in again replaces the cookie. */
const csrfToken = () =>
  document.cookie
    .split('; ')
    .find((pair) => pair.startsWith('fource_csrf='))
    ?.slice('fource_csrf='.length) ?? '';

const refusedWith = (error: unknown, ...codes: string[]) =>
  error instanceof ServerError && codes.includes(error.code);

/** The refusals that are about one field of the first-run or sign-up form. */
const FIELDS: Record<string, string> = {
  setup_code_wrong: 'code',
  invalid_email: 'email',
  email_taken: 'email',
  weak_password: 'password',
};

/** `validation_failed` starts its message with the field, or is the display name's own. */
const invalidField = (message: string) =>
  /^(code|name|email|password): /.exec(message)?.[1] ??
  (message.startsWith('A display name ') ? 'name' : 'password');

/** A refusal about one field, as a FieldError so the form marks it; anything else as it is. */
function onItsField(error: unknown): unknown {
  if (!(error instanceof ServerError)) return error;
  const field =
    error.code === 'validation_failed' ? invalidField(error.message) : FIELDS[error.code];
  return field ? new FieldError(field, error.message) : error;
}

/** Makes an account, by first-run setup or sign-up, and answers its person, signed in. */
async function makeAccount(path: string, body: Record<string, string>): Promise<User> {
  const response = await send(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
    body: JSON.stringify(body),
  }).catch((error: unknown) => {
    throw onItsField(error);
  });
  const { user }: { user: ServerUser } = await response.json();
  return person(user);
}

/** The signed-in person, or undefined when nobody is. */
async function readSession(using?: typeof fetch): Promise<ServerUser | undefined> {
  try {
    return await (await send('/api/auth/session', undefined, using)).json();
  } catch (error) {
    // Signed out, expired or revoked; or no server to ask, where signing in explains why.
    if (refusedWith(error, 'not_authenticated', 'unreachable')) return undefined;
    throw error;
  }
}

export function serverSession(): Pick<
  DataSource,
  | 'currentUser'
  | 'myAccessRoles'
  | 'signIn'
  | 'signOut'
  | 'setupStatus'
  | 'signUp'
  | 'createFirstAccount'
> {
  return {
    async currentUser(using) {
      const user = await readSession(using);
      return user && person(user);
    },
    async myAccessRoles(using) {
      return accessRoles((await readSession(using))?.roles ?? []);
    },
    async signIn(email, password) {
      const response = await send('/api/auth/signin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      const { user }: { user: ServerUser } = await response.json();
      return person(user);
    },
    async signOut() {
      try {
        await send('/api/auth/signout', {
          method: 'POST',
          headers: { 'X-CSRF-Token': csrfToken() },
        });
      } catch (error) {
        // The session had already ended (expired or revoked): signed out all the same.
        if (!refusedWith(error, 'not_authenticated')) throw error;
      }
    },
    async setupStatus() {
      const response = await send('/api/setup');
      const state: { first_account: boolean; sign_up: boolean } = await response.json();
      return { firstAccount: state.first_account, signUp: state.sign_up };
    },
    async signUp(name, email, password) {
      return makeAccount('/api/auth/signup', { email, password, name });
    },
    async createFirstAccount(name, email, password, code) {
      return makeAccount('/api/setup', { code, email, password, name });
    },
  };
}

/** Dispatches `change` when the server refuses a signed-in call over the session, which then no
 * longer is what the screens were loaded with. The root layout answers by loading it again. */
export const sessionEvents = new EventTarget();

/** `send` for a call that needs the session. The session calls never announce: the reload asks
 * one of them. */
async function sendSignedIn(path: string, init?: RequestInit, using = fetch): Promise<Response> {
  return send(path, init, using).catch((error: unknown) => {
    // Ended, waiting for approval again, or no longer an Admin.
    if (refusedWith(error, 'not_authenticated', 'approval_pending', 'forbidden'))
      sessionEvents.dispatchEvent(new Event('change'));
    throw error;
  });
}

/** The server's names for the eight access roles (identity.md, users and roles). */
const ROLES: [string, AccessRole][] = [
  ['Admin', 'admin'],
  ['Author', 'author'],
  ['Reviewer', 'reviewer'],
  ['Viewer', 'viewer'],
  ['Auditor', 'auditor'],
  ['Pack Author', 'pack-author'],
  ['Pack Approver', 'pack-approver'],
  ['Skill Approver', 'skill-approver'],
];

/** The access roles behind the server's names, in the plan's order; a name new to the web is left
 * out. */
const accessRoles = (names: string[]): AccessRole[] =>
  ROLES.filter(([name]) => names.includes(name)).map(([, role]) => role);

/** A person as an Admin sees them (PersonOut). */
interface ServerPerson extends ServerUser {
  is_active: boolean;
  last_signin_at: string | null;
  created_at: string;
}

async function readPeople(): Promise<ServerPerson[]> {
  return (await sendSignedIn('/api/admin/users')).json();
}

const lastSignIn = ({ last_signin_at: at }: ServerPerson) => (at ? new Date(at) : undefined);

const access = (one: ServerPerson): UserAccess => ({
  id: one.id,
  name: one.display_name || one.email,
  email: one.email,
  roles: accessRoles(one.roles),
  groups: [],
  lastSignIn: lastSignIn(one),
  // Only a deactivated account: a 15-minute lockout (locked_until) passes on its own.
  locked: !one.is_active,
});

export function serverAccess(): Pick<DataSource, 'listAccess' | 'setAccessRoles' | 'setLocked'> {
  return {
    async listAccess() {
      return (await readPeople()).map(access);
    },
    async setAccessRoles(id, roles) {
      const names = ROLES.filter(([, role]) => roles.includes(role)).map(([name]) => name);
      const response = await sendSignedIn(`/api/admin/users/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
        body: JSON.stringify({ roles: names }),
      });
      // The person as listed, plus the entry's number: null when nothing was written.
      const changed: ServerPerson & { ledger: number | null } = await response.json();
      const person = access(changed);
      return changed.ledger === null ? { person } : { person, ledger: changed.ledger };
    },
    async setLocked() {
      throw new Error("Locking an account isn't on the server yet.");
    },
  };
}

/** People are never deleted (ADR-0048, point 12), so none is restored either. */
const KEPT =
  "The server doesn't delete people. To end their access, remove their roles on Access roles.";

export function serverPeople(): Pick<
  DataSource,
  'listUsers' | 'addUser' | 'updateUser' | 'deleteUser' | 'restoreUser'
> {
  return {
    async listUsers() {
      return (await readPeople()).map((one) => ({
        ...person(one),
        created: new Date(one.created_at),
        lastSignIn: lastSignIn(one),
      }));
    },
    async addUser() {
      throw new Error("Adding a person isn't on the server yet.");
    },
    async updateUser() {
      throw new Error(
        "Editing a person isn't on the server yet. Change their roles on Access roles.",
      );
    },
    async deleteUser() {
      throw new Error(KEPT);
    },
    async restoreUser() {
      throw new Error(KEPT);
    },
  };
}

/** The organisation's sign-up switch and the server's FOURCE_SIGNUP, whose `off` wins (SettingsOut). */
interface ServerSettings {
  signup: 'approval' | 'off';
  server_signup: 'approval' | 'off';
}

/** Only the Authentication panel's sign-up switch is the server's; the rest of every panel is the
 * fake's. */
export function serverAdminSettings(
  fake: Pick<DataSource, 'getAdminSettings' | 'saveAdminSettings'>,
): Pick<DataSource, 'getAdminSettings' | 'saveAdminSettings'> {
  return {
    async getAdminSettings(panel) {
      const values = await fake.getAdminSettings(panel);
      if (panel !== 'authentication') return values;
      const settings: ServerSettings = await (await sendSignedIn('/api/admin/settings')).json();
      return {
        ...values,
        ENABLE_SIGNUP: settings.signup === 'approval',
        SERVER_SIGNUP: settings.server_signup,
      };
    },
    async saveAdminSettings(panel, values) {
      if (panel !== 'authentication') return fake.saveAdminSettings(panel, values);
      const { ENABLE_SIGNUP, ...rest } = values;
      delete rest.SERVER_SIGNUP;
      // Saving merges, so values that don't name the switch leave it as it is.
      if (ENABLE_SIGNUP !== undefined)
        await sendSignedIn('/api/admin/settings', {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
          body: JSON.stringify({ signup: ENABLE_SIGNUP ? 'approval' : 'off' }),
        });
      // After the server's answer, so a refused change keeps nothing.
      await fake.saveAdminSettings(panel, rest);
    },
  };
}

export function serverModels(): Pick<DataSource, 'listBaseModels'> {
  return {
    async listBaseModels() {
      // The configured model server's chat models (ModelsOut). None when it can't be used.
      const answer: { models: { id: string }[] } = await (await send('/api/models')).json();
      return answer.models.map(({ id }) => ({ id, name: id }));
    },
  };
}

/** A collection as the server gives it (CollectionOut). */
interface ServerCollection {
  id: string;
  name: string;
  description: string;
  documents: number;
  ingesting: number;
  last_parsed_at: string | null;
  owner: { id: string; name: string };
}

/** A document as the server gives it (DocumentOut). */
interface ServerDocument {
  id: string;
  name: string;
  kind: string;
  size: number;
  sha256: string;
  state: IngestState;
  reason: string | null;
  added_at: string;
  added_by: string;
}

const collection = (one: ServerCollection): Collection => ({
  id: one.id,
  name: one.name,
  description: one.description,
  documents: one.documents,
  ingesting: one.ingesting,
  ...(one.last_parsed_at ? { lastIngest: new Date(one.last_parsed_at) } : {}),
  owner: one.owner,
});

const collectionDocument = (one: ServerDocument): CollectionDocument => ({
  id: one.id,
  name: one.name,
  kind: one.kind,
  size: one.size,
  hash: one.sha256,
  state: one.state,
  ...(one.reason ? { reason: one.reason } : {}),
  added: new Date(one.added_at),
  addedBy: one.added_by,
});

async function readCollections(using?: typeof fetch): Promise<CollectionList> {
  const answer: { collections: ServerCollection[]; may_create: boolean } = await (
    await sendSignedIn('/api/collections', undefined, using)
  ).json();
  return { collections: answer.collections.map(collection), mayCreate: answer.may_create };
}

/** One collection, or undefined when there is none or the address isn't an id. */
async function readCollection(id: string): Promise<CollectionView | undefined> {
  try {
    const view: {
      collection: ServerCollection;
      documents: ServerDocument[];
      limits: { kinds: string[]; max_bytes: number };
      may_upload: boolean;
    } = await (await sendSignedIn(`/api/collections/${encodeURIComponent(id)}`)).json();
    return {
      collection: collection(view.collection),
      documents: view.documents.map(collectionDocument),
      limits: {
        // The server writes each extension with its dot.
        kinds: view.limits.kinds.map((kind) => kind.replace(/^\./, '')),
        maxBytes: view.limits.max_bytes,
      },
      mayUpload: view.may_upload,
    };
  } catch (error) {
    if (refusedWith(error, 'collection_not_found', 'validation_failed')) return undefined;
    throw error;
  }
}

/** The server has no stream route, so a watch reads again this long after each answer. */
const POLL_MS = 2000;

const pause = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve) => {
    const done = () => {
      clearTimeout(timer);
      signal?.removeEventListener('abort', done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    signal?.addEventListener('abort', done, { once: true });
    if (signal?.aborted) done();
  });

/** Reads now, then again and again, giving each answer that differs from the one before, until
 * the signal aborts. Whatever comes back after that is dropped, a failure too. */
async function* polled<T>(read: () => Promise<T>, signal?: AbortSignal): AsyncGenerator<T> {
  let last: string | undefined;
  while (!signal?.aborted) {
    let next: T;
    try {
      next = await read();
    } catch (error) {
      if (signal?.aborted) return;
      throw error;
    }
    if (signal?.aborted) return;
    // No answer at all (no such collection) is one to give too.
    const text = JSON.stringify(next) ?? '';
    if (text !== last) yield next;
    last = text;
    await pause(POLL_MS, signal);
  }
}

/** The server's refusal of a new collection's name, on the name field. */
function onTheName(error: unknown): unknown {
  if (!(error instanceof ServerError)) return error;
  if (error.code === 'collection_name_taken') return new FieldError('name', error.message);
  // `validation_failed` says "name: Value error, a collection name is ...".
  const about = /^name: (?:Value error, )?(.+)$/.exec(error.message)?.[1];
  return about ? new FieldError('name', about[0].toUpperCase() + about.slice(1)) : error;
}

export function serverKnowledge(): Pick<
  DataSource,
  'listCollections' | 'watchCollections' | 'createCollection' | 'watchCollection' | 'uploadDocument'
> {
  return {
    listCollections: readCollections,
    watchCollections(signal) {
      return polled(readCollections, signal);
    },
    async createCollection({ name, description }) {
      const response = await sendSignedIn('/api/collections', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
        body: JSON.stringify({ name, description }),
      }).catch((error: unknown) => {
        throw onTheName(error);
      });
      return collection(await response.json());
    },
    async *watchCollection(id, signal) {
      for await (const view of polled(() => readCollection(id), signal)) {
        yield view;
        if (!view) return;
      }
    },
    async uploadDocument(id, file) {
      // The file itself is the body, so the server can refuse it before reading it all.
      const path = `/api/collections/${encodeURIComponent(id)}/documents`;
      const response = await sendSignedIn(`${path}?name=${encodeURIComponent(file.name)}`, {
        method: 'POST',
        headers: { 'X-CSRF-Token': csrfToken() },
        body: file,
      });
      const sent: { document: ServerDocument; duplicate: boolean } = await response.json();
      return { document: collectionDocument(sent.document), duplicate: sent.duplicate };
    },
  };
}
