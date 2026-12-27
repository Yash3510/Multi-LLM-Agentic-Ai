// A throwaway 4CE server for the sign-in and first-run tests, started the repo's own way: `uv run
// fource-server migrate`, then `serve`, as `just dev` does. Usage: node e2e/server.ts PORT, with the
// accounts as JSON in E2E_ACCOUNTS. With E2E_SETUP_CODE_FILE set, it also writes the setup code
// there. Set that only with no accounts ('[]'): the code is written before the accounts are added,
// and once one exists setup is closed and the code is no use. It runs in a new temporary folder on a
// fresh SQLite database with a random secret, and drops the caller's FOURCE_* variables, so no
// developer .env or database is touched. Its model server is a stand-in this file serves.
import { spawn, spawnSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

// The accounts are added in Python, as apps/server/tests/test_smoke.py does, because
// `fource-server create-user` reads its password from the console, which a test can't type into.
const ADD_ACCOUNTS = `
import asyncio, json, os
from fource.db import Database
from fource.identity import Role, create_user

async def add():
    database = Database(os.environ['FOURCE_DATABASE_URL'])
    try:
        org_id = await database.org_id('default')
        async with database.org_session(org_id) as session:
            for one in json.loads(os.environ['E2E_ACCOUNTS']):
                roles = [Role(name) for name in one.get('roles', ['Admin'])]
                await create_user(session, email=one['email'], password=one['password'],
                                  roles=roles, display_name=one['name'])
    finally:
        await database.dispose()

asyncio.run(add())
`;

const port = process.argv[2] ?? '4312';
const folder = mkdtempSync(join(tmpdir(), '4ce-e2e-'));
const env = {
  ...Object.fromEntries(
    Object.entries(process.env).filter(([name]) => !name.startsWith('FOURCE_')),
  ),
  FOURCE_SECRET_KEY: randomBytes(32).toString('hex'),
  FOURCE_DATABASE_URL: `sqlite+aiosqlite:///${join(folder, 'e2e.db').replaceAll('\\', '/')}`,
  // Every test comes from the same address, which sign-in, setup and sign-up count together.
  FOURCE_SIGNIN_ATTEMPTS_PER_MINUTE: '600',
  // Small, so the collections test can go over it without sending 50 MB.
  FOURCE_KNOWLEDGE_MAX_FILE_MB: '1',
};
const uv = ['run', '--project', resolve(import.meta.dirname, '../../..')];

// Runs one command to its end, stopping here if it fails. A piped stdout is returned, not shown.
function run(step: string[], stdout: 'inherit' | 'pipe' = 'inherit') {
  const done = spawnSync('uv', [...uv, ...step], {
    cwd: folder,
    env,
    stdio: ['inherit', stdout, 'inherit'],
    encoding: 'utf8',
  });
  if (done.status !== 0) process.exit(done.status ?? 1);
  return done.stdout;
}

run(['fource-server', 'migrate']);
const codeFile = process.env.E2E_SETUP_CODE_FILE;
if (codeFile) {
  // The code goes to the file only: never to the test run's output.
  mkdirSync(dirname(codeFile), { recursive: true });
  writeFileSync(codeFile, run(['fource-server', 'setup-code'], 'pipe'));
}
run(['python', '-c', ADD_ACCOUNTS]);

// A model server in LM Studio's shape, one of the kinds that says which models only embed, so the
// server has a chat model to list and an embedding model to leave out. No model is ever called.
const MODELS = [
  { key: 'chat-model', type: 'llm', loaded_instances: [] },
  { key: 'embed-model', type: 'embedding', loaded_instances: [] },
];
const LISTS: Record<string, unknown> = {
  '/v1/models': { data: MODELS.map(({ key }) => ({ id: key })) },
  '/api/v1/models': { models: MODELS },
};
const modelServer = createServer((request, response) => {
  const list = LISTS[request.url ?? ''];
  response.writeHead(list ? 200 : 404, { 'Content-Type': 'application/json' });
  response.end(JSON.stringify(list ?? {}));
});
await new Promise<void>((listening) => modelServer.listen(0, '127.0.0.1', listening));
const modelPort = (modelServer.address() as AddressInfo).port;

const server = spawn('uv', [...uv, 'fource-server', 'serve', '--port', port], {
  cwd: folder,
  env: { ...env, FOURCE_MODEL_SERVER_URL: `http://127.0.0.1:${modelPort}/v1` },
  stdio: 'inherit',
});
for (const signal of ['SIGINT', 'SIGTERM'] as const) process.on(signal, () => server.kill(signal));
server.on('exit', (code) => process.exit(code ?? 1));
