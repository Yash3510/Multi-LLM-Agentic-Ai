// The one place screens get data from. Today it is the fake replay, with first-run setup, sign-up,
// sign-in, the session, sign-out, access roles, the sign-up switch, the base models and collections
// from the 4CE server in a dev build (source.ts); the server takes over the rest here, screen by
// screen, behind the same DataSource contract (docs/architecture/web-data-contract.md).
import { chooseSource } from './source';
import type { DataSource } from './types';

export const data: DataSource = chooseSource({
  production: import.meta.env.PROD,
  demo: import.meta.env.VITE_4CE_DEMO === '1',
});

export { FieldError } from './errors';
export { ServerError, sessionEvents } from './server';
export type * from './types';
