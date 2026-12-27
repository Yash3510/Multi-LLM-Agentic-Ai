// @vitest-environment node
// The dev server's /api proxy (vite.config.ts), run against a stand-in for the server it names.
import { createServer as createTarget } from 'node:http';
import type { AddressInfo } from 'node:net';
import { join } from 'node:path';
import { createServer, loadConfigFromFile } from 'vite';
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => vi.unstubAllEnvs());

it("sends the target's own name as Host, which TLS and name-based routing need", async () => {
  const target = createTarget((request, response) => response.end(request.headers.host));
  await new Promise<void>((listening) => target.listen(0, '127.0.0.1', listening));
  const host = `127.0.0.1:${(target.address() as AddressInfo).port}`;
  vi.stubEnv('API_TARGET', `http://${host}`);
  // A test run gets no proxy, so the config is read as `just dev` reads it.
  vi.stubEnv('VITEST', '');
  const loaded = await loadConfigFromFile(
    { command: 'serve', mode: 'development' },
    join(import.meta.dirname, '../vite.config.ts'),
  );
  const dev = await createServer({
    configFile: false,
    logLevel: 'silent',
    server: { host: '127.0.0.1', port: 0, proxy: loaded?.config.server?.proxy },
  });
  try {
    await dev.listen();
    const { port } = dev.httpServer?.address() as AddressInfo;
    const answer = await fetch(`http://127.0.0.1:${port}/api/health`);
    expect(await answer.text()).toBe(host);
  } finally {
    await dev.close();
    target.close();
  }
});
