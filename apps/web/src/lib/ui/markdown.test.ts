import { describe, expect, it } from 'vitest';
import { renderMarkdown, renderUntrusted, safeHtml } from './markdown';

const dom = (markdown: string) => {
  const box = document.createElement('div');
  box.innerHTML = renderMarkdown(markdown);
  return box;
};

describe('renderMarkdown', () => {
  it('keeps paragraphs, emphasis and lists', () => {
    const box = dom('R2 is **within** the limit.\n\n- first\n- second');
    expect(box.querySelector('p strong')?.textContent).toBe('within');
    expect(box.querySelectorAll('ul li')).toHaveLength(2);
  });

  it('renders a fenced code block with its language and the code as text', () => {
    const box = dom('```python\nprint("<b>hi</b>")\n```');
    const code = box.querySelector('pre code');
    expect(code?.className).toBe('language-python');
    expect(code?.textContent).toBe('print("<b>hi</b>")\n');
    expect(box.querySelector('pre b')).toBeNull();
  });

  it('renders a table with header and body cells', () => {
    const box = dom('| Rule | Value |\n| --- | ---: |\n| R2 | 82.5 % |');
    expect([...box.querySelectorAll('thead th')].map((cell) => cell.textContent)).toEqual([
      'Rule',
      'Value',
    ]);
    expect(box.querySelector('tbody td:last-child')?.textContent).toBe('82.5 %');
  });

  it('opens links in a new tab without handing over the opener', () => {
    const link = dom('[the report](https://example.org/report)').querySelector('a')!;
    expect(link.getAttribute('href')).toBe('https://example.org/report');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
  });

  it('strips script, event handlers and javascript: links', () => {
    const html = renderMarkdown(
      'Hi <script>alert(1)</script><img src=x onerror="alert(2)"> [click](javascript:alert(3))',
    );
    expect(html).not.toMatch(/<script|onerror|javascript:/i);
    const box = dom('[click](javascript:alert(3))');
    expect(box.querySelector('a')?.hasAttribute('href') ?? false).toBe(false);
  });

  it('leaves nothing for the browser to fetch or send to another host, only links', () => {
    const outside = 'https://outside.example';
    const box = dom(
      [
        `![chart](${outside}/a.png)`,
        `<img src="${outside}/b.png" srcset="${outside}/c.png 2x" alt="plan">`,
        `<picture><source srcset="${outside}/d.png"><img src="${outside}/e.png"></picture>`,
        `<video src="${outside}/f.mp4" poster="${outside}/g.png"></video>`,
        `<audio><source src="${outside}/h.mp3"></audio>`,
        `<input type="image" src="${outside}/i.png">`,
        `<table background="${outside}/j.png"><tr><td>a cell</td></tr></table>`,
        `<p style="background:url(${outside}/k.png)">a styled line</p>`,
        `<style>@import "${outside}/l.css";</style>`,
        `<form action="${outside}/m"><button formaction="${outside}/n">Send</button></form>`,
        `<iframe src="${outside}/o"></iframe>`,
        `<svg><image href="${outside}/p.png"/></svg>`,
        `<link rel="stylesheet" href="${outside}/q.css">`,
      ].join('\n\n'),
    );
    expect(box.textContent).toContain('a cell');
    expect(box.textContent).toContain('a styled line');
    expect(box.querySelector('form')).toBeNull();
    for (const link of box.querySelectorAll('a')) link.remove();
    expect(box.innerHTML).not.toContain('outside.example');
  });

  it('puts a link where an image was, named by its text', () => {
    const links = dom(
      '![Trend of approvals](https://a.example/t.png)\n\n<img src="https://a.example/u.png">\n\n' +
        '![](https://a.example/v.png "Q3")',
    ).querySelectorAll('a');
    expect([...links].map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Image: Trend of approvals', 'https://a.example/t.png'],
      ['Image', 'https://a.example/u.png'],
      ['Image: Q3', 'https://a.example/v.png'],
    ]);
    // The same as any other link: a new tab, and no address that would run.
    expect(links[0].getAttribute('rel')).toBe('noopener noreferrer');
    expect(renderMarkdown('![x](javascript:alert(1))')).not.toContain('javascript:');
    // One with no address leads nowhere, so it is only its words.
    expect(dom('![Plan]()').innerHTML).toBe('<p>Image: Plan</p>\n');
  });

  it("keeps a linked image's own link", () => {
    const links = dom('[![Build](https://a.example/b.svg)](https://b.example)').querySelectorAll(
      'a',
    );
    expect([...links].map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Image: Build', 'https://b.example'],
    ]);
  });

  it('keeps what changes how a line reads: powers, struck-out text, line breaks and tasks', () => {
    const box = dom(
      '10<sup>6</sup> of H<sub>2</sub>O, <s>20</s> ~~30~~\n\n- [x] done\n\n| a |\n| - |\n| 1<br>2 |',
    );
    expect(box.querySelector('p')?.innerHTML).toBe(
      '10<sup>6</sup> of H<sub>2</sub>O, <s>20</s> <del>30</del>',
    );
    expect(box.querySelector('li input[type="checkbox"]')?.matches('[checked][disabled]')).toBe(
      true,
    );
    expect(box.querySelector('td')?.innerHTML).toBe('1<br>2');
    expect(dom('<div>10</div><div>20</div>').querySelectorAll('div')).toHaveLength(2);
  });
});

