// Answer markdown to safe HTML (chat-messages look §5): marked parses GitHub-flavoured markdown,
// DOMPurify removes anything that could run (scripts, event handlers, javascript: links) or that
// the browser would fetch. Links open in a new tab without handing over the opener.
import DOMPurify from 'dompurify';
import { Marked, type TokenizerAndRendererExtension } from 'marked';
import { asWritten } from '$lib/as-written';
import type { Source } from '$lib/data';

// The sources of the answer being rendered; set per call, read by the citation extension.
let current: Source[] = [];

/** A chip's label (own-4ce look S14): over 30 characters, the first 15, dots, the last 10. */
export const chipLabel = (title: string) =>
  title.length > 30 ? `${title.slice(0, 15)}...${title.slice(-10)}` : title;

const escape = (text: string) =>
  text.replace(
    /[&<>"]/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[char] ?? char,
  );

// [n] becomes an evidence chip for source n, outside code and only when that source exists.
const citation: TokenizerAndRendererExtension = {
  name: 'citation',
  level: 'inline',
  start: (src) => src.match(/\[\d+\]/)?.index,
  tokenizer(src) {
    const match = /^\[(\d+)\](?!\()/.exec(src);
    const source = match && current.find((item) => item.index === Number(match[1]));
    if (match && source) return { type: 'citation', raw: match[0], source };
    return undefined;
  },
  renderer(token) {
    const source: Source = token.source;
    const name = escape(source.title);
    return `<button type="button" class="chip" data-source="${source.index}" title="View source: ${name}" aria-label="View source: ${name}">${escape(chipLabel(source.title))}</button>`;
  },
};

const marked = new Marked({ gfm: true, breaks: false, extensions: [citation] });

const purify = DOMPurify();
purify.addHook('afterSanitizeAttributes', (node) => {
  if (node.tagName === 'A' && node.hasAttribute('href')) {
    node.setAttribute('target', '_blank');
    node.setAttribute('rel', 'noopener noreferrer');
  }
});
// An image is never drawn, because fetching it would tell its host that the answer is being read. A
// link to it takes its place, which DOMPurify's walk comes to next and checks like any other.
purify.addHook('uponSanitizeElement', (node) => {
  if (!(node instanceof HTMLImageElement)) return;
  const name = node.alt || node.title;
  const words = name ? `Image: ${name}` : 'Image';
  const address = node.getAttribute('src');
  // With no address, or inside a link already, the words are enough.
  if (!address || node.closest('a')) {
    node.replaceWith(words);
    return;
  }
  const link = document.createElement('a');
  link.setAttribute('href', address);
  link.textContent = words;
  node.replaceWith(link);
});

// What an answer may hold: what markdown makes, the tags that change how a line reads (powers,
// struck-out text, blocks of their own) and our chips. The only address on it is a link's, which
// goes nowhere until it's pressed, so no other host learns that an answer is being read. Any other
// tag goes and its text stays.
const ANSWER = {
  ALLOWED_TAGS: (
    'h1 h2 h3 h4 h5 h6 p div br hr blockquote pre code strong em del s sup sub ul ol li a ' +
    'table caption thead tbody tfoot tr th td input button'
  ).split(' '),
  ALLOWED_ATTR:
    'href title start align colspan rowspan type checked disabled class data-source'.split(' '),
  ALLOW_DATA_ATTR: false,
};

declare const safe: unique symbol;
/** HTML that came out of DOMPurify. Only this module can make one, so only sanitised HTML can be
 * written to the page through `safeHtml`. */
export type SafeHtml = string & { readonly [safe]: true };

export function renderMarkdown(markdown: string, sources: Source[] = []): SafeHtml {
  current = sources;
  const clean = purify.sanitize(marked.parse(markdown, { async: false }), ANSWER);
  // The brand is applied only where a string has just come out of DOMPurify.
  return clean as SafeHtml;
}

// Untrusted markdown, such as an installed skill's SKILL.md, read by the person who decides on it.
// It is given structure and nothing else: HTML, links, images, definitions, code, tables and
// entities stay as typed, so nothing in them is hidden (a comment, a link's title, a cell past the
// last column) and showing them contacts no other host. Its headings sit under the page's own.
const noMatch = () => undefined;
const asTyped = ({ raw }: { raw: string }) => `<pre><code>${escape(raw)}</code></pre>`;
const untrusted = new Marked({
  gfm: true,
  tokenizer: {
    html: noMatch,
    tag: noMatch,
    link: noMatch,
    reflink: noMatch,
    def: noMatch,
    autolink: noMatch,
    url: noMatch,
  },
  renderer: {
    code: asTyped,
    table: asTyped,
    checkbox: ({ raw }) => escape(raw),
    // The parsed text has its entities decoded, so one could still draw nothing; the raw has them.
    text: (token) => ('tokens' in token && token.tokens ? false : escape(token.raw)),
  },
  walkTokens: (token) => {
    if (token.type === 'heading') token.depth = Math.min(6, token.depth + 2);
  },
});
const STRUCTURE = {
  ALLOWED_TAGS: 'h3 h4 h5 h6 p br hr blockquote pre code strong em del ul ol li'.split(' '),
  ALLOWED_ATTR: ['start'],
  ALLOW_ARIA_ATTR: false,
  ALLOW_DATA_ATTR: false,
};

/** Markdown nobody has vouched for, as text with its structure. */
export const renderUntrusted = (markdown: string): SafeHtml =>
  // Branded as renderMarkdown's is: the string has just come out of DOMPurify.
  purify.sanitize(untrusted.parse(asWritten(markdown), { async: false }), STRUCTURE) as SafeHtml;

/** Writes sanitised HTML into an element (a Svelte attachment), in place of {@html}, which the
 * lint rejects for any string: here the type guarantees the string was sanitised. */
export const safeHtml = (html: SafeHtml) => (node: HTMLElement) => {
  node.innerHTML = html;
};

/** Calls `open` with the source number when an evidence chip inside the element is pressed. */
export const onChip = (open: (index: number) => void) => (node: HTMLElement) => {
  const press = (event: Event) => {
    const chip = event.target instanceof Element ? event.target.closest('.chip') : null;
    if (chip) open(Number(chip.getAttribute('data-source')));
  };
  node.addEventListener('click', press);
  return () => node.removeEventListener('click', press);
};

const words = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}%.]+/gu, ' ')
    .trim();

