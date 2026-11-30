<script lang="ts">
  // The case list (web-screens.md, /cases; WP-UI-01, part 2): find a subject and its case. The
  // pack names its subject, so the page says "Cases" only because the pack does.
  import { m } from '$lib/i18n/generated/messages.js';
  import EgressIndicator from '$lib/ui/components/EgressIndicator.svelte';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import SegmentedControl from '$lib/ui/components/SegmentedControl.svelte';
  import StatusMark, { RULE_VERDICTS } from '$lib/ui/components/StatusMark.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatDateTime } from '$lib/ui/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const subject = $derived(data.cases.subject);
  let shown = $state('all');
  const cases = $derived(
    shown === 'awaiting' ? data.cases.cases.filter((one) => one.awaiting) : data.cases.cases,
  );
</script>

<svelte:head><title>{`${subject.many} / ${m.app_name()}`}</title></svelte:head>

<div class="cases">
  <TopBar title={subject.many}>
    {#snippet end()}
      <EgressIndicator />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">{subject.many}</h1>
    {#if data.cases.cases.length}
      <SegmentedControl
        aria-label="Show"
        bind:value={shown}
        options={[
          { value: 'all', label: 'All' },
          { value: 'awaiting', label: 'Awaiting sign-off' },
        ]}
      />
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Identifier</th>
              <th scope="col">Type</th>
              <th scope="col">Pack</th>
              <th scope="col">Latest verdict</th>
              <th scope="col">Sign-off</th>
              <th scope="col">Last activity</th>
            </tr>
          </thead>
          <tbody>
            {#each cases as one (one.id)}
              <tr>
                <th scope="row"
                  ><Link href={`/cases/${encodeURIComponent(one.id)}`}>{one.identifier}</Link></th
                >
                <td>{one.type}</td>
                <td><code>{one.pack.name}@{one.pack.version}</code></td>
                <td>
                  {#if one.verdict}<StatusMark verdict={RULE_VERDICTS[one.verdict]} />{:else}<span
                      class="quiet">None yet</span
                    >{/if}
                </td>
                <td>{one.awaiting ? 'Awaiting' : ''}</td>
                <td>{formatDateTime(one.activity)}</td>
              </tr>
            {:else}
              <tr><td colspan="6" class="quiet">None is awaiting sign-off.</td></tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <EmptyState
        icon="subject"
        title={`No ${subject.many.toLowerCase()} yet`}
        detail={`A ${subject.one.toLowerCase()} appears here once its first evidence is added.`}
      />
    {/if}
  </div>
</div>

<style>
  .cases {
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

  tbody th {
    font-family: var(--font-mono);
  }

  .quiet {
    color: var(--color-ink-3);
  }
</style>
