// Reads the files out of a zip in the browser, for the fake's skill installer (WP-SK-05, part 7);
// the real installer runs on the server (WP-SK-02). It takes stored and deflated files, and checks
// the count and each declared size before unpacking and again while it does, so a small zip can't
// unpack into a huge one.

export interface ZipFile {
  path: string;
  bytes: Uint8Array<ArrayBuffer>;
}

const END = 0x06054b50;
const ENTRY = 0x02014b50;
const BROKEN = "The zip couldn't be read.";

async function inflate(packed: Uint8Array<ArrayBuffer>, size: number) {
  const stream = new DecompressionStream('deflate-raw');
  const writer = stream.writable.getWriter();
  // A broken stream fails the read below too, which reports it.
  void writer.write(packed).catch(() => {});
  void writer.close().catch(() => {});
  const reader = stream.readable.getReader();
  const out = new Uint8Array(size);
  let at = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    if (at + value.length > size) {
      await reader.cancel();
      throw new Error(BROKEN);
    }
    out.set(value, at);
    at += value.length;
  }
  if (at !== size) throw new Error(BROKEN);
  return out;
}

/** The files in a zip within these limits; those that aren't `wanted` are left out, uncounted. */
export async function readZip(
  zip: ArrayBuffer,
  limits: { files: number; bytes: number },
  wanted: (path: string) => boolean = () => true,
): Promise<ZipFile[]> {
  const view = new DataView(zip);
  // The end record is the last 22 bytes, or sits before a comment of up to 64 KB.
  let end = zip.byteLength - 22;
  const first = Math.max(0, end - 0xffff);
  while (end >= first && view.getUint32(end, true) !== END) end -= 1;
  if (end < first) throw new Error(BROKEN);
  const count = view.getUint16(end + 10, true);
  const files: ZipFile[] = [];
  let total = 0;
  try {
    let at = view.getUint32(end + 16, true);
    for (let index = 0; index < count; index += 1) {
      if (view.getUint32(at, true) !== ENTRY) throw new Error(BROKEN);
      const [flags, method] = [view.getUint16(at + 8, true), view.getUint16(at + 10, true)];
      const [packed, size] = [view.getUint32(at + 20, true), view.getUint32(at + 24, true)];
      const name = view.getUint16(at + 28, true);
      const path = new TextDecoder().decode(new Uint8Array(zip, at + 46, name));
      const local = view.getUint32(at + 42, true);
      at += 46 + name + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
      if (path.endsWith('/') || !wanted(path)) continue; // a folder, or a file to leave out
      if (flags & 1) throw new Error('The zip is locked with a password.');
      total += size;
      if (files.length === limits.files)
        throw new Error(`A skill has up to ${limits.files} files.`);
      if (total > limits.bytes)
        throw new Error(`A skill is up to ${limits.bytes / 1024 / 1024} MB unpacked.`);
      const start =
        local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      const bytes = new Uint8Array(zip, start, packed);
      if (method !== 0 && method !== 8) throw new Error(BROKEN);
      files.push({ path, bytes: method === 0 ? bytes.slice() : await inflate(bytes, size) });
    }
  } catch (error) {
    // An offset outside the file, or a stream that isn't deflate.
    if (error instanceof RangeError || error instanceof TypeError)
      throw new Error(BROKEN, { cause: error });
    throw error;
  }
  return files;
}
