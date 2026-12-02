<script lang="ts">
  // The ledger (web-screens.md, /ledger; WP-UI-12, part 1): the hash chain, every recorded action in
  // order with its hashes, and whether the chain is intact. A row opens inline to its full hashes
  // and refs, and `?at=` opens with that entry open. A broken entry is a stop row, never hidden.
  // The filters (part 2) live in the address, so a filtered view can be shared or undone.
  import { untrack } from 'svelte';
  import { SvelteSet } from 'svelte/reactivity';
  import { goto } from '$app/navigation';
  import { m } from '$lib/i18n/generated/messages.js';
  import { getLocale } from '$lib/i18n/generated/runtime.js';
  import { appHref } from '$lib/ui/app-href';
  import Link from '$lib/ui/components/Link.svelte';
  import Select from '$lib/ui/components/Select.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import {
    MISSING,
    formatDateTime,
    formatHashFull,
    formatHashShort,
    toIntlLocale,
  } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const locale = toIntlLocale(getLocale());
  const view = $derived(data.ledger);
  const GROUPS = [
    ['run', 'Run'],
    ['decisions', 'Decisions'],
    ['calls', 'Calls'],
    ['evidence', 'Evidence'],
    ['sign-off', 'Sign-off'],
    ['packs', 'Packs'],
    ['skills', 'Skills'],
    ['administration', 'Administration'],
  ];
  const ALL = 'all';
  type Filter = 'group' | 'run' | 'case' | 'pack';
  const filters = $derived(data.filters);
  // Each filter's choices: every value the entries carry.
  const values = (pick: (one: (typeof view.entries)[number]) => string | undefined) =>
    [...new Set(view.entries.map(pick).filter((one) => one !== undefined))].sort();
  const choices = $derived({
    group: GROUPS.map(([value, label]) => ({ value, label })),
    run: values((one) => one.run).map((value) => ({ value, label: value })),
    case: values((one) => one.case).map((value) => ({ value, label: value })),
    pack: values((one) => one.refs.pack).map((value) => ({ value, label: value })),
  });
  const entries = $derived(
    view.entries.filter(
      (one) =>
        (!filters.group || one.group === filters.group) &&
        (!filters.run || one.run === filters.run) &&
        (!filters.case || one.case === filters.case) &&
        (!filters.pack || one.refs.pack === filters.pack),
    ),
  );
  const named = $derived(
    [
      filters.group && `group ${GROUPS.find(([value]) => value === filters.group)?.[1]}`,
      filters.run && `run ${filters.run}`,
      filters.case && `case ${filters.case}`,
      filters.pack && `pack ${filters.pack}`,
    ]
      .filter(Boolean)
      .join(', '),
  );

  function filter(name: Filter, value: string) {
    const kept = (['group', 'run', 'case', 'pack'] as const).flatMap((key) => {
      const chosen = key === name ? value : filters[key];
      return chosen && chosen !== ALL ? [[key, chosen]] : [];
    });
    const query = new URLSearchParams(kept).toString();
    void goto(appHref(query ? `/ledger?${query}` : '/ledger'), { keepFocus: true, noScroll: true });
  }

  const broken = $derived(view.chain.state === 'broken' ? view.chain.at : undefined);
  const open = new SvelteSet<number>(untrack(() => (data.at ? [data.at] : [])));
  // A link to another entry (`?at=`) opens it too.
  $effect(() => {
    const at = data.at;
    if (at) untrack(() => open.add(at));
  });

  function toggle(seq: number) {
    if (!open.delete(seq)) open.add(seq);
  }
</script>

<svelte:head><title>{`Ledger / ${m.app_name()}`}</title></svelte:head>

