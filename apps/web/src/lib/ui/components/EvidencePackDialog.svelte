<script lang="ts">
  // The evidence-pack export (web-screens.md, from the receipt; WP-UI-12, part 3): what the zip
  // holds, its classification and size, and one Export, which writes an `export` ledger entry and
  // gives the zip's file card. A denied export names the policy and why. Building and downloading
  // the zip itself is the backend's (§7.16).
  import type { DataSource, EvidencePack, FileInfo } from '$lib/data';
  import { formatBytes, formatHashShort } from '$lib/ui/format';
  import Button from './Button.svelte';
  import Dialog from './Dialog.svelte';
  import FileCard from './FileCard.svelte';

  type Props = { source: DataSource; runId: string; open?: boolean };
  let { source, runId, open = $bindable(false) }: Props = $props();

  let pack = $state<EvidencePack>();
  let building = $state(false);
  let done = $state<{ file: FileInfo; ledger: number }>();
  let failed = $state<string>();
  const denied = $derived(pack && !pack.policy.allowed ? pack.policy : undefined);

  $effect(() => {
    if (open && !pack) void source.getEvidencePack(runId).then((found) => (pack = found));
  });

  async function exportPack() {
    building = true;
    failed = undefined;
    try {
      done = await source.exportEvidencePack(runId);
    } catch (error) {
      failed = error instanceof Error ? error.message : String(error);
    } finally {
      building = false;
    }
  }
</script>

<Dialog bind:open title="Export the evidence pack" closeLabel="Close">
  {#if pack}
    <dl class="holds">
      {#each pack.holds as one (one.part)}
        <dt>{one.part}</dt>
        <dd>
          {one.detail}{#if one.hash}
            <code>{formatHashShort(one.hash)}</code>{/if}
        </dd>
      {/each}
      <dt>Classification</dt>
      <dd>{pack.classification ?? 'None'}</dd>
      <dt>Size</dt>
      <dd>{formatBytes(pack.size)}</dd>
    </dl>
    {#if denied}
      <p class="refused" role="alert">Denied by the policy {denied.policy}: {denied.reason}</p>
    {/if}
    {#if failed}<p class="refused" role="alert">{failed}</p>{/if}
    {#if building}<p class="quiet" role="status">Building the zip…</p>{/if}
    {#if done}
      <div class="done">
        <FileCard file={done.file} />
        <p class="quiet">Ledger entry {done.ledger} (export).</p>
      </div>
    {/if}
  {:else}
    <p class="quiet">Reading what the pack holds…</p>
  {/if}
  {#snippet actions({ close })}
    <Button
      variant="primary"
      loading={building}
      disabled={!pack || denied !== undefined || building || done !== undefined}
      onclick={exportPack}>Export</Button
    >
    <Button onclick={close}>Close</Button>
  {/snippet}
</Dialog>

<style>
  .holds {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: 0;
  }

  dt,
  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  dd {
    margin: 0;
    overflow-wrap: anywhere;
  }

  p {
    margin: var(--spacing-3) 0 0;
  }

  .refused {
    color: var(--color-stop);
  }

  .done {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
    margin-block-start: var(--spacing-3);
  }

  .done p {
    margin: 0;
  }
</style>
