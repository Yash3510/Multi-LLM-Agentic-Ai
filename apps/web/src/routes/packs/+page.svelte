<script lang="ts">
  // The pack registry (web-screens.md, /packs; WP-UI-13, part 1): the installed packs, whether
  // each can be trusted (signatures, tests), and which are active. Activating asks first and names
  // the ledger entry it writes; a refusal says why. Only an Admin is offered the switch, and the
  // server decides in the end.
  import { untrack } from 'svelte';
  import { data as source, type Pack } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import Button from '$lib/ui/components/Button.svelte';
  import ConfirmDialog from '$lib/ui/components/ConfirmDialog.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import { loadWorkingPack } from '$lib/ui/working-pack.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  let packs = $state(untrack(() => data.packs));
  const admin = $derived(data.user?.role === 'admin');
  const KINDS = { sector: 'Sector', 'cross-sector': 'Cross-sector' };
  let asking = $state<{ pack: Pack; active: boolean }>();
  let outcome = $state<{ refused: boolean; text: string }>();

  async function confirm() {
    const ask = asking;
    asking = undefined;
    if (!ask) return;
    try {
      const done = await source.setPackActive(ask.pack.id, ask.active);
      packs = packs.map((one) => (one.id === done.pack.id ? done.pack : one));
      // The switcher lists the active packs, so it asks again.
      void loadWorkingPack();
      const entry = ask.active ? 'pack.activate' : 'pack.deactivate';
      const state = done.pack.active ? 'active' : 'not active';
      outcome = {
        refused: false,
        text: `${done.pack.title} is ${state}: ledger entry ${done.ledger} (${entry}).`,
      };
    } catch (error) {
      outcome = { refused: true, text: error instanceof Error ? error.message : String(error) };
    }
  }
</script>

<svelte:head><title>{`Packs / ${m.app_name()}`}</title></svelte:head>

<div class="packs">
  <TopBar title="Packs">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Packs</h1>
    <p class="studio-link"><Link href="/studio">Pack Studio</Link></p>
    {#if outcome}
      <p
        class="outcome"
        role={outcome.refused ? 'alert' : 'status'}
        data-refused={outcome.refused || undefined}
      >
        {outcome.text}
      </p>
    {/if}
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Pack</th>
            <th scope="col">Kind</th>
            <th scope="col">Version</th>
            <th scope="col">Risk tier</th>
            <th scope="col">Signatures</th>
            <th scope="col">Tests</th>
            <th scope="col">Active</th>
            <th scope="col">Needs</th>
          </tr>
        </thead>
        <tbody>
          {#each packs as one (one.id)}
            <tr>
              <th scope="row"
                ><span class="name"
                  ><Icon name="pack" size={16} /><Link href={`/packs/${encodeURIComponent(one.id)}`}
                    >{one.title}</Link
                  ></span
                ></th
              >
              <td>{KINDS[one.kind]}</td>
              <td><code>{one.version}</code></td>
              <td>Tier {one.tier}</td>
              <td>
                {one.signatures.author ?? 'Unsigned'} ·
                {#if one.signatures.approver}{one.signatures.approver}{:else}<span class="caution"
                    >Not approved</span
                  >{/if}
              </td>
              <td>
                {one.tests.passed} passed
                {#if one.tests.failed.length}
                  <span class="stop"
                    >{one.tests.failed.length} failing: {one.tests.failed.join(', ')}</span
                  >
                {/if}
              </td>
              <td>
                <span class="state">
                  {#if one.active}Active{/if}
                  {#if admin}
                    <Button
                      variant="secondary"
                      size="small"
                      aria-label={`${one.active ? 'Deactivate' : 'Activate'} ${one.title}`}
                      onclick={() => (asking = { pack: one, active: !one.active })}
                      >{one.active ? 'Deactivate' : 'Activate'}</Button
                    >
                  {/if}
                </span>
              </td>
              <td>{one.dependencies.join(', ')}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>
</div>

<ConfirmDialog
  open={asking !== undefined}
  title={asking
    ? `${asking.active ? 'Activate' : 'Deactivate'} ${asking.pack.title} ${asking.pack.version}?`
    : ''}
  message={asking
    ? `This writes the ledger entry ${asking.active ? 'pack.activate' : 'pack.deactivate'}.`
    : ''}
  confirmLabel={asking?.active === false ? 'Deactivate' : 'Activate'}
  onconfirm={confirm}
  oncancel={() => (asking = undefined)}
/>

<style>
  .packs {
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

  .studio-link {
    margin: 0;
    align-self: flex-end;
    font-size: var(--text-small);
  }

  .outcome {
    margin: 0;
    color: var(--color-ok);
    font-size: var(--text-small);
  }

  .outcome[data-refused] {
    color: var(--color-stop);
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

  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-2);
  }

  .state {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-2);
  }

  .caution {
    color: var(--color-caution);
  }

  .stop {
    color: var(--color-stop);
  }
</style>