<div class="ledger">
  <TopBar title="Ledger">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Ledger</h1>
    {#if view.chain.state === 'broken'}
      <p class="status" role="alert" data-state="broken">
        The chain is broken at entry {view.chain.at}.
      </p>
    {:else if view.chain.state === 'intact'}
      <p class="status" data-state="intact">
        The chain is intact through entry {view.chain.to}.{#if view.checkpoint}
          Signed up to entry {view.checkpoint.seq} at {formatDateTime(view.checkpoint.at, {
            locale,
          })}.{/if}
      </p>
    {:else}
      <p class="status" data-state="unchecked">The chain could not be checked.</p>
    {/if}
    <div class="filters">
      {#each [['group', 'Group'], ['run', 'Run'], ['case', 'Case'], ['pack', 'Pack']] as const as [name, label] (name)}
        <Select
          aria-label={label}
          options={[{ value: ALL, label: `Every ${label.toLowerCase()}` }, ...choices[name]]}
          value={filters[name] ?? ALL}
          onValueChange={(value) => filter(name, value)}
        />
      {/each}
    </div>
    {#if !entries.length}
      <p class="empty">
        No entries match these filters: {named}.
        <Link href="/ledger">Show every entry</Link>
      </p>
    {:else}
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Entry</th>
              <th scope="col">Time</th>
              <th scope="col">Actor</th>
              <th scope="col">Type</th>
              <th scope="col">Run</th>
              <th scope="col">Input</th>
              <th scope="col">Output</th>
              <th scope="col">Previous</th>
              <th scope="col">Sealed</th>
              <th scope="col"><span class="sr-only">Details</span></th>
            </tr>
          </thead>
          <tbody>
            {#each entries as one (one.seq)}
              {@const shown = open.has(one.seq)}
              <tr data-broken={one.seq === broken || undefined}>
                <th scope="row"><code>{one.seq}</code></th>
                <td><time datetime={one.at}>{formatDateTime(one.at, { locale })}</time></td>
                <td>{one.actor}</td>
                <td><code>{one.type}</code></td>
                <td>
                  {#if one.run}<Link href={`/runs/${encodeURIComponent(one.run)}`}>{one.run}</Link
                    >{:else}{MISSING}{/if}
                </td>
                <td><code>{formatHashShort(one.inputs)}</code></td>
                <td><code>{formatHashShort(one.outputs)}</code></td>
                <td>
                  <Link
                    href={`/ledger?at=${one.seq - 1}`}
                    aria-label={`Previous: ${formatHashShort(one.prev)}`}
                    ><code>{formatHashShort(one.prev)}</code></Link
                  >
                </td>
                <td>
                  {#if one.sealed}<span class="sealed"
                      ><Icon name="signature-verified" size={14} />Sealed</span
                    >{/if}
                </td>
                <td>
                  <button
                    type="button"
                    class="toggle"
                    aria-expanded={shown}
                    aria-label={`${shown ? 'Close' : 'Open'} entry ${one.seq}`}
                    onclick={() => toggle(one.seq)}
                    ><Icon name={shown ? 'caret-up' : 'caret-down'} size={14} /></button
                  >
                </td>
              </tr>
              {#if shown}
                <tr class="detail">
                  <td colspan="10">
                    <dl>
                      <dt>Hash</dt>
                      <dd><code>{formatHashFull(one.hash)}</code></dd>
                      <dt>Previous</dt>
                      <dd><code>{formatHashFull(one.prev)}</code></dd>
                      {#if one.inputs}<dt>Input</dt>
                        <dd><code>{formatHashFull(one.inputs)}</code></dd>{/if}
                      {#if one.outputs}<dt>Output</dt>
                        <dd><code>{formatHashFull(one.outputs)}</code></dd>{/if}
                      {#if one.case}<dt>Case</dt>
                        <dd><code>{one.case}</code></dd>{/if}
                      {#each Object.entries(one.refs) as [name, value] (name)}
                        <dt>{name}</dt>
                        <dd>{value}</dd>
                      {/each}
                    </dl>
                  </td>
                </tr>
              {/if}
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
</div>

<style>
  .ledger {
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
    max-inline-size: 1200px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  .status {
    margin: 0;
    color: var(--color-ok);
    font-size: var(--text-small);
  }

  .status[data-state='broken'] {
    color: var(--color-stop);
  }

  .status[data-state='unchecked'] {
    color: var(--color-caution);
  }

  .filters {
    display: flex;
    flex-wrap: wrap;
    gap: var(--spacing-2);
  }

  .empty {
    margin: 0;
    color: var(--color-ink-3);
  }

  .scroll {
    overflow-x: auto;
  }

  /* A compact table (design system: 28 px rows, small type). */
  table {
    inline-size: 100%;
    border-collapse: collapse;
    font-size: var(--text-small);
  }

  th,
  td {
    block-size: 28px;
    padding: var(--spacing-1) var(--spacing-2);
    border-block-end: 1px solid var(--color-line-1);
    text-align: start;
    white-space: nowrap;
  }

  thead th {
    color: var(--color-ink-3);
  }

  tr[data-broken] {
    color: var(--color-stop);
  }

  .sealed {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-1);
  }

  .toggle {
    display: inline-flex;
    padding: var(--spacing-1);
    border: 0;
    background: none;
    color: var(--color-ink-3);
    cursor: pointer;
  }

  .detail td {
    block-size: auto;
    padding: var(--spacing-2) var(--spacing-4);
    white-space: normal;
  }

  dl {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: 0;
  }

  dt {
    color: var(--color-ink-3);
  }

  dd {
    margin: 0;
    overflow-wrap: anywhere;
  }
</style>
