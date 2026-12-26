import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { svelteTesting } from '@testing-library/svelte/vite';
import { searchForWorkspaceRoot, type Plugin, type ProxyOptions } from 'vite';
import { defineConfig } from 'vitest/config';
import { Agent as HttpAgent } from 'node:http';
import { Agent as HttpsAgent } from 'node:https';
import { join } from 'node:path';
import { noticesList, noticesText, packagesFor } from '../../tools/notices/notices.mjs';

const testing = !!process.env.VITEST;
const services = join(import.meta.dirname, '../../deploy/third-party');
const list = 'third-party-notices.json';

// Writes the licence text of every package the build ships to THIRD-PARTY-NOTICES.txt, and those
// packages with the bundled services to third-party-notices.json for the notices page. The dev
// server has no bundle, so it serves the list from the app's own dependencies.
const thirdPartyNotices = (include: string[]): Plugin => ({
  name: '4ce-third-party-notices',
  configureServer(server) {
    server.middlewares.use(`/${list}`, (_request, response) => {
      const packages = packagesFor([], import.meta.dirname, include);
      response.setHeader('Content-Type', 'application/json');
      response.end(JSON.stringify(noticesList(packages, services)));
    });
  },
  generateBundle(_options, bundle) {
    const ids = Object.values(bundle).flatMap((item) =>
      item.type === 'chunk' ? item.moduleIds : item.originalFileNames,
    );
    const packages = packagesFor(ids, import.meta.dirname, include);
    this.emitFile({
      type: 'asset',
      fileName: 'THIRD-PARTY-NOTICES.txt',
      source: noticesText(packages),
    });
    this.emitFile({
      type: 'asset',
      fileName: list,
      source: JSON.stringify(noticesList(packages, services)),
    });
  },
});

// The server is sent its own name as Host, not the dev server's: TLS and name-based routing pick
// by it. The 4CE server refuses an upload from its name or length before it has the body, and a
// browser reads an answer only once it has sent everything. So the proxy reads the rest and drops
// it. Its own agent makes it pass the browser's keep-alive on: asked to close, the server resets
// the connection mid-upload and the answer can be lost.
const target = process.env.API_TARGET || 'http://127.0.0.1:8000';
const api: ProxyOptions = {
  target,
  changeOrigin: true,
  agent: new (target.startsWith('https:') ? HttpsAgent : HttpAgent)(),
  configure: (proxy) => {
    proxy.on('proxyReq', (sent, request) => {
      sent.on('response', (answer) => {
        if (request.complete) return;
        request.unpipe();
        request.resume();
        // What was never sent stays unsent: let the connection to the server go.
        answer.on('end', () => sent.destroy());
      });
    });
  },
};

export default defineConfig({
  plugins: [
    tailwindcss(),
    sveltekit(),
    svelteTesting(),
    // The icon paths are generated from @phosphor-icons/core into the source, so it is named here.
    thirdPartyNotices(['@phosphor-icons/core']),
  ],
  // Vite 8 drops legal comments when it minifies; keep them so third-party notices (the Phosphor
  // MIT licence on the icon table) ship in the built app.
  build: { rolldownOptions: { output: { comments: { legal: true } } } },
  // Component tests mount real Svelte components, so they need Svelte's browser build.
  resolve: testing ? { conditions: ['browser'] } : undefined,
  // The repo tools' own tests (tools/*) sit outside this app; only the test run may read them.
  // Otherwise dev and preview send /api to the 4CE server (`just dev`), so the browser sees one
  // origin as it will in production (ADR-0035 §2); API_TARGET names another server.
  server: testing
    ? { fs: { allow: [searchForWorkspaceRoot(process.cwd()), '../../tools'] } }
    : { proxy: { '/api': api } },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts', '../../tools/**/*.test.mjs'],
  },
});
