// A document's size as Knowledge and its file cards write it.
const SIZE_UNITS = ['B', 'KB', 'MB', 'GB', 'TB'];

/** A document's size: steps of 1024, always one decimal ("2.0 KB"), zero as "0 B". */
export function fileSize(bytes: number): string {
  if (bytes === 0) return '0 B';
  let size = bytes;
  let unit = 0;
  while (size >= 1024 && unit < SIZE_UNITS.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${size.toFixed(1)} ${SIZE_UNITS[unit]}`;
}
