// Characters that draw nothing or reorder a line, so a model would read what a person can't see. Left
// alone: tabs, line ends, the joiners Indian scripts need and the two that pick an emoji's form.
const UNSEEN = /(?![\uFE0E\uFE0F\t\n\r\u200C\u200D])[\p{Cc}\p{Default_Ignorable_Code_Point}]/gu;

/** Untrusted text as written, with each character a reader couldn't see shown by its number. */
export const asWritten = (text: string): string =>
  text.replace(
    UNSEEN,
    (one) => `{U+${(one.codePointAt(0) ?? 0).toString(16).toUpperCase().padStart(4, '0')}}`,
  );
