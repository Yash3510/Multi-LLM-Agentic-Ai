<script lang="ts">
  // The approval queue (web-screens.md, /approvals; WP-UI-10, part 1): every pending approval the
  // person may see, oldest first, which are theirs to decide and which they asked for. Each opens
  // its run's sign-off page, where the decision is made.
  import type { AccessRole } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { getLocale } from '$lib/i18n/generated/runtime.js';
  import { ACCESS_ROLES } from '$lib/ui/components/AccessList.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import SegmentedControl from '$lib/ui/components/SegmentedControl.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { MISSING, formatAgo, toIntlLocale } from '$lib/ui/format';
  import { working } from '$lib/ui/working-pack.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const locale = toIntlLocale(getLocale());
  const STATES = {
    pending: 'Pending',
    'second-person': 'Needs a second person',
    'higher-role': 'Needs a higher role',
  };
  // A role in the working pack's name; one it doesn't rename keeps the core name.
  const nameOf = (role: AccessRole) =>
    working.pack?.vocabulary.roles?.[role] ??
    ACCESS_ROLES.find(([one]) => one === role)?.[1] ??
    role;
  let shown = $state('all');
  const approvals = $derived(
    data.queue.approvals.filter((one) =>
      shown === 'for-me' ? one.forMe : shown === 'asked' ? one.mine : true,
    ),
  );
</script>

<svelte:head><title>{`Approvals / ${m.app_name()}`}</title></svelte:head>

<div class="approvals">
  <TopBar title="Approvals">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Approvals</h1>
    {#if data.queue.approvals.length}
      <SegmentedControl
        aria-label="Show"
        bind:value={shown}
        options={[
          { value: 'all', label: 'All' },
          { value: 'for-me', label: 'For me to decide' },
          { value: 'asked', label: 'I asked for' },
        ]}
      />
    {/if}
    {#if approvals.length}
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">What</th>
              <th scope="col">Pack</th>
              <th scope="col">Classification</th>
              <th scope="col">Who decides</th>
              <th scope="col">Requested by</th>
              <th scope="col">Waiting</th>
              <th scope="col">State</th>
            </tr>
          </thead>
          <tbody>
            {#each approvals as one (one.runId)}
              <tr>
                <th scope="row">
                  <span class="what">
                    <Link href={`/runs/${encodeURIComponent(one.runId)}/sign-off`}
                      >{one.question}</Link
                    >
                    {#if one.subject}<span class="quiet">{one.subject}</span>{/if}
                  </span>
                </th>
                <td><code>{one.pack.name}@{one.pack.version}</code></td>
                <td>{one.classification ?? MISSING}</td>
                <td>{nameOf(one.gateRole)}</td>
                <td>{one.requestedBy}</td>
                <td><time datetime={one.since}>{formatAgo(one.since, { locale })}</time></td>
                <td>{STATES[one.state]}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <div class="empty">
        <p>
          {shown === 'asked' ? 'Nothing you asked for is waiting.' : 'Nothing is waiting for you.'}
        </p>
        <p class="quiet">
          {data.queue.roles.length
            ? `Checked against your roles: ${data.queue.roles.map(nameOf).join(', ')}.`
            : 'You hold no access roles, so nothing is routed to you.'}
        </p>
      </div>
    {/if}
  </div>
</div>

<style>
  .approvals {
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

  /* Approvals at comfortable density (design system: 40 px rows). */
  table {
    inline-size: 100%;
    border-collapse: collapse;
    font-size: var(--text-ui);
  }

  th,
  td {
    block-size: 40px;
    padding: var(--spacing-2);
    border-block-end: 1px solid var(--color-line-1);
    text-align: start;
    white-space: nowrap;
  }

  thead th {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .what {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-weight: normal;
  }

  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .empty p {
    margin: 0 0 var(--spacing-1);
  }
</style>
