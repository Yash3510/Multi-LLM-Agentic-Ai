// @vitest-environment node
import { deflateRawSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { readSkill } from './skill-install';
import { readZip } from './zip';

const LIMITS = { files: 3, bytes: 1024 * 1024 };

type Made = { path: string; text: string; stored?: boolean; flags?: number; says?: number };

/** A zip of these files, as a zip tool writes it; `says` misstates a file's unpacked size. */
function zipOf(files: Made[], comment = ''): ArrayBuffer {
  const parts: Buffer[] = [];
  const directory: Buffer[] = [];
  let offset = 0;
  for (const { path, text, stored, flags = 0, says } of files) {
    const [name, raw] = [Buffer.from(path), Buffer.from(text)];
    const data = stored ? raw : deflateRawSync(raw);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(name.length, 26);
    const entry = Buffer.alloc(46);
    entry.writeUInt32LE(0x02014b50, 0);
    entry.writeUInt16LE(flags, 8);
    entry.writeUInt16LE(stored ? 0 : 8, 10);
    entry.writeUInt32LE(data.length, 20);
    entry.writeUInt32LE(says ?? raw.length, 24);
    entry.writeUInt16LE(name.length, 28);
    entry.writeUInt32LE(offset, 42);
    parts.push(local, name, data);
    directory.push(entry, name);
    offset += local.length + name.length + data.length;
  }
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(offset, 16);
  end.writeUInt16LE(comment.length, 20);
  return new Uint8Array(Buffer.concat([...parts, ...directory, end, Buffer.from(comment)])).buffer;
}
const read = async (zip: ArrayBuffer) =>
  (await readZip(zip, LIMITS)).map(({ path, bytes }) => [path, new TextDecoder().decode(bytes)]);

describe('reading a zip', () => {
  it('gives each file, stored or deflated, and leaves the folders out', async () => {
    const zip = zipOf(
      [
        { path: 'skill/', text: '', stored: true },
        { path: 'skill/SKILL.md', text: 'Compare. '.repeat(500) },
        { path: 'skill/scripts/a.py', text: 'print(1)', stored: true },
      ],
      'a comment after the end record',
    );
    expect(await read(zip)).toEqual([
      ['skill/SKILL.md', 'Compare. '.repeat(500)],
      ['skill/scripts/a.py', 'print(1)'],
    ]);
  });

  it('gives a skill the same files as its folder would, without what the system added', async () => {
    const own = Array.from({ length: 60 }, (_, n) => `resources/${n}.md`);
    // Finder adds one hidden file for each, which count for nothing.
    const zip = zipOf(
      [...own, 'SKILL.md'].flatMap((path) => [
        { path: `compare-bids/${path}`, text: path },
        { path: `__MACOSX/compare-bids/._${path}`, text: '\u0000' },
      ]),
    );
    const files = await readSkill([new File([zip], 'compare-bids.zip')]);
    // In path order, whatever the zip's own.
    expect(files).toEqual(['SKILL.md', ...own.sort()].map((path) => ({ path, text: path })));
  });

  it('refuses what is not a zip, or is cut short', async () => {
    const broken = "The zip couldn't be read.";
    await expect(read(new TextEncoder().encode('not a zip').buffer)).rejects.toThrow(broken);
    const zip = zipOf([{ path: 'SKILL.md', text: 'Compare. '.repeat(500) }]);
    await expect(read(zip.slice(40))).rejects.toThrow(broken);
  });

  it('refuses a zip with too many files, too much in it, or a password', async () => {
    const many = ['a', 'b', 'c', 'd'].map((path) => ({ path, text: path }));
    await expect(read(zipOf(many))).rejects.toThrow('A skill has up to 3 files.');
    const big = { path: 'a', text: '0'.repeat(LIMITS.bytes + 1) };
    await expect(read(zipOf([big]))).rejects.toThrow('A skill is up to 1 MB unpacked.');
    await expect(read(zipOf([{ path: 'a', text: 'a', flags: 1 }]))).rejects.toThrow(
      'The zip is locked with a password.',
    );
  });

  it('stops unpacking a file that turns out larger than the zip says', async () => {
    const bomb = { path: 'a', text: '0'.repeat(LIMITS.bytes * 4), says: 10 };
    await expect(read(zipOf([bomb]))).rejects.toThrow("The zip couldn't be read.");
  });
});
