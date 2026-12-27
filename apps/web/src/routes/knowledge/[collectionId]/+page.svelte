<script lang="ts">
  // A collection (web-screens.md, /knowledge/[collectionId]; WP-UI-09, part 3): who owns it, then
  // each document with its kind, size, hash prefix and ingest state until it can be cited, kept
  // live while ingest runs. Its owner or an Admin drops or chooses files (part 4), each followed
  // on its own file card; the source decides in the end.
  import {
    data as source,
    type CollectionDocument,
    type CollectionView,
    type FileInfo,
    type IngestState,
  } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { ago } from '$lib/ui/ago';
  import Button from '$lib/ui/components/Button.svelte';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import FileCard from '$lib/ui/components/FileCard.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import Skeleton from '$lib/ui/components/Skeleton.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatHashShort } from '$lib/ui/format';
  import { fileSize } from '$lib/ui/knowledge';
  import type { PageProps } from './$types';

  let { params }: PageProps = $props();

  // Nothing while it loads, then the collection after each change; `missing` once the source says
  // there is no such collection.
  let view = $state<CollectionView>();
  let missing = $state(false);
  let failed = $state<string>();

  // As the file card words them.
  const STATES: Record<IngestState, string> = {
    uploading: 'Uploading…',
    scanning: 'Scanning…',
    parsing: 'Reading…',
    parsed: 'Parsed',
    indexed: 'Indexed',
    failed: 'Failed',
  };

  $effect(() => {
    const id = params.collectionId;
    const stop = new AbortController();
    view = undefined;
    missing = false;
    failed = undefined;
    (async () => {
      try {
        for await (const next of source.watchCollection(id, stop.signal)) {
          // A view that arrives after leaving belongs to the collection left.
          if (stop.signal.aborted) break;
          view = next;
          missing = !next;
        }
      } catch (error) {
        failed = error instanceof Error ? error.message : String(error);
      }
    })();
    return () => stop.abort();
  });

  const title = $derived(view?.collection.name ?? 'Knowledge');

  // This visit's uploads, newest first: each file as chosen, then the document the source made of
  // it (or the one it already holds with the same content), or why it refused it.
  type Sent = {
    key: number;
    file: File;
    document?: CollectionDocument;
    duplicate?: boolean;
    refused?: string;
  };
  let sent = $state<Sent[]>([]);
  let picker = $state<HTMLInputElement>();
  let dragging = $state(false);
  let keys = 0;

  async function send(collection: string, file: File) {
    const key = keys++;
    sent.unshift({ key, file });
    // The upload as kept in `sent`, so a change to it shows.
    const kept = () => sent.find((one) => one.key === key);
    try {
      const { document, duplicate } = await source.uploadDocument(collection, file);
      Object.assign(kept() ?? {}, { document, duplicate });
    } catch (error) {
      Object.assign(kept() ?? {}, {
        refused: error instanceof Error ? error.message : String(error),
      });
    }
  }

  function upload(files: FileList | null | undefined) {
    const collection = view?.collection.id;
    if (collection) for (const file of Array.from(files ?? [])) void send(collection, file);
  }

  // An upload's card: its document as the source has it now, once there is one.
  function card(one: Sent): { file: FileInfo; note?: string } {
    const doc = view?.documents.find((other) => other.id === one.document?.id) ?? one.document;
    const dot = one.file.name.lastIndexOf('.');
    const kind = doc?.kind ?? (dot > 0 ? one.file.name.slice(dot + 1).toLowerCase() : '');
    const state = one.refused ? 'failed' : (doc?.state ?? 'uploading');
    // Read, or indexed too: the card names which in its note.
    const ready = state === 'parsed' || state === 'indexed';
    const file: FileInfo = {
      name: one.file.name,
      kind,
      size: one.file.size,
      hash: doc?.hash ?? '',
      state: ready ? 'ready' : state,
    };
    if (one.refused) return { file, note: one.refused };
    if (one.duplicate) return { file, note: `Already here as ${doc?.name}` };
    return { file, note: ready ? STATES[state] : doc?.reason };
  }

  // What a collection takes, as the source's limits say.
  const takes = $derived.by(() => {
    const kinds = view?.limits.kinds.map((kind) => kind.toUpperCase()) ?? [];
    const named =
      kinds.length > 1 ? `${kinds.slice(0, -1).join(', ')} and ${kinds.at(-1)}` : kinds[0];
    return view ? `${named}, up to ${fileSize(view.limits.maxBytes)} each` : '';
  });
</script>

<svelte:head><title>{`${title} / ${m.app_name()}`}</title></svelte:head>

