import { fireEvent, render } from '@testing-library/svelte';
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
// The file picker behind Upload.
const picker = (container: HTMLElement) => {
  const input = container.querySelector('input[type="file"]');
  if (!(input instanceof HTMLInputElement)) throw new Error('There is no file picker.');
  return input;
};
const weekly = new File(['%PDF-1.7 weekly checks'], 'Weekly checks.pdf', {
  type: 'application/pdf',
});
const added: CollectionDocument = {
  ...report,
  id: 'document-1',
  name: 'Weekly checks.pdf',
  size: 22,
  hash: '4be2a91c07d3',
  state: 'uploading',
  added: new Date(),
  addedBy: 'Asha Rao',
};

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

  it('uploads a dropped file, its card following ingest until it is indexed', async () => {
    let next: (one: CollectionView) => void = () => {};
    vi.spyOn(data, 'watchCollection').mockImplementation(async function* () {
      yield view();
      for (;;) yield await new Promise<CollectionView>((resolve) => (next = resolve));
    });
    const upload = vi
      .spyOn(data, 'uploadDocument')
      .mockResolvedValue({ document: added, duplicate: false });
    const { findByText, getByRole } = page();
    await fireEvent.drop(await findByText(/^Drop files here/), {
      dataTransfer: { files: [weekly] },
    });
    expect(upload).toHaveBeenCalledWith('batch-reports', weekly);
    const uploads = getByRole('list', { name: 'Uploads' });
    await vi.waitFor(() => expect(uploads.textContent).toContain('Weekly checks.pdf'));
    next(view({ documents: [{ ...added, state: 'scanning' }, report] }));
    await vi.waitFor(() => expect(uploads.textContent).toContain('Scanning…'));
    next(view({ documents: [{ ...added, state: 'indexed' }, report] }));
    await vi.waitFor(() => expect(uploads.textContent).toContain('Indexed'));
    expect(uploads.textContent).toContain('4be2a91c…');
  });

  it('says a document the server has read is Parsed, in the table and on its card', async () => {
    const read: CollectionDocument = { ...added, state: 'parsed' };
    watching(view({ documents: [read, report] }));
    vi.spyOn(data, 'uploadDocument').mockResolvedValue({ document: read, duplicate: false });
    const { container, findByRole, getByRole } = page();
    const row = await findByRole('row', { name: /^Weekly checks\.pdf/ });
    expect(row.textContent).toContain('Parsed');
    await fireEvent.change(picker(container), { target: { files: [weekly] } });
    const uploads = getByRole('list', { name: 'Uploads' });
    await vi.waitFor(() => expect(uploads.textContent).toContain('Parsed'));
    expect(uploads.querySelector('.file-card')?.getAttribute('data-state')).toBe('ready');
  });

  it('takes files from the picker, and says on its card why one was refused', async () => {
    watching(view());
    vi.spyOn(data, 'uploadDocument').mockRejectedValue(new Error('Files can be up to 50 MB.'));
    const { container, findByText, getByRole } = page();
    expect(await findByText(/PDF and TXT, up to 50\.0 MB each/)).toBeTruthy();
    await fireEvent.change(picker(container), { target: { files: [weekly] } });
    const uploads = getByRole('list', { name: 'Uploads' });
    await vi.waitFor(() => expect(uploads.textContent).toContain('Files can be up to 50 MB.'));
    expect(uploads.textContent).toContain('Failed');
  });

  it('recognises a re-upload of the same content by its hash', async () => {
    watching(view());
    vi.spyOn(data, 'uploadDocument').mockResolvedValue({ document: report, duplicate: true });
    const { container, findByRole, getByRole } = page();
    await findByRole('button', { name: 'Upload' });
    const copy = new File(['%PDF-1.7 Ratio: not measured.'], 'Copy.pdf');
    await fireEvent.change(picker(container), { target: { files: [copy] } });
    const uploads = getByRole('list', { name: 'Uploads' });
    await vi.waitFor(() =>
      expect(uploads.textContent).toContain('Already here as CASE-0142 first batch report.pdf'),
    );
  });

  it("offers Upload only to the collection's owner or an Admin", async () => {
    watching(view({ mayUpload: false }));
    const { container, findByRole, queryByRole, queryByText } = page();
    await findByRole('row', { name: /^CASE-0142 first batch report\.pdf/ });
    expect(queryByRole('button', { name: 'Upload' })).toBeNull();
    expect(queryByText(/^Drop files here/)).toBeNull();
    expect(container.querySelector('input[type="file"]')).toBeNull();
  });

  it("makes Upload the empty state's one action, opening the file picker", async () => {
    watching(view({ documents: [] }));
    const pick = vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(() => {});
    const { findByText, getAllByRole } = page();
    expect(await findByText('No documents yet')).toBeTruthy();
    const actions = getAllByRole('button', { name: 'Upload' });
    expect(actions).toHaveLength(1);
    await fireEvent.click(actions[0]);
    expect(pick).toHaveBeenCalled();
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
