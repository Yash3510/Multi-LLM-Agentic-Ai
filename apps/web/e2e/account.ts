import { resolve } from 'node:path';

// Where the empty server's setup code goes, for the first-run tests (e2e/server.ts writes it). It is
// in test-results, which Playwright empties before it starts the servers, so no old code is read.
export const SETUP_CODE_FILE = resolve(import.meta.dirname, '../test-results/setup-code');

// The accounts on the sign-in tests' throwaway server (e2e/server.ts adds them), each an Admin
// unless it lists its roles: the third has none, so it waits for approval, and the last, whose email
// is long, is a Skill Approver alone. The second one is only for the lockout test, so the first
// never locks.
export const ACCOUNTS: { email: string; name: string; password: string; roles?: string[] }[] = [
  { email: 'ada@example.com', name: 'Ada Lovelace', password: 'correct horse battery staple' },
  { email: 'grace@example.com', name: 'Grace Hopper', password: 'another horse battery staple' },
  {
    email: 'alan@example.com',
    name: 'Alan Turing',
    password: 'a third horse battery staple',
    roles: [],
  },
  {
    email: 'katherine.johnson@flight-research-division.example.com',
    name: 'Katherine Johnson',
    password: 'a sixth horse battery staple',
    roles: ['Skill Approver'],
  },
];
