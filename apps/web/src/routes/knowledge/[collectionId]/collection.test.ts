import { render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type CollectionDocument, type CollectionView } from '$lib/data';
import Page from './+page.svelte';

const twoMonths = new Date(Date.now() - 60 * 86_400_000);
const report: CollectionDocument = {
  id: 'batch-reports-1',
  name: 'CASE-0142 first batch report.pdf',
  kind: 'pdf',
  size: 184_320,
  hash: '9f2c4e1ab7d3',
  state: 'indexed',
  added: twoMonths,
  addedBy: '4CE Administrator',
};
const view = (change: Partial<CollectionView> = {}): CollectionView => ({
  collection: {
    id: 'batch-reports',
    name: 'Batch reports',
    description: 'The batch reports the checks read their measurements from.',
    documents: 1,
    ingesting: 0,
    lastIngest: twoMonths,
    owner: { id: 'u-admin', name: '4CE Administrator' },
  },
  documents: [report],
  limits: { kinds: ['pdf', 'txt'], maxBytes: 50 * 1024 * 1024 },
  mayUpload: true,
  ...change,
});
// The page watches its collection: these views one after another, then nothing until it stops.
const watching = (...views: (CollectionView | undefined)[]) =>
  vi.spyOn(data, 'watchCollection').mockImplementation(async function* (_id, signal) {
    for (const one of views) yield one;
    await new Promise((stop) => signal?.addEventListener('abort', stop));
  });
const page = (collectionId = 'batch-reports') =>
  render(Page, { props: { data: { user: undefined, chats: [] }, params: { collectionId } } });

describe("a collection's page", () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the collection, then each document with its kind, size, hash prefix and state', async () => {
    const watch = watching(view());
    const { findByRole, getByRole, getByText } = page();
    expect(await findByRole('heading', { level: 1, name: 'Batch reports' })).toBeTruthy();
    expect(watch).toHaveBeenCalledWith('batch-reports', expect.any(AbortSignal));
    expect(getByText('The batch reports the checks read their measurements from.')).toBeTruthy();
    const header = { Owner: '4CE Administrator', Documents: '1', 'Last ingest': '2 months ago' };
    for (const [label, value] of Object.entries(header))
      expect(getByText(label, { selector: 'dt' }).nextElementSibling?.textContent).toBe(value);
    const row = getByRole('row', { name: /^CASE-0142 first batch report\.pdf/ });
    for (const part of [
      'PDF',
      '180.0 KB',
      '9f2c4e1a…',
      'Indexed',
      '2 months ago',
      '4CE Administrator',
    ])
      expect(row.textContent).toContain(part);
    expect(getByRole('link', { name: 'Back to Knowledge' }).getAttribute('href')).toBe(
      '/knowledge',
    );
  });

  it('follows each document through ingest, and says why one failed', async () => {
    let next: (one: CollectionView) => void = () => {};
    vi.spyOn(data, 'watchCollection').mockImplementation(async function* () {
      yield view({ documents: [{ ...report, state: 'scanning' }] });
      yield await new Promise<CollectionView>((resolve) => (next = resolve));
    });
    const { findByRole } = page();
    const row = await findByRole('row', { name: /^CASE-0142 first batch report\.pdf/ });
    expect(row.textContent).toContain('Scanning…');
    const reason = "It couldn't be read as a PDF.";
    next(view({ documents: [{ ...report, state: 'failed', reason }] }));
    await vi.waitFor(() => expect(row.textContent).toContain('Failed'));
    expect(row.textContent).toContain(reason);
    expect(row.textContent).not.toContain('Scanning…');
  });

  it('says there are no documents yet', async () => {
    watching(view({ documents: [] }));
    const { findByText } = page();
    expect(await findByText('No documents yet')).toBeTruthy();
  });

  it("says when the collection doesn't exist", async () => {
    watching(undefined);
    const { findByText, getByRole } = page('gone');
    expect(await findByText('Collection not found')).toBeTruthy();
    expect(getByRole('link', { name: 'Back to Knowledge' })).toBeTruthy();
  });

  it("shows skeleton rows while it loads, then the refusal when it doesn't load", async () => {
    let refuse: (error: Error) => void = () => {};
    vi.spyOn(data, 'watchCollection').mockImplementation(async function* () {
      yield await new Promise<CollectionView>((_, reject) => (refuse = reject));
    });
    const { container, findByRole, getByText } = page();
    expect(container.querySelector('[aria-busy="true"]')).toBeTruthy();
    expect(getByText('Loading the collection…')).toBeTruthy();
    refuse(new Error("Couldn't load the collection."));
    expect((await findByRole('alert')).textContent).toContain("Couldn't load the collection.");
    expect(container.querySelector('[aria-busy="true"]')).toBeNull();
  });
});
