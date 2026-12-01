<script lang="ts">
  // The pack detail (web-screens.md, /packs/[packId]; WP-UI-13, part 3): what one pack contains
  // and proves. Read-only: editing its rules is Pack Studio's.
  import { m } from '$lib/i18n/generated/messages.js';
  import { getLocale } from '$lib/i18n/generated/runtime.js';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import Tabs from '$lib/ui/components/Tabs.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import {
    MISSING,
    formatAgo,
    formatHashFull,
    formatHashShort,
    toIntlLocale,
  } from '$lib/ui/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const pack = $derived(data.pack);
  let tab = $state('rules');
  const locale = toIntlLocale(getLocale());
</script>

<svelte:head><title>{`${pack.title} / ${m.app_name()}`}</title></svelte:head>

{#snippet hash(value: string)}
  <code title={formatHashFull(value)}>{formatHashShort(value)}</code>
{/snippet}

<div class="pack">
  <TopBar title={pack.title}>
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <header>
      <h1>{pack.title}</h1>
      <dl>
        <dt>Version</dt>
        <dd><code>{pack.version}</code></dd>
        <dt>Risk tier</dt>
        <dd>Tier {pack.tier}</dd>
        <dt>Locales</dt>
        <dd>{pack.locales.join(', ')}</dd>
        <dt>Minimum profile</dt>
        <dd>{pack.profile}</dd>
      </dl>
    </header>
    <Tabs
      label="Pack"
      bind:value={tab}
      tabs={[
        { value: 'rules', label: 'Rules', count: pack.rules.length },
        { value: 'vocabulary', label: 'Vocabulary' },
        { value: 'calculators', label: 'Calculators', count: pack.calculators.length },
        { value: 'tests', label: 'Tests' },
        { value: 'versions', label: 'Versions', count: pack.versions.length },
      ]}
    >
      {#snippet panel(item)}
        {#if item.value === 'rules'}
          {#if pack.rules.length}
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Rule</th>
                    <th scope="col">Parameter</th>
                    <th scope="col">Limits</th>
                    <th scope="col">Clause</th>
                    <th scope="col">Pack</th>
                    <th scope="col">Effective</th>
                    <th scope="col">Last fired</th>
                  </tr>
                </thead>
                <tbody>
                  {#each pack.rules as one (one.id)}
                    <tr>
                      <th scope="row"><code>{one.id}</code></th>
                      <td>{one.parameter}</td>
                      <td>{one.limits || MISSING}</td>
                      <td>{one.clause}</td>
                      <td><code>{pack.title}@{pack.version}</code> {@render hash(pack.hash)}</td>
                      <td><time datetime={one.effective}>{one.effective}</time></td>
                      <td>
                        {#if one.lastFired}
                          <time datetime={one.lastFired}
                            >{formatAgo(one.lastFired, { locale })}</time
                          >
                        {:else}Never{/if}
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {:else}
            <p class="quiet">This pack has no rules.</p>
          {/if}
        {:else if item.value === 'vocabulary'}
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Word for</th>
                  <th scope="col">One</th>
                  <th scope="col">Many</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Subject</th>
                  <td>{pack.vocabulary.subject.one}</td>
                  <td>{pack.vocabulary.subject.many}</td>
                </tr>
              </tbody>
            </table>
          </div>
        {:else if item.value === 'calculators'}
          {#if pack.calculators.length}
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Calculator</th>
                    <th scope="col">Inputs</th>
                    <th scope="col">Output</th>
                  </tr>
                </thead>
                <tbody>
                  {#each pack.calculators as one (one.name)}
                    <tr>
                      <th scope="row">{one.name}</th>
                      <td>{one.inputs.join(', ')}</td>
                      <td>{one.output || MISSING}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {:else}
            <p class="quiet">This pack has no calculators.</p>
          {/if}
        {:else if item.value === 'tests'}
          {#if pack.tests.passed || pack.tests.failed.length}
            <p>
              {pack.tests.passed} passed
              {#if pack.tests.failed.length}
                <span class="stop"
                  >· {pack.tests.failed.length} failing: {pack.tests.failed.join(', ')}</span
                >
              {/if}
            </p>
          {:else}
            <p class="quiet">This pack has no tests.</p>
          {/if}
        {:else if pack.versions.length}
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  <th scope="col">Hash</th>
                  <th scope="col">Signed by</th>
                  <th scope="col">Ledger entry</th>
                </tr>
              </thead>
              <tbody>
                {#each pack.versions as one (one.version)}
                  <tr>
                    <th scope="row"><code>{one.version}</code></th>
                    <td>{@render hash(one.hash)}</td>
                    <td>{one.signers.join(', ')}</td>
                    <td>{one.ledger}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {:else}
          <p class="quiet">No signed versions yet.</p>
        {/if}
      {/snippet}
    </Tabs>
  </div>
</div>

<style>
  .pack {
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

  h1 {
    margin: 0;
    font-size: var(--text-title);
  }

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

  dd,
  p {
    margin: 0;
  }

  .stop {
    color: var(--color-stop);
  }

  .scroll {
    overflow-x: auto;
  }

  /* Compact tables (design system: 28 px rows, small type). */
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
</style>
