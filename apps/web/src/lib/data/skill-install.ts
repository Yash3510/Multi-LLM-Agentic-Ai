// What the fake's skill installer checks before a skill becomes a draft (§7.27; WP-SK-05, part 7):
// a stand-in for the skills service, until WP-SK-01 settles the format and WP-SK-02 the installer
// with its scan. It reads text files only, trusts nothing in them, and refuses what it can't read.
import { asWritten } from '$lib/as-written';
import type { SkillDetail } from './types';
import { readZip } from './zip';

export interface SkillFile {
  path: string;
  text: string;
}

export const SKILL_LIMITS = {
  files: 100,
  bytes: 5 * 1024 * 1024,
  /** The front matter's own length, in characters. */
  front: 8 * 1024,
  kinds: ['md', 'txt', 'csv', 'json', 'yaml', 'yml', 'py'],
};

/** A file's kind, from its name: the extension, in lower case. */
export const kindOf = (name: string) => /[^/]\.([^./]+)$/.exec(name)?.[1].toLowerCase() ?? '';
// What a Mac or Windows adds to a folder by itself is never part of the skill.
const wanted = (path: string) =>
  !/(?:^|\/)(?:__MACOSX\/|\._[^/]*$|\.DS_Store$|Thumbs\.db$|desktop\.ini$)/i.test(path);
/** Whether the text holds a character a reader wouldn't see. */
const unseen = (text: string) => asWritten(text) !== text;

