<script lang="ts">
  // A collection (web-screens.md, /knowledge/[collectionId]; WP-UI-09, part 3): who owns it, then
  // each document with its kind, size, hash prefix and ingest state until it can be cited, kept
  // live while ingest runs. Uploading into it is part 4.
  import { data as source, type CollectionView, type IngestState } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { ago } from '$lib/ui/ago';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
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
      {#if !view.documents.length}
        <EmptyState
          icon="file-text"
          title="No documents yet"
          detail={view.mayUpload
            ? "Documents added here can be cited once they're indexed."
            : "The collection's owner or an Admin can add documents."}
        />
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

  .loading {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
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
