<script lang="ts">
  // Collections (web-screens.md, /knowledge; WP-UI-09, part 2): the document collections a person
  // may read, so they know what answers can draw on, with each one's documents, last ingest and
  // owner, kept live while ingest runs. Each opens from its name (part 3). An Admin or a
  // collection's owner may create one, which then opens; the source decides in the end.
  import { goto } from '$app/navigation';
  import { data as source, FieldError, type CollectionList } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { ago } from '$lib/ui/ago';
  import { appHref } from '$lib/ui/app-href';
  import Button from '$lib/ui/components/Button.svelte';
  import Dialog from '$lib/ui/components/Dialog.svelte';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import Field from '$lib/ui/components/Field.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import Skeleton from '$lib/ui/components/Skeleton.svelte';
  import TextInput from '$lib/ui/components/TextInput.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import Icon from '$lib/ui/icons/Icon.svelte';

  let list = $state<CollectionList>();
  let failed = $state<string>();
  let creating = $state(false);
  let name = $state('');
  let description = $state('');
  let saving = $state(false);
  let refused = $state<{ field?: string; text: string }>();

  // The list now, then again after each change, while the page is open.
  $effect(() => {
    const stop = new AbortController();
    (async () => {
      try {
        for await (const next of source.watchCollections(stop.signal)) list = next;
      } catch (error) {
        failed = error instanceof Error ? error.message : String(error);
      }
    })();
    return () => stop.abort();
  });

  function startCreating() {
    name = '';
    description = '';
    refused = undefined;
    creating = true;
  }

  async function create() {
    saving = true;
    refused = undefined;
    try {
      const made = await source.createCollection({ name, description });
      creating = false;
      await goto(appHref(`/knowledge/${encodeURIComponent(made.id)}`));
    } catch (error) {
      const text = error instanceof Error ? error.message : String(error);
      refused = { field: error instanceof FieldError ? error.field : undefined, text };
    } finally {
      saving = false;
    }
  }
</script>

<svelte:head><title>{`Knowledge / ${m.app_name()}`}</title></svelte:head>

{#snippet newCollection()}
  <Button variant="primary" size="small" onclick={startCreating}>New collection</Button>
{/snippet}

<div class="knowledge">
  <TopBar title="Knowledge">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Knowledge</h1>
    {#if failed}
      <p class="failed" role="alert">{failed}</p>
    {:else if !list}
      <div class="loading" aria-busy="true">
        <span class="sr-only">Loading the collections…</span>
        {#each { length: 4 }, index (index)}
          <Skeleton block="tight" class="h-7 w-full" />
        {/each}
      </div>
    {:else if !list.collections.length}
      <EmptyState
        icon="database"
        title="No collections yet"
        detail={list.mayCreate
          ? 'A collection holds the documents that answers can cite.'
          : "An Admin or a collection's owner can create one."}
        action={list.mayCreate ? newCollection : undefined}
      />
    {:else}
      {#if list.mayCreate}
        <div class="actions">{@render newCollection()}</div>
      {/if}
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Collection</th>
              <th scope="col">Documents</th>
              <th scope="col">Last ingest</th>
              <th scope="col">Owner</th>
            </tr>
          </thead>
          <tbody>
            {#each list.collections as one (one.id)}
              <tr>
                <th scope="row"
                  ><span class="name"
                    ><Icon name="database" size={16} /><Link
                      href={`/knowledge/${encodeURIComponent(one.id)}`}>{one.name}</Link
                    ></span
                  ></th
                >
                <td>
                  {one.documents}
                  {#if one.ingesting}<span class="ingesting">· {one.ingesting} in ingest</span>{/if}
                </td>
                <td>{one.lastIngest ? ago(one.lastIngest) : 'Not yet'}</td>
                <td>{one.owner.name}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
</div>

<Dialog bind:open={creating} title="New collection" closeLabel="Close">
  <div class="fields">
    <Field label="Name" required error={refused?.field === 'name' ? refused.text : undefined}>
      <TextInput bind:value={name} autocomplete="off" />
    </Field>
    <Field label="Description">
      <TextInput bind:value={description} autocomplete="off" />
    </Field>
    {#if refused && refused.field !== 'name'}<p class="refused" role="alert">{refused.text}</p>{/if}
  </div>
  {#snippet actions()}
    <Button variant="primary" loading={saving} disabled={saving} onclick={create}>Create</Button>
  {/snippet}
</Dialog>

<style>
  .knowledge {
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

  .actions {
    display: flex;
    justify-content: flex-end;
  }

  .loading,
  .fields {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
  }

  .failed,
  .refused {
    margin: 0;
    color: var(--color-stop);
    font-size: var(--text-small);
  }

  .scroll {
    overflow-x: auto;
  }

  /* A list at default density (design system: 32 px rows, the UI's type), as the pack registry. */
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

  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-2);
  }

  .ingesting {
    color: var(--color-ink-3);
  }
</style>
