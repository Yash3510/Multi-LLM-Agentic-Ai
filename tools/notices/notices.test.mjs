import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterAll, describe, expect, it } from 'vitest';
import { noticesList, noticesText, packageOf, packagesFor, readPackage } from './notices.mjs';

const scratch = mkdtempSync(join(tmpdir(), 'notices-'));
afterAll(() => rmSync(scratch, { recursive: true }));

/** A new folder holding `files` (path to text), for the readers to read. */
function folder(files) {
  const root = mkdtempSync(join(scratch, 'f-'));
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
  return root;
}

const service = (version, source) => ({
  VERSION: `${version[0]}\n${version[1]}\n`,
  SOURCE: `${source}\ncommit 724edf9\narchive ${source}.tar.gz\n`,
  NOTICE: `${version[1]} notice\n`,
  LICENSE: `${version[1]} licence\n`,
});

describe('packageOf', () => {
  it('names the package a bundled module comes from', () => {
    expect(packageOf('/w/apps/web/node_modules/marked/lib/marked.esm.js')).toBe('marked');
    expect(packageOf('/w/node_modules/@phosphor-icons/core/regular/x.svg')).toBe('@phosphor-icons/core');
    expect(packageOf('/w/node_modules/a/node_modules/b/index.js')).toBe('b');
    expect(packageOf('\0virtual:thing')).toBeUndefined();
    expect(packageOf('/w/apps/web/src/lib/ui/markdown.ts')).toBeUndefined();
  });
});

describe('noticesText', () => {
  it('lists each package once, sorted, with its version, licence and full text', () => {
    const text = noticesText([
      { name: 'marked', version: '18.1.1', license: 'MIT', text: 'MIT License\nmarked' },
      { name: 'dompurify', version: '3.4.17', license: 'Apache-2.0', text: 'Apache text' },
    ]);
    expect(text.indexOf('dompurify 3.4.17')).toBeLessThan(text.indexOf('marked 18.1.1'));
    expect(text).toContain('Licence: Apache-2.0\n\nApache text');
    expect(text).toContain('MIT License\nmarked');
  });

  it('says plainly when a package ships no licence file', () => {
    expect(noticesText([{ name: 'x', version: '1.0.0', license: 'MIT', text: '' }])).toContain(
      'No licence file in the package.',
    );
  });
});

describe('readPackage', () => {
  const source = (manifest) =>
    readPackage(
      folder({
        'package.json': JSON.stringify({
          name: 'p',
          version: '1.0.0',
          ...manifest,
        }),
      }),
    ).source;

  it('gives where the source is, from the repository in any of its forms, as an https address', () => {
    expect(
      source({
        repository: {
          type: 'git',
          url: 'git+https://github.com/markedjs/marked.git',
        },
      }),
    ).toBe('https://github.com/markedjs/marked');
    expect(source({ repository: 'git://github.com/cure53/DOMPurify.git' })).toBe(
      'https://github.com/cure53/DOMPurify',
    );
    expect(source({ repository: 'git+ssh://git@github.com/a/b.git' })).toBe(
      'https://github.com/a/b',
    );
    expect(source({ repository: 'git@github.com:a/b.git' })).toBe('https://github.com/a/b');
    expect(source({ repository: 'lukeed/clsx' })).toBe('https://github.com/lukeed/clsx');
    expect(source({ repository: 'github:huntabyte/bits-ui' })).toBe(
      'https://github.com/huntabyte/bits-ui',
    );
    expect(source({ repository: 'gitlab:a/b' })).toBe('https://gitlab.com/a/b');
  });

  it("falls back to the homepage, and gives no source rather than a link that isn't https", () => {
    expect(source({ homepage: 'https://example.org/p#readme' })).toBe(
      'https://example.org/p#readme',
    );
    expect(source({ repository: 'javascript:alert(1)' })).toBeUndefined();
    expect(source({})).toBeUndefined();
  });
});

describe('noticesList', () => {
  const services = folder({
    ...Object.fromEntries(
      Object.entries(
        service(
          ['postgres:18.6-alpine@sha256:77f5', 'PostgreSQL 18.6'],
          'https://github.com/postgres/postgres/tree/REL_18_6',
        ),
      ).map(([file, text]) => [`postgres/${file}`, text]),
    ),
    ...Object.fromEntries(
      Object.entries(
        service(
          ['grafana/grafana:13.2.3@sha256:b28b', 'Grafana 13.2.3 (OSS)'],
          'https://github.com/grafana/grafana/tree/v13.2.3',
        ),
      ).map(([file, text]) => [`grafana/${file}`, text]),
    ),
  });
  const marked = {
    name: 'marked',
    version: '18.1.1',
    license: 'MIT',
    source: 'https://github.com/markedjs/marked',
    text: 'MIT License',
  };
  const dompurify = {
    name: 'dompurify',
    version: '3.4.17',
    license: 'Apache-2.0',
    text: '',
  };

  it('lists each package once, sorted, as imported, then the bundled services', () => {
    expect(noticesList([marked, dompurify, marked], services)).toEqual([
      {
        name: 'dompurify',
        version: '3.4.17',
        licence: 'Apache-2.0',
        use: 'imported',
        text: 'No licence file in the package.',
      },
      {
        name: 'marked',
        version: '18.1.1',
        licence: 'MIT',
        use: 'imported',
        source: 'https://github.com/markedjs/marked',
        text: 'MIT License',
      },
      {
        name: 'Grafana (OSS)',
        version: '13.2.3',
        use: 'service',
        image: 'grafana/grafana:13.2.3@sha256:b28b',
        source: 'https://github.com/grafana/grafana/tree/v13.2.3',
        text: 'Grafana 13.2.3 (OSS) notice\n\nGrafana 13.2.3 (OSS) licence',
      },
      {
        name: 'PostgreSQL',
        version: '18.6',
        use: 'service',
        image: 'postgres:18.6-alpine@sha256:77f5',
        source: 'https://github.com/postgres/postgres/tree/REL_18_6',
        text: 'PostgreSQL 18.6 notice\n\nPostgreSQL 18.6 licence',
      },
    ]);
  });

  it('refuses a build with no packages or no services, so no build ships without its notices', () => {
    expect(() => noticesList([], services)).toThrow('no third-party notices');
    expect(() => noticesList([marked], folder({ 'README.md': 'nothing' }))).toThrow(
      'no third-party notices',
    );
  });
});

describe('packagesFor', () => {
  it('reads each copy the build ships, two versions of one package included', () => {
    const manifest = (name, version) => JSON.stringify({ name, version });
    const app = folder({
      'package.json': JSON.stringify({ dependencies: { a: '2.0.0' } }),
      'node_modules/a/package.json': manifest('a', '2.0.0'),
      'node_modules/b/package.json': manifest('b', '1.0.0'),
      'node_modules/b/node_modules/a/package.json': manifest('a', '1.0.0'),
    });
    const ids = ['b/node_modules/a/index.js', 'b/index.js', 'a/index.js'].map(
      (path) => `${app}/node_modules/${path}`,
    );
    const headings = noticesText(packagesFor(ids, app)).match(/^\S+ \d\S*$/gm);
    expect(headings).toEqual(['a 1.0.0', 'a 2.0.0', 'b 1.0.0']);
  });
});
