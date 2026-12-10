import { render } from '@testing-library/svelte';
import { encode } from 'uqr';
import { describe, expect, it } from 'vitest';
import QrCode from './QrCode.svelte';

describe('QrCode', () => {
  it('draws every dark module of the code, inside a quiet zone of four, as one image', () => {
    const value = `https://4ce.example/verify/${'0604685d'.repeat(8)}?at=1042`;
    const { getByRole, container } = render(QrCode, {
      props: { value, label: "QR code for this record's verification page" },
    });
    const image = getByRole('img', { name: "QR code for this record's verification page" });
    const code = encode(value, { ecc: 'M', border: 4 });
    // The quiet zone is part of the code's grid: four light rows on top, so the top-left finder
    // pattern's first dark module sits at (4, 4).
    expect(code.data.slice(0, 4).flat().some(Boolean)).toBe(false);
    expect(image.getAttribute('viewBox')).toBe(`0 0 ${code.size} ${code.size}`);
    const path = container.querySelector('path')?.getAttribute('d') ?? '';
    expect(path.startsWith('M4 4h1v1h-1z')).toBe(true);
    expect(path.match(/M/g)?.length).toBe(code.data.flat().filter(Boolean).length);
    expect(image.children).toHaveLength(2);
  });
});
