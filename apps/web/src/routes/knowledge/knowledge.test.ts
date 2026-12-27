import { fireEvent, render, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, FieldError, type Collection, type CollectionList } from '$lib/data';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
const { goto } = await import('$app/navigation');

const twoMonths = new Date(Date.now() - 60 * 86_400_000);
const reports: Collection = {
  id: 'batch-reports',
  name: 'Batch reports',
  description: 'The batch reports the checks read their measurements from.',
  documents: 2,
  ingesting: 0,
  lastIngest: twoMonths,
  owner: { id: 'u-admin', name: '4CE Administrator' },
};
const notes: Collection = {
  ...reports,
  id: 'plant-notes',
  name: 'Plant notes',
  ingesting: 1,
  owner: { id: 'u-asha', name: 'Asha Rao' },
};
const list = (change: Partial<CollectionList> = {}): CollectionList => ({
  collections: [reports, notes],
  mayCreate: true,
  ...change,
});
// The page watches the list: these lists one after another, then nothing until it stops.
const watching = (...lists: CollectionList[]) =>
  vi.spyOn(data, 'watchCollections').mockImplementation(async function* (signal) {
    for (const one of lists) yield one;
    await new Promise((stop) => signal?.addEventListener('abort', stop));
  });
// The page reads nothing from its load: everything comes from watching the list.
const page = () => render(Page);

describe('the collections page', () => {
  afterEach(() => vi.restoreAllMocks());

  it('lists the collections with their documents, last ingest and owner', async () => {
    watching(list());
    const { findByRole } = page();
    const row = await findByRole('row', { name: /^Batch reports/ });
    for (const part of ['2', '2 months ago', '4CE Administrator'])
      expect(row.textContent).toContain(part);
  });

  it('opens each collection from its name', async () => {
    watching(list());
    const { findByRole } = page();
    const link = await findByRole('link', { name: 'Batch reports' });
    expect(link.getAttribute('href')).toBe('/knowledge/batch-reports');
  });

  it('shows the documents still in ingest, and the count as it changes', async () => {
    let next: (one: CollectionList) => void = () => {};
    vi.spyOn(data, 'watchCollections').mockImplementation(async function* () {
      yield list();
      yield await new Promise<CollectionList>((resolve) => (next = resolve));
    });
    const { findByRole } = page();
    const row = await findByRole('row', { name: /^Plant notes/ });
    expect(row.textContent).toContain('1 in ingest');
    next(list({ collections: [reports, { ...notes, documents: 3, ingesting: 0 }] }));
    await vi.waitFor(() => expect(row.textContent).not.toContain('in ingest'));
    expect(row.textContent).toContain('3');
  });

  it('offers New collection only to a person who may create one', async () => {
    watching(list({ mayCreate: false }));
    const { findByRole, queryByRole } = page();
    await findByRole('row', { name: /^Batch reports/ });
    expect(queryByRole('button', { name: 'New collection' })).toBeNull();
  });

  it('says there are no collections yet, with New collection as its one action', async () => {
    watching(list({ collections: [] }));
    const { findByText, getByRole } = page();
    expect(await findByText('No collections yet')).toBeTruthy();
    expect(getByRole('button', { name: 'New collection' })).toBeTruthy();
  });

  it('creates a collection from the dialog, a refused name shown on its field, then opens it', async () => {
    watching(list());
    const create = vi
      .spyOn(data, 'createCollection')
      .mockRejectedValueOnce(new FieldError('name', 'A collection needs a name.'))
      .mockResolvedValueOnce({ ...reports, id: 'collection-1', name: 'Supplier audits' });
    const { findByRole, getByRole, queryByRole } = page();
    await fireEvent.click(await findByRole('button', { name: 'New collection' }));
    const dialog = getByRole('dialog', { name: 'New collection' });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Create' }));
    expect(await within(dialog).findByText('A collection needs a name.')).toBeTruthy();
    await fireEvent.input(within(dialog).getByLabelText('Name'), {
      target: { value: 'Supplier audits' },
    });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Create' }));
    expect(create).toHaveBeenLastCalledWith({ name: 'Supplier audits', description: '' });
    await vi.waitFor(() => expect(goto).toHaveBeenCalledWith('/knowledge/collection-1'));
    expect(queryByRole('dialog')).toBeNull();
  });

  it("shows skeleton rows while the list loads, then the refusal when it doesn't load", async () => {
    let refuse: (error: Error) => void = () => {};
    vi.spyOn(data, 'watchCollections').mockImplementation(async function* () {
      yield await new Promise<CollectionList>((_, reject) => (refuse = reject));
    });
    const { container, findByRole, getByText } = page();
    expect(container.querySelector('[aria-busy="true"]')).toBeTruthy();
    expect(getByText('Loading the collections…')).toBeTruthy();
    refuse(new Error("Couldn't load the collections."));
    expect((await findByRole('alert')).textContent).toContain("Couldn't load the collections.");
    expect(container.querySelector('[aria-busy="true"]')).toBeNull();
  });
});
