// The accounts on the sign-in tests' throwaway server (e2e/server.ts adds them). Each is an Admin
// except the last, which has no role: it waits for approval. The second one is only for the
// lockout test, so the first never locks.
export const ACCOUNTS = [
  { email: 'ada@example.com', name: 'Ada Lovelace', password: 'correct horse battery staple' },
  { email: 'grace@example.com', name: 'Grace Hopper', password: 'another horse battery staple' },
  {
    email: 'alan@example.com',
    name: 'Alan Turing',
    password: 'a third horse battery staple',
    waiting: true,
  },
];