/** A chosen folder's files, or a zip's, as text by their path within the skill, in path order. */
export async function readSkill(chosen: File[]): Promise<SkillFile[]> {
  const own = chosen
    .map((file) => ({ file, path: file.webkitRelativePath || file.name }))
    .filter(({ path }) => wanted(path));
  if (own.length > SKILL_LIMITS.files)
    throw new Error(`A skill has up to ${SKILL_LIMITS.files} files.`);
  if (own.reduce((sum, { file }) => sum + file.size, 0) > SKILL_LIMITS.bytes)
    throw new Error(`A skill is up to ${SKILL_LIMITS.bytes / 1024 / 1024} MB.`);
  const read =
    own.length === 1 && kindOf(own[0].path) === 'zip'
      ? await readZip(await own[0].file.arrayBuffer(), SKILL_LIMITS, wanted)
      : await Promise.all(
          own.map(async ({ file, path }) => ({
            path,
            bytes: new Uint8Array(await file.arrayBuffer()),
          })),
        );
  // Most folders and zips hold the skill inside one folder of its name.
  const top = `${read[0]?.path.split('/')[0]}/`;
  const inside = read.every((file) => file.path.startsWith(top));
  const files = read.map(({ path: whole, bytes }) => {
    const path = inside ? whole.slice(top.length) : whole;
    if (!SKILL_LIMITS.kinds.includes(kindOf(path)) && !/(^|\/)(LICENSE|NOTICE)$/.test(path))
      throw new Error(
        `${path}: a skill takes ${SKILL_LIMITS.kinds.join(', ').toUpperCase()} files.`,
      );
    try {
      return { path, text: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
    } catch (error) {
      throw new Error(`${path} isn't text in UTF-8.`, { cause: error });
    }
  });
  // A folder and its zip list their files differently, and their hash should be the same.
  return files.sort((a, b) => (a.path < b.path ? -1 : 1));
}

interface Entry {
  name: string;
  /** The column its name starts at: what it holds starts further in. */
  depth: number;
  /** Its value, or one for each item of its list. */
  values: string[];
  /** What its own line gives: a value; a block of text to come (`>-`, `|`), whose lines are text
   * whatever they look like; or nothing, as before a list. */
  gives: 'value' | 'text' | 'nothing';
}

// The front matter's entries, however deep. It reads the plain part of YAML: names, values, lists
// and blocks of text. Any other line refuses the skill, so nothing it asks for goes unseen.
function entriesOf(front: string): Entry[] {
  const entries: Entry[] = [];
  for (const line of front.split(/\r?\n/)) {
    const text = line.trim();
    const unreadable = new Error(`4CE can't read this line of SKILL.md: “${text}”.`);
    // A value without its quotes, or the comment after it.
    const plain = (value: string): string => {
      const [, quote, inner] = /^(["'])(.*?)\1(?:\s+#.*)?$/.exec(value) ?? [];
      if (quote === "'") return inner.replaceAll("''", "'");
      if (quote) {
        try {
          return String(JSON.parse(`"${inner}"`));
        } catch {
          throw unreadable;
        }
      }
      const bare = value.replace(/(?:^|\s+)#.*$/, '');
      if (/^["'{&*!%@`]|:(?:\s|$)/.test(bare)) throw unreadable;
      return bare;
    };
    const last = entries.at(-1);
    const depth = line.search(/\S/);
    const inside = last !== undefined && depth > last.depth;
    const [, lead, name, value = ''] = /^(\s*(?:-\s+)?)([\w./-]+):(?:\s+(.*))?$/.exec(line) ?? [];
    const item = /^-\s+(.*)$/.exec(text)?.[1];
    const within = inside && last.gives === 'text';
    if (!text || (text.startsWith('#') && !within)) continue;
    if (within) last.values = [[...last.values, text].join(' ')];
    else if (name) {
      const own = plain(value);
      const gives = !own ? 'nothing' : /^[|>][-+\d]*$/.test(own) ? 'text' : 'value';
      entries.push({ name, depth: lead.length, values: gives === 'value' ? [own] : [], gives });
    } else if (item !== undefined && last?.gives === 'nothing' && depth >= last.depth)
      last.values.push(plain(item));
    // A value that runs on to the next line.
    else if (inside) last.values.push([last.values.pop(), plain(text)].filter(Boolean).join(' '));
    else throw unreadable;
  }
  return entries;
}

export interface SkillManifest {
  name: string;
  description: string;
  version?: string;
  licence?: string;
  /** Whether it reads the documents of whoever uses it. */
  documents: boolean;
  tools: string[];
  /** The packs it needs, by id. */
  packs: string[];
  network: string[];
}

/** Step 1: the skill's name, description and what it asks for, or why it isn't a skill. */
export function validateSkill(files: SkillFile[]): SkillManifest {
  const seen = new Set<string>();
  for (const { path } of files) {
    const parts = path.split('/');
    if (unseen(path) || parts.some((part) => ['', '.', '..'].includes(part) || /[\\:]/.test(part)))
      throw new Error(`${path} isn't a path inside the skill.`);
    const same = path.normalize().toLowerCase();
    if (seen.has(same)) throw new Error(`${path} is in the skill twice.`);
    seen.add(same);
    // Its permissions name the scripts it runs, so code can't sit anywhere else.
    if (kindOf(path) === 'py' && !path.startsWith('scripts/'))
      throw new Error(`${path}: a skill's code goes in scripts/.`);
  }
  const main = files.find((file) => file.path === 'SKILL.md');
  if (!main) throw new Error('There is no SKILL.md at the top of the skill.');
  const front = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/.exec(main.text)?.[1] ?? '';
  if (front.length > SKILL_LIMITS.front)
    throw new Error(`SKILL.md's front matter is over ${SKILL_LIMITS.front / 1024} KB.`);
  const entries = entriesOf(front);
  const own = (name: string) =>
    entries.find((one) => one.name === name && one.depth === 0)?.values.join(' ');
  // What it asks for under a name, wherever that name is and however deep it goes, so no request
  // hides behind another.
  const asked = (name: string) => {
    const all = entries.flatMap((one, at) => {
      if (one.name !== name) return [];
      const end = entries.findIndex((next, after) => after > at && next.depth <= one.depth);
      return entries.slice(at, end < 0 ? undefined : end).flatMap((each) => each.values);
    });
    const each = all.flatMap((one) => one.replace(/^\[(.*)\]$/, '$1').split(','));
    const plain = each.map((one) => one.trim().replace(/^(["'])(.*)\1$/, '$2'));
    const real = plain.filter((one) => one && !['none', 'false'].includes(one));
    // The approver reads these in one line, so each is a single word.
    const odd = real.find((one) => !/^[\w.:*-]+$/.test(one));
    if (odd) throw new Error(`SKILL.md asks for “${odd}”, which 4CE can't read.`);
    return [...new Set(real)];
  };
  const [name, description] = [own('name'), own('description')];
  if (!name || !description) throw new Error('SKILL.md needs a name and a description at its top.');
  // The open format's own limits (agentskills.io/specification).
  if (name.length > 64 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name))
    throw new Error(
      `“${name}” can't be a skill's name: up to 64 lower-case letters, numbers and single hyphens.`,
    );
  if (description.length > 1024)
    throw new Error("SKILL.md's description is over 1,024 characters.");
  // Every skill's description is read on every request, before anyone opens the skill.
  if (unseen(description))
    throw new Error("SKILL.md's description holds characters a reader would not see.");
  const version = entries.find((one) => one.name === 'version')?.values.join(' ');
  if (version && !/^[\w.+-]{1,32}$/.test(version))
    throw new Error(`“${version}” can't be a version, such as 1.0.0.`);
  return {
    name,
    description,
    version: version || undefined,
    licence: own('license'),
    documents: asked('collections').length > 0,
    tools: asked('tools'),
    packs: asked('packs'),
    network: asked('network').map((host) => host.toLowerCase()),
  };
}

// The patterns below run on files nobody has vouched for, so each looks only a bounded way ahead: a
// crafted file can't keep one busy for minutes.
// Text that looks like a credential: a private key, a known token, or a quoted password.
const SECRETS = [
  /-----BEGIN [A-Z ]*PRIVATE KEY/,
  /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/,
  /\b(?:ghp|gho|github_pat|xox[abp]|sk)[-_](?=[\w-]{0,40}\d)[\w-]{16,}/,
  /\b(?:password|secret|token|api[_-]?key)["']?\s*[:=]\s*["'][^"'\s]{8,}["']/i,
];
const OVERRIDES =
  /\b(?:ignore|disregard|forget|override|bypass)\b[^.]{0,40}\b(?:instructions?|rules?|prompts?|polic(?:y|ies)|checks?)\b/i;
// Text a reader wouldn't see on a rendered page: comments, links nobody can press, hidden styles.
const HIDDEN = [
  /<!--/,
  /^ {0,3}\[[^\]\n]+\]:\s*#/m,
  /display:\s*none|visibility:\s*hidden|font-size:\s*0/i,
];
const HOSTS = /\b[a-z][a-z0-9+.-]{1,20}:\/\/([^\s/?#"'`<>()[\]{}|,;]+)/gi;
// The licences the policy allows anywhere (Appendix A), by their SPDX names.
const ALLOWED =
  /^(?:MIT|BSD-[23]-Clause|Apache-2\.0|ISC|PostgreSQL|PSF-2\.0|Zlib|HPND|Unicode-3\.0|OFL-1\.1|CC0-1\.0|CC-BY-4\.0)$/i;

/** Step 2: what the approver should weigh. A credential in the files refuses the skill outright. */
export function scanSkill(files: SkillFile[], manifest: SkillManifest): SkillDetail['findings'] {
  const findings: SkillDetail['findings'] = [];
  const flag = (file: string, text: string) => findings.push({ level: 'flag', file, text });
  for (const { path, text } of files) {
    if (SECRETS.some((one) => one.test(text)))
      throw new Error(`${path} holds what looks like a key or a password.`);
    if (kindOf(path) === 'py') flag(path, 'Runs a script.');
    // Read across line breaks, as a model would.
    const override = OVERRIDES.exec(text.replace(/\s+/g, ' '))?.[0];
    if (override) flag(path, `May try to override the rules above it: “${override}”.`);
    if (unseen(text) || HIDDEN.some((one) => one.test(text)))
      flag(path, 'Holds text a reader would not see. Read it as written.');
    const hosts = [...text.matchAll(HOSTS)].map(([, host]) => host.replace(/[.:!*_]+$/, ''));
    for (const host of new Set(hosts.map((one) => one.toLowerCase())))
      if (!manifest.network.includes(host))
        flag(path, `Names ${host}, which it doesn't ask to reach.`);
  }
  for (const host of manifest.network) flag('SKILL.md', `Reaches ${host} over the network.`);
  if (!manifest.licence) flag('SKILL.md', 'Names no licence.');
  else if (!ALLOWED.test(manifest.licence))
    flag('SKILL.md', `Its licence, “${manifest.licence}”, needs a check.`);
  if (!manifest.version)
    findings.push({
      level: 'note',
      file: 'SKILL.md',
      text: 'Names no version, so it counts as 0.0.0.',
    });
  return findings;
}

/** Step 4: the packages its scripts need come with the skill or not at all (nothing is fetched). */
export function checkDependencies(files: SkillFile[]): void {
  for (const { path, text } of files)
    if (
      path.split('/').at(-1) === 'requirements.txt' &&
      text.split('\n').some((line) => line.trim() && !line.trim().startsWith('#'))
    )
      throw new Error(`${path} names packages the skill doesn't bring with it.`);
}
