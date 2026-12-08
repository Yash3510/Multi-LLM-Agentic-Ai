<script lang="ts">
  // Pack Studio's home (web-screens.md, /studio; WP-UI-14): the packs the person may author, each
  // with its signed version and any open draft, and a way to start or continue one; for a Pack
  // Approver, the versions waiting for their signature (part 4).
  import { untrack } from 'svelte';
  import { goto } from '$app/navigation';
  import { data as source, type StudioHome } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { appHref } from '$lib/ui/app-href';
  import { roleName } from '$lib/ui/components/AccessList.svelte';
  import ApproveVersionDialog from '$lib/ui/components/ApproveVersionDialog.svelte';
  import Button from '$lib/ui/components/Button.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  let refused = $state<string>();
  let waiting = $state(untrack(() => data.home.waiting));
  let approving = $state<StudioHome['waiting'][number]>();
  let open = $state(false);
  const counted = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`;

  async function start(id: string) {
    refused = undefined;
    try {
      await source.startDraft(id);
      await goto(appHref(`/studio/${encodeURIComponent(id)}`));
    } catch (error) {
      refused = error instanceof Error ? error.message : String(error);
    }
  }
</script>

<svelte:head><title>{`Pack Studio / ${m.app_name()}`}</title></svelte:head>

<div class="studio">
  <TopBar title="Pack Studio">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Pack Studio</h1>
    {#if !data.home.author && !data.home.approver}
      <p>
        Pack Studio is for people with the {roleName('pack-author')} or {roleName('pack-approver')} role.
      </p>
      <p class="quiet">An admin gives it in People, on the Access roles tab.</p>
    {/if}
    {#if data.home.approver}
      <section aria-labelledby="waiting">
        <h2 id="waiting" class="section">Waiting for an approver's signature</h2>
        {#if waiting.length}
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Pack</th>
                  <th scope="col">Version</th>
                  <th scope="col">Signed by</th>
                  <th scope="col">Ledger entry</th>
                  <th scope="col"><span class="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {#each waiting as one (`${one.packId}@${one.version}`)}
                  <tr>
                    <th scope="row">{one.title}</th>
                    <td><code>{one.version}</code></td>
                    <td>{one.author}</td>
                    <td>{one.ledger}</td>
                    <td>
                      <Button
                        size="small"
                        aria-label={`Approve ${one.title} ${one.version}`}
                        onclick={() => {
                          approving = one;
                          open = true;
                        }}>Approve</Button
                      >
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {:else}
          <p class="quiet">Nothing is waiting for your signature.</p>
        {/if}
      </section>
    {/if}
    {#if data.home.author}
      {#if refused}<p class="refused" role="alert">{refused}</p>{/if}
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Pack</th>
              <th scope="col">Signed version</th>
              <th scope="col">Draft</th>
              <th scope="col"><span class="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {#each data.home.packs as one (one.id)}
              <tr>
                <th scope="row">{one.title}</th>
                <td><code>{one.version}</code></td>
                <td>
                  {#if one.draft}
                    Draft from {one.draft.base}: {counted(one.draft.changes, 'change')}, {counted(
                      one.draft.failing,
                      'failing test',
                    )}
                  {:else}<span class="quiet">No draft</span>{/if}
                </td>
                <td>
                  {#if one.draft}
                    <Link
                      href={`/studio/${encodeURIComponent(one.id)}`}
                      aria-label={`Continue the draft of ${one.title}`}>Continue the draft</Link
                    >
                  {:else}
                    <Button
                      size="small"
                      aria-label={`Start a draft of ${one.title} from version ${one.version}`}
                      onclick={() => start(one.id)}>Start a draft from version {one.version}</Button
                    >
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
</div>

{#if approving}
  <ApproveVersionDialog
    {source}
    version={approving}
    bind:open
    onapproved={() =>
      (waiting = waiting.filter(
        (one) => !(one.packId === approving?.packId && one.version === approving?.version),
      ))}
  />
{/if}

<style>
  .studio {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  .page {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-3);
    inline-size: 100%;
    max-inline-size: 1040px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  p {
    margin: 0;
  }

  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .refused {
    color: var(--color-stop);
    font-size: var(--text-small);
  }

  .section {
    margin: 0 0 var(--spacing-2);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .scroll {
    overflow-x: auto;
  }

  /* A list at default density (design system: 32 px rows, the UI's type). */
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
</style>
