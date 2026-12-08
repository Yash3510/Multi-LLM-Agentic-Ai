<script lang="ts">
  // The approver's signature (web-screens.md, /studio/[packId]/sign; WP-UI-14, part 4): the same
  // fail-closed pattern as the sign-off panel, so only the typed word "approve" signs. Its author
  // can't be its approver; the source says so when asked.
  import type { DataSource, StudioHome } from '$lib/data';
  import Button from './Button.svelte';
  import Dialog from './Dialog.svelte';
  import Field from './Field.svelte';
  import TextInput from './TextInput.svelte';

  type Props = {
    source: DataSource;
    version: StudioHome['waiting'][number];
    open?: boolean;
    onapproved?: () => void;
  };
  let { source, version, open = $bindable(false), onapproved }: Props = $props();

  let word = $state('');
  let approving = $state(false);
  let ledger = $state<number>();
  let refused = $state<string>();
  const ready = $derived(word.trim().toLowerCase() === 'approve');

  async function approve() {
    if (!ready) return;
    approving = true;
    refused = undefined;
    try {
      ({ ledger } = await source.approveVersion(version.packId, version.version));
      onapproved?.();
    } catch (error) {
      refused = error instanceof Error ? error.message : String(error);
    } finally {
      approving = false;
    }
  }
</script>

<Dialog bind:open title={`Approve ${version.title} ${version.version}`} closeLabel="Close">
  <p>Its author, {version.author}, signed it. Your signature makes it installable.</p>
  {#if ledger !== undefined}
    <p class="done" role="status">Approved: ledger entry {ledger}.</p>
  {:else}
    <Field label="Type approve to sign">
      <TextInput bind:value={word} autocomplete="off" />
    </Field>
    {#if refused}<p class="refused" role="alert">{refused}</p>{/if}
  {/if}
  {#snippet actions()}
    <Button
      variant="primary"
      loading={approving}
      disabled={!ready || approving || ledger !== undefined}
      onclick={approve}>Approve</Button
    >
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0 0 var(--spacing-3);
  }

  .done {
    color: var(--color-ok);
  }

  .refused {
    margin-block-start: var(--spacing-2);
    color: var(--color-stop);
    font-size: var(--text-small);
  }
</style>
