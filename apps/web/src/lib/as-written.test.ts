import { describe, expect, it } from 'vitest';
import { asWritten } from './as-written';

describe('untrusted text as written', () => {
  it('shows a character that draws nothing, or reorders a line, by its number', () => {
    const tag = String.fromCodePoint(0xe0061);
    expect(asWritten(`Re\u200Bad\u202E it.${tag}`)).toBe('Re{U+200B}ad{U+202E} it.{U+E0061}');
  });

  it("leaves a conjunct's joiner, an emoji's form, a tab and a line's end as they are", () => {
    const plain = '\u0915\u094D\u200D\u0937 \u26A0\uFE0F\tnext\r\n';
    expect(asWritten(plain)).toBe(plain);
  });
});