/**
 * Marks what changed since the last try in rendered markdown (own-4ce features F33): each block
 * holding an added line (found by its first nine words) gets `data-changed`, and the line it
 * replaced goes before it with `data-was`, its citation markers stripped. A change found in no
 * block is left out rather than pinned to the wrong one.
 */
export const markChanges =
  (changes: { removed?: string; added?: string }[], on: boolean) => (node: HTMLElement) => {
    if (!on) return;
    const marked: Element[] = [];
    const inserted: Element[] = [];
    const blocks = [...node.querySelectorAll('p, li, td, h1, h2, h3, h4')];
    for (const change of changes) {
      if (!change.added) continue;
      const key = words(change.added).split(' ').slice(0, 9).join(' ');
      const block = blocks.find((item) => words(item.textContent ?? '').includes(key));
      if (!block) continue;
      block.setAttribute('data-changed', '');
      marked.push(block);
      if (change.removed) {
        const was = document.createElement(block.tagName === 'LI' ? 'li' : 'p');
        was.setAttribute('data-was', '');
        was.textContent = change.removed.replace(/\s*\[\d+\]/g, '');
        block.before(was);
        inserted.push(was);
      }
    }
    marked[0]?.scrollIntoView?.({ block: 'nearest' });
    return () => {
      marked.forEach((block) => block.removeAttribute('data-changed'));
      inserted.forEach((was) => was.remove());
    };
  };
