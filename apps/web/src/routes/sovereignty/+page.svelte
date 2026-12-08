<script lang="ts">
  // The Sovereignty page (web-screens.md, /sovereignty; WP-UI-04, part 1): that nothing is leaving
  // the building. A monitor that isn't running says it could not check, never zero; anything
  // switched on that could reach out shows in amber with where it may reach.
  import { m } from '$lib/i18n/generated/messages.js';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import StatusMark, { RULE_VERDICTS } from '$lib/ui/components/StatusMark.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatDateTime } from '$lib/ui/format';
  import { live, watchSovereignty } from '$lib/ui/sovereignty.svelte';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import { untrack } from 'svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  // The page starts from what it loaded, then takes each answer the live store gets after it
  // opened; an answer already in the store when it opened may be older than the load.
  let facts = $state(untrack(() => data.sovereignty));
  const before = untrack(() => live.facts);
  $effect(() => watchSovereignty());
  $effect(() => {
    if (live.facts && live.facts !== before) facts = live.facts;
  });
</script>

<svelte:head><title>{`Sovereignty / ${m.app_name()}`}</title></svelte:head>

<div class="sovereignty">
  <TopBar title="Sovereignty">
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Sovereignty</h1>
    <section class="view" aria-label="Sovereignty view">
      <p class="count">
        <Icon name="sovereignty" size={24} />
        {#if facts.external === undefined}
          <StatusMark verdict="unverified" /><span class="quiet"
            >: the egress monitor isn't running</span
          >
        {:else}
          <span
            >{facts.external} external {facts.external === 1 ? 'connection' : 'connections'}</span
          >
        {/if}
      </p>
      <p class="line" data-result={facts.canary.result}>
        Canary {facts.canary.result === 'blocked' ? 'blocked' : 'reached the outside'}, {formatDateTime(
          facts.canary.at,
        )}
      </p>
      {#if facts.sampledAt}<p class="line quiet">
          Last sample {formatDateTime(facts.sampledAt)}
        </p>{/if}
    </section>
    <section aria-labelledby="audit">
      <h2 id="audit" class="section">Surface audit</h2>
      <p class="quiet">Run {formatDateTime(facts.auditedAt)}</p>
      <ul class="list">
        {#each facts.audit as one, index (one.surface)}
          <li aria-labelledby={`surface-${index}`}>
            <span id={`surface-${index}`}>{one.surface}</span>
            <StatusMark verdict={RULE_VERDICTS[one.verdict]} />
            {#if one.detail}<span class="detail">{one.detail}</span>{/if}
          </li>
        {/each}
      </ul>
    </section>
    <section aria-labelledby="outbound">
      <h2 id="outbound" class="section">Outbound traffic</h2>
      <p>Default deny: <strong>{facts.defaultDeny ? 'on' : 'off'}</strong></p>
      {#if facts.connectors.length}
        <ul class="list">
          {#each facts.connectors as one, index (one.name)}
            <li data-switched-on="" aria-labelledby={`connector-${index}`}>
              <span id={`connector-${index}`}>{one.name}</span>
              <span>switched on, may reach {one.destinations.join(', ')}</span>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="quiet">No connector or web broker is switched on.</p>
      {/if}
    </section>
  </div>
</div>

<style>
  .sovereignty {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  .page {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-6);
    inline-size: 100%;
    max-inline-size: 1040px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  /* The sovereignty view, large: the count first, then the canary and the last sample. */
  .view {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    padding: var(--spacing-4);
    border: 1px solid var(--color-line-1);
    border-radius: var(--radius-control);
  }

  .count {
    display: flex;
    align-items: center;
    gap: var(--spacing-2);
    margin: 0;
    font-size: var(--text-title);
  }

  .line {
    margin: 0;
    font-size: var(--text-small);
  }

  [data-result='blocked'] {
    color: var(--color-ok);
  }

  [data-result='reached'] {
    color: var(--color-stop);
  }

  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  /* Section labels as elsewhere: small mono capitals. */
  .section {
    margin: 0 0 var(--spacing-2);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .list {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    margin: var(--spacing-2) 0 0;
    padding: 0;
    list-style: none;
  }

  .list li {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--spacing-1) var(--spacing-3);
  }

  .detail {
    color: var(--color-stop);
    font-size: var(--text-small);
  }

  /* Anything switched on that could reach out is amber (design system, caution). */
  [data-switched-on] {
    color: var(--color-caution);
  }
</style>
