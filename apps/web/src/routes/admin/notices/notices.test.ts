import { fireEvent, render, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import type { Notice } from '$lib/data';
import Page from './+page.svelte';

const imported: Notice = {
  name: 'marked',
  version: '18.1.1',
  licence: 'MIT',
  use: 'imported',
  source: 'https://github.com/markedjs/marked',
  text: 'Licence text for marked',
};
const service: Notice = {
  name: 'Object store',
  version: '1.0',
  use: 'service',
  image: 'store:1.0@sha256:0a1b',
  source: 'https://example.org/store/tree/v1.0',
  text: 'Store notice\n\nStore licence',
};
const page = (notices: Promise<Notice[]>) =>
  render(Page, { props: { data: { notices, user: undefined, chats: [] }, params: {} } });

describe('the notices page', () => {
  it("shows each component's version, licence, use and source", async () => {
    const { findByRole, getByRole } = page(Promise.resolve([imported, service]));
    const row = await findByRole('row', { name: /^marked/ });
    for (const part of ['18.1.1', 'MIT', 'Imported']) expect(row.textContent).toContain(part);
    const source = within(row).getByRole('link', { name: /github\.com\/markedjs\/marked/ });
    expect(source.getAttribute('href')).toBe('https://github.com/markedjs/marked');
    const store = getByRole('row', { name: /^Object store/ });
    for (const part of ['1.0', 'In its notice', 'Separate service, unmodified'])
      expect(store.textContent).toContain(part);
  });

  it("opens a row to its licence and notice text, and a service's to its image", async () => {
    const { findByRole, getByRole, getByText, queryByText } = page(
      Promise.resolve([imported, service]),
    );
    expect(queryByText(/Store notice/)).toBeNull();
    await fireEvent.click(await findByRole('button', { name: 'Open Object store 1.0' }));
    expect(getByText('store:1.0@sha256:0a1b')).toBeTruthy();
    expect(getByText(/Store notice/).tagName).toBe('PRE');
    const close = getByRole('button', { name: 'Close Object store 1.0' });
    expect(close.getAttribute('aria-expanded')).toBe('true');
    await fireEvent.click(close);
    expect(queryByText(/Store notice/)).toBeNull();
  });

  it("shows skeleton rows while the list loads, then the refusal when it doesn't load", async () => {
    let refuse: (error: Error) => void = () => {};
    const { container, findByRole, getByText } = page(
      new Promise((_, reject) => (refuse = reject)),
    );
    expect(container.querySelector('[aria-busy="true"]')).toBeTruthy();
    expect(getByText('Loading the notices…')).toBeTruthy();
    refuse(new Error("Couldn't load the third-party notices."));
    expect((await findByRole('alert')).textContent).toContain(
      "Couldn't load the third-party notices.",
    );
    expect(container.querySelector('[aria-busy="true"]')).toBeNull();
  });
});
