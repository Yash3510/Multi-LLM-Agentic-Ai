<script lang="ts">
  // Pack Studio's draft workspace (web-screens.md, /studio/[packId]; WP-UI-14, part 1): the
  // draft's rules and tests, the tests always in view with the verdict each got, and what changed
  // against its base version.
  import type { StudioRule } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import StatusMark, { RULE_VERDICTS } from '$lib/ui/components/StatusMark.svelte';
  import Tabs from '$lib/ui/components/Tabs.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { MISSING } from '$lib/ui/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const WORDS = { PASS: 'Pass', REVIEW: 'Review', FAIL: 'Fail' };

  const draft = $derived(data.draft);
  let tab = $state('rules');
  const passing = $derived(draft.tests.filter((one) => one.got === one.expect).length);
  const unitOf = (id: string) => draft.rules.find((one) => one.id === id)?.unit ?? '';
  // A band rule reads from its bands; the others as written.
  const reads = (rule: StudioRule) =>
    rule.bands
      ? rule.bands
          .map((band, index) =>
            band.upTo === undefined
              ? `above: ${band.verdict}`
              : `${index ? 'up to' : 'Up to'} ${band.upTo} ${rule.unit ?? ''}: ${band.verdict}`,
          )
          .join('; ')
      : rule.limits;
</script>

<svelte:head><title>{`${draft.title} draft / ${m.app_name()}`}</title></svelte:head>

<div class="workspace">
  <TopBar title={`${draft.title} draft`}>
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <header>
      <h1>{draft.title}</h1>
      <p class="quiet">Draft from version {draft.base.version}</p>
      <p><Link href={`/studio/${encodeURIComponent(draft.packId)}/sign`}>Save and sign</Link></p>
    </header>
    <div class="columns">
      <div class="main">
        <Tabs
          label="Draft"
          bind:value={tab}
          tabs={[
            { value: 'rules', label: 'Rules', count: draft.rules.length },
            { value: 'tests', label: 'Tests', count: draft.tests.length },
          ]}
        >
          {#snippet panel(item)}
            {#if item.value === 'rules'}
              {#if draft.rules.length}
                <div class="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Rule</th>
                        <th scope="col">Parameter</th>
                        <th scope="col">Type</th>
                        <th scope="col">Limits</th>
                      </tr>
                    </thead>
                    <tbody>
                      {#each draft.rules as one (one.id)}
                        <tr>
                          <th scope="row">
                            {#if one.bands}
                              <Link
                                href={`/studio/${encodeURIComponent(draft.packId)}/rules/${encodeURIComponent(one.id)}`}
                                ><code>{one.id}</code></Link
                              >
                            {:else}<code>{one.id}</code>{/if}
                          </th>
                          <td>{one.parameter}</td>
                          <td>{one.type}</td>
                          <td>{reads(one) || MISSING}</td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>
              {:else}
                <p class="quiet">This pack has no rules yet.</p>
              {/if}
            {:else if draft.tests.length}
              <div class="scroll">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Test</th>
                      <th scope="col">Rule</th>
                      <th scope="col">Value</th>
                      <th scope="col">Expected</th>
                    </tr>
                  </thead>
                  <tbody>
                    {#each draft.tests as one (one.id)}
                      <tr>
                        <th scope="row">{one.name}</th>
                        <td><code>{one.rule}</code></td>
                        <td>{one.value} {unitOf(one.rule)}</td>
                        <td>{one.expect}</td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
            {:else}
              <p class="quiet">This pack has no tests yet.</p>
            {/if}
          {/snippet}
        </Tabs>
        <section aria-labelledby="changes">
          <h2 id="changes" class="section">Changes against version {draft.base.version}</h2>
          {#if draft.changes.length}
            <ul class="changes">
              {#each draft.changes as one, index (index)}
                <li>
                  <code>{one.rule}</code>
                  {one.what}: <del>{one.before}</del> → <ins>{one.after}</ins>
                </li>
              {/each}
            </ul>
          {:else}
            <p class="quiet">No changes yet.</p>
          {/if}
        </section>
      </div>
      <aside aria-label="Tests" class="tests">
        <h2 class="section">Tests</h2>
        <p class="summary" data-failing={passing < draft.tests.length || undefined}>
          {passing} of {draft.tests.length} tests pass
        </p>
        <ul>
          {#each draft.tests as one (one.id)}
            <li data-failing={one.got !== one.expect || undefined}>
              <span class="test">{one.name}</span>
              <!-- The outcome comes first, so a passing test's red "Fail" reads as expected. -->
              <span class="result">
                {one.got === one.expect ? 'Passes' : 'Fails'}: expected {WORDS[one.expect]}, got
                <StatusMark verdict={RULE_VERDICTS[one.got]} />
              </span>
            </li>
          {/each}
        </ul>
      </aside>
    </div>
  </div>
</div>

<style>
  .workspace {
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

  h1 {
    margin: 0;
    font-size: var(--text-title);
  }

  p {
    margin: 0;
  }

  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  /* The tests stay docked beside every tab, and go under them when the page is narrow. */
  .columns {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 20rem;
    gap: var(--spacing-6);
    align-items: start;
  }

  @media (width < 64rem) {
    .columns {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  .main {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-6);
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

  .changes,
  .tests ul {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-small);
  }

  del {
    color: var(--color-stop);
  }

  ins {
    color: var(--color-ok);
    text-decoration: none;
  }

  .tests {
    padding: var(--spacing-3);
    border: 1px solid var(--color-line-1);
    border-radius: 8px;
  }

  .summary {
    margin-block-end: var(--spacing-3);
    color: var(--color-ok);
    font-size: var(--text-small);
  }

  .summary[data-failing] {
    color: var(--color-stop);
  }

  .tests li {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .result {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-1);
    color: var(--color-ink-3);
  }

  li[data-failing] .result {
    color: var(--color-stop);
  }
</style>