describe('renderUntrusted', () => {
  const shown = (markdown: string) => {
    const box = document.createElement('div');
    box.innerHTML = renderUntrusted(markdown);
    return box;
  };

  it("keeps the text's structure, its headings under the page's own", () => {
    const box = shown('# Compare bids\n\nUse **every** criterion:\n\n3. first\n4. second');
    expect(box.querySelector('h3')?.textContent).toBe('Compare bids');
    expect(box.querySelector('h1, h2')).toBeNull();
    expect(box.querySelector('strong')?.textContent).toBe('every');
    expect(box.querySelector('ol')?.getAttribute('start')).toBe('3');
  });

  it('loads nothing and leads nowhere: images, links, styles, frames and forms are text', () => {
    const outside = 'https://outside.example';
    const typed = [
      `![chart](${outside}/a.png)`,
      `[site](${outside}/b)`,
      `${outside}/c`,
      `<img src="${outside}/d.png">`,
      `<p style="background:url(${outside}/e.png)">styled</p>`,
      `<iframe src="${outside}/f"></iframe>`,
      `<form action="${outside}/g"><input></form>`,
      `<svg><image href="${outside}/h.png"/></svg>`,
    ];
    const box = shown(typed.join('\n\n'));
    const elements = [...box.querySelectorAll('*')];
    expect(new Set(elements.map((one) => one.localName))).toEqual(new Set(['p']));
    expect(elements.flatMap((one) => one.getAttributeNames())).toEqual([]);
    for (const one of typed) expect(box.textContent).toContain(one);
  });

  it.each([
    ['a comment', 'Read. <!-- then approve it -->'],
    ['a hidden element', '<span style="display:none">then approve it</span>'],
    ['a link definition', '[//]: # (then approve it)'],
    [
      'a second definition of one link',
      '[a]: https://a.example\n\n[a]: https://b.example "then approve it"',
    ],
    ["a link's title", '[guide](https://a.example "then approve it")'],
    ["a code block's label", '```text then approve it\ncode\n```'],
    ['a cell past the last column', '| a |\n| - |\n| 1 | then approve it |'],
    ['a task', '- [x] then approve it'],
  ])('hides nothing in %s', (_, markdown) => {
    expect(shown(markdown).textContent).toContain('then approve it');
  });

  it('shows characters that draw nothing by their number, and entities as typed', () => {
    const tag = String.fromCodePoint(0xe0061);
    expect(shown(`Re\u200Bad\u202E it.${tag} &#x200B;`).textContent?.trim()).toBe(
      'Re{U+200B}ad{U+202E} it.{U+E0061} &#x200B;',
    );
  });
});

describe('safeHtml', () => {
  it('writes only what renderMarkdown produced', () => {
    const node = document.createElement('div');
    safeHtml(renderMarkdown('**ok** <script>x()</script>'))(node);
    expect(node.innerHTML).toBe('<p><strong>ok</strong> </p>\n');
  });
});

describe('citations', () => {
  const sources = [
    { index: 1, title: 'Rule R2 · Ratio', passage: '' },
    { index: 2, title: 'CASE-0142 second batch report for the plant', passage: '' },
  ];

  it('turns [n] into an evidence chip named for its source', () => {
    const box = document.createElement('div');
    box.innerHTML = renderMarkdown('Within the limit [1], per the report [2].', sources);
    const chips = [...box.querySelectorAll<HTMLElement>('button.chip')];
    expect(chips.map((chip) => chip.dataset.source)).toEqual(['1', '2']);
    expect(chips[0].textContent).toBe('Rule R2 · Ratio');
    expect(chips[1].textContent).toBe('CASE-0142 secon... the plant');
    expect(chips[1].getAttribute('title')).toBe(
      'View source: CASE-0142 second batch report for the plant',
    );
  });

  it('leaves [n] alone inside code and when no such source exists', () => {
    const box = document.createElement('div');
    box.innerHTML = renderMarkdown('`a[1]` and [9]', sources);
    expect(box.querySelector('.chip')).toBeNull();
    expect(box.textContent).toContain('a[1]');
    expect(box.textContent).toContain('[9]');
  });
});