<div class="collection">
  <TopBar {title}>
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <p class="back"><Link href="/knowledge">Back to Knowledge</Link></p>
    {#if failed}
      <h1 class="sr-only">Knowledge</h1>
      <p class="failed" role="alert">{failed}</p>
    {:else if missing}
      <h1 class="sr-only">Knowledge</h1>
      <EmptyState
        icon="database"
        title="Collection not found"
        detail="No collection you can see has this address."
      />
    {:else if !view}
      <div class="loading" aria-busy="true">
        <span class="sr-only">Loading the collection…</span>
        {#each { length: 4 }, index (index)}
          <Skeleton block="tight" class="h-7 w-full" />
        {/each}
      </div>
    {:else}
      {@const collection = view.collection}
      <header>
        <h1>{collection.name}</h1>
        {#if collection.description}<p>{collection.description}</p>{/if}
        <dl>
          <dt>Owner</dt>
          <dd>{collection.owner.name}</dd>
          <dt>Documents</dt>
          <dd>
            {collection.documents}{#if collection.ingesting}<span class="quiet"
                >&nbsp;· {collection.ingesting} in ingest</span
              >{/if}
          </dd>
          <dt>Last ingest</dt>
          <dd>{collection.lastIngest ? ago(collection.lastIngest) : 'Not yet'}</dd>
        </dl>
      </header>
      {#if view.mayUpload}
        {#snippet uploadAction()}
          <Button variant="primary" size="small" onclick={() => picker?.click()}>Upload</Button>
        {/snippet}
        <input
          bind:this={picker}
          type="file"
          multiple
          hidden
          aria-label="Documents to upload"
          accept={view.limits.kinds.map((kind) => `.${kind}`).join(',')}
          onchange={(event) => {
            upload(event.currentTarget.files);
            event.currentTarget.value = '';
          }}
        />
        <div
          class="drop"
          class:dragging
          role="group"
          aria-label="Upload documents"
          ondragover={(event) => {
            event.preventDefault();
            dragging = true;
          }}
          ondragleave={(event) => {
            const inside = event.relatedTarget instanceof Node;
            if (!inside || !event.currentTarget.contains(event.relatedTarget)) dragging = false;
          }}
          ondrop={(event) => {
            event.preventDefault();
            dragging = false;
            upload(event.dataTransfer?.files);
          }}
        >
          {#if !view.documents.length && !sent.length}
            <EmptyState
              icon="file-text"
              title="No documents yet"
              detail={`Drop files here, or upload them: ${takes}. Once indexed, answers can cite them.`}
              action={uploadAction}
            />
          {:else}
            <p class="prompt">Drop files here, or {@render uploadAction()}</p>
            <p class="takes">{takes}.</p>
          {/if}
        </div>
      {/if}
      {#if sent.length}
        <ul class="uploads" aria-label="Uploads" aria-live="polite">
          {#each sent as one (one.key)}
            {@const shown = card(one)}
            <li><FileCard file={shown.file} note={shown.note} /></li>
          {/each}
        </ul>
      {/if}
      {#if !view.documents.length}
        {#if !view.mayUpload}
          <EmptyState
            icon="file-text"
            title="No documents yet"
            detail="The collection's owner or an Admin can add documents."
          />
        {/if}
      {:else}
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Document</th>
                <th scope="col">Kind</th>
                <th scope="col">Size</th>
                <th scope="col">Hash</th>
                <th scope="col">State</th>
                <th scope="col">Added</th>
                <th scope="col">Added by</th>
              </tr>
            </thead>
            <tbody>
              {#each view.documents as one (one.id)}
                <tr>
                  <th scope="row">{one.name}</th>
                  <td><span class="tag">{one.kind.toUpperCase()}</span></td>
                  <td>{fileSize(one.size)}</td>
                  <td><code>{formatHashShort(one.hash)}</code></td>
                  <td class:stop={one.state === 'failed'}>
                    {STATES[one.state]}{#if one.reason}: {one.reason}{/if}
                  </td>
                  <td>{ago(one.added)}</td>
                  <td>{one.addedBy}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    {/if}
  </div>
</div>

<style>
  .collection {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  .page {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-4);
    inline-size: 100%;
    max-inline-size: 1040px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  h1 {
    margin: 0;
    font-size: var(--text-title);
  }

  header p,
  dd,
  .back {
    margin: 0;
  }

  header p {
    margin-block-start: var(--spacing-1);
    color: var(--color-ink-2);
  }

  /* Label and value, as the pack detail's header. */
  dl {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: var(--spacing-3) 0 0;
  }

  dt,
  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .back {
    font-size: var(--text-small);
  }

  .loading,
  .uploads {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
  }

  /* The upload area: a dashed box that takes dropped files, firmer while they are over it. */
  .drop {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    padding: var(--spacing-3) var(--spacing-4);
    border: 1px dashed var(--color-line-2);
    border-radius: var(--radius-card);
  }

  .drop.dragging {
    border-color: var(--color-ink-3);
    background-color: var(--color-surface-sunken);
  }

  .prompt,
  .takes {
    margin: 0;
  }

  .prompt {
    display: flex;
    align-items: center;
    gap: var(--spacing-2);
  }

  .takes {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .uploads {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .failed,
  .stop {
    color: var(--color-stop);
  }

  .failed {
    margin: 0;
    font-size: var(--text-small);
  }

  .scroll {
    overflow-x: auto;
  }

  /* A list at default density (design system: 32 px rows, the UI's type), as the collections. */
  table {
    inline-size: 100%;
    border-collapse: collapse;
    font-size: var(--text-ui);
  }

  th,
  td {
    block-size: 32px;
    padding: var(--spacing-1) var(--spacing-2);
    border-block-end: 1px solid var(--color-line-1);
    text-align: start;
    white-space: nowrap;
  }

  thead th {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  /* The file card's neutral type tag. */
  .tag {
    padding-inline: 4px;
    border: 1px solid var(--color-line-1);
    border-radius: var(--radius-tight);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
  }
</style>
