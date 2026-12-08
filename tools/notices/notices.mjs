// Third-party notices for the built web app: from the packages that actually ship in the bundle
// (its modules and assets), each one's licence text for THIRD-PARTY-NOTICES.txt beside the app
// (the Vite plugin in apps/web/vite.config.ts writes it). MIT, Apache-2.0 and OFL all ask for
// their notice to travel with the copies; a package's own header comment is not always kept by
// the minifier.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const MARK = '/node_modules/';
const NO_FILE = 'No licence file in the package.';
// npm's shorthands for a repository: `user/repo` is on GitHub.
const HOSTS = { github: 'github.com', gitlab: 'gitlab.com', bitbucket: 'bitbucket.org' };

/** @typedef {{ name: string, version: string, license: string, source?: string, text: string }} Package */

/**
 * The package a module or asset path belongs to, or undefined for the app's own files.
 * @param {string} id
 * @returns {string | undefined}
 */
export function packageOf(id) {
  const path = id.replaceAll('\\', '/');
  const at = path.lastIndexOf(MARK);
  if (path.startsWith('\0') || at < 0) return undefined;
  const parts = path.slice(at + MARK.length).split('/');
  return parts[0].startsWith('@') ? `${parts[0]}/${parts[1]}` : parts[0];
}

/** @param {string} id @param {string} name */
function rootOf(id, name) {
  const path = id.replaceAll('\\', '/');
  return path.slice(0, path.lastIndexOf(MARK) + MARK.length) + name;
}

/**
 * Where a package's source is, as an https address: its repository, in any of the forms npm
 * accepts, or else its homepage. Anything else gives none, as the page shows it as a link.
 * @param {{ repository?: string | { url?: string }, homepage?: string }} manifest
 */
function sourceOf({ repository, homepage }) {
  const repo = (typeof repository === 'string' ? repository : repository?.url) ?? '';
  const short = /^(?:(github|gitlab|bitbucket):)?([\w.-]+\/[\w.-]+)$/.exec(repo);
  const url = short
    ? `https://${HOSTS[/** @type {keyof typeof HOSTS} */ (short[1] ?? 'github')]}/${short[2]}`
    : repo
        .replace(/^git\+/, '')
        .replace(/^(?:git|ssh|http):\/\/(?:git@)?/, 'https://')
        .replace(/^git@([^:/]+):/, 'https://$1/');
  return [url, homepage]
    .find((link) => typeof link === 'string' && /^https:\/\/[^\s"'<>]+$/.test(link))
    ?.replace(/\.git$/, '');
}

/**
 * A package's name, version, declared licence, source and the text of its licence file.
 * @param {string} root
 * @returns {Package}
 */
export function readPackage(root) {
  const manifest = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'));
  const file = readdirSync(root).find((entry) => /^(licen[cs]e|copying)(\.|$)/i.test(entry));
  return {
    name: manifest.name,
    version: manifest.version,
    license: manifest.license ?? 'unknown',
    source: sourceOf(manifest),
    text: file ? readFileSync(join(root, file), 'utf8').trim() : '',
  };
}

/** @template {{ name: string, version: string }} T @param {T[]} entries each version once, sorted */
const unique = (entries) =>
  [...new Map(entries.map((entry) => [`${entry.name}@${entry.version}`, entry])).values()].sort(
    (a, b) =>
      a.name.localeCompare(b.name) || a.version.localeCompare(b.version, 'en', { numeric: true }),
  );

/** @param {Package[]} packages */
export function noticesText(packages) {
  const sections = unique(packages).map(
    ({ name, version, license, text }) =>
      `${name} ${version}\nLicence: ${license}\n\n${text || NO_FILE}`,
  );
  return `Third-party notices for the 4CE web app.\n\n${sections.join(`\n\n${'-'.repeat(72)}\n\n`)}\n`;
}

/**
 * The packages a build ships: `ids` are its module ids and asset source paths, `root` the app
 * folder (its runtime dependencies cover fonts and other assets), and `include` names packages
 * whose content a generator copies into the source.
 * @param {Iterable<string>} ids
 * @param {string} root
 * @param {string[]} [include]
 * @returns {Package[]}
 */
export function packagesFor(ids, root, include = []) {
  // Each copy by its folder: a bundle can ship two versions of one package, each with its notice.
  /** @type {Set<string>} */
  const roots = new Set();
  for (const id of ids) {
    const name = packageOf(id);
    if (name) roots.add(rootOf(id, name));
  }
  const manifest = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'));
  for (const name of [...Object.keys(manifest.dependencies ?? {}), ...include])
    roots.add(join(root, 'node_modules', name));
  return [...roots].filter((dir) => existsSync(join(dir, 'package.json'))).map(readPackage);
}
