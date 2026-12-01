<script lang="ts">
  // The case page (web-screens.md, /cases/[caseId]; WP-UI-01, part 3): a subject's history in one
  // place. The header names it, the history says what happened when, and the tabs hold its
  // evidence, what was read and how it was judged, its runs and its deliverables.
  import type { CaseEvent } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import EgressIndicator from '$lib/ui/components/EgressIndicator.svelte';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import FileCard from '$lib/ui/components/FileCard.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import StatusMark, { RULE_VERDICTS } from '$lib/ui/components/StatusMark.svelte';
  import Tabs from '$lib/ui/components/Tabs.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatDateTime } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const found = $derived(data.case);
  let tab = $state('evidence');
  const OUTCOMES = { released: 'Released', withheld: 'Withheld' };
  const reading = (one: { value: string; unit?: string }) =>
    [one.value, one.unit].filter(Boolean).join(' ');
  const opens = (event: CaseEvent) =>
    event.runId
      ? (`/runs/${encodeURIComponent(event.runId)}` as const)
      : event.evidenceId
        ? (`/evidence/${encodeURIComponent(event.evidenceId)}` as const)
        : undefined;
</script>

<svelte:head><title>{`${found.identifier} / ${m.app_name()}`}</title></svelte:head>

<div class="case">
  <TopBar title={found.identifier}>
    {#snippet end()}
      <EgressIndicator />
    {/snippet}
  </TopBar>
  <div class="page">
    <header>
      <h1>{found.identifier}</h1>
      <p class="meta">{found.type} · <code>{found.pack.name}@{found.pack.version}</code></p>
      {#if found.attributes.length}
        <dl>
          {#each found.attributes as one (one.label)}
            <dt>{one.label}</dt>
            <dd>{one.value}</dd>
          {/each}
        </dl>
      {/if}
    </header>
    <section aria-labelledby="history">
      <h2 id="history" class="section"><Icon name="case-history" size={14} />History</h2>
      {#if found.timeline.length}
        <ol class="timeline">
          {#each found.timeline as event, index (index)}
            {@const to = opens(event)}
            <li>
              <time datetime={event.at}>{formatDateTime(event.at)}</time>
              {#if to}<Link href={to}>{event.text}</Link>{:else}{event.text}{/if}
            </li>
          {/each}
        </ol>
      {:else}
        <p class="quiet">Nothing has happened on this case yet.</p>
      {/if}
    </section>
    <Tabs
      label="Case"
      bind:value={tab}
      tabs={[
        { value: 'evidence', label: 'Evidence', count: found.evidence.length },
        { value: 'observations', label: 'Observations', count: found.observations.length },
        { value: 'runs', label: 'Runs', count: found.runs.length },
        { value: 'deliverables', label: 'Deliverables', count: found.deliverables.length },
      ]}
    >
      {#snippet panel(item)}
        {#if item.value === 'evidence'}
          {#if found.evidence.length}
            <ul class="items">
              {#each found.evidence as one (one.id)}
                <li>
                  <Link href={`/evidence/${encodeURIComponent(one.id)}`}>{one.name}</Link>
                  <span class="meta"
                    >{one.kind} · {one.pages} pages · {one.observations} observations</span
                  >
                </li>
              {/each}
            </ul>
          {:else}
            <EmptyState
              icon="file-text"
              title="No evidence yet"
              detail="Evidence added to this case shows here, with what was read from it."
            />
          {/if}
        {:else if item.value === 'observations'}
          {#if found.observations.length}
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Parameter</th>
                    <th scope="col">Value</th>
                    <th scope="col">Rule</th>
                    <th scope="col">Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {#each found.observations as one (`${one.evidenceId} ${one.index}`)}
                    <tr>
                      <th scope="row">{one.parameter}</th>
                      <td>
                        <Link
                          href={`/evidence/${encodeURIComponent(one.evidenceId)}?box=${one.index}`}
                          >{reading(one)}</Link
                        >
                      </td>
                      <td>
                        {#if one.rule}<code>{one.rule}</code>{:else}<span class="quiet"
                            >No rule</span
                          >{/if}
                      </td>
                      <td
                        >{#if one.verdict}<StatusMark
                            verdict={RULE_VERDICTS[one.verdict]}
                          />{/if}</td
                      >
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {:else}
            <p class="quiet">Nothing has been read on this case yet.</p>
          {/if}
        {:else if item.value === 'deliverables'}
          {#if found.deliverables.length}
            <ul class="cards">
              {#each found.deliverables as file, index (index)}<li><FileCard {file} /></li>{/each}
            </ul>
          {:else}
            <p class="quiet">No deliverables yet.</p>
          {/if}
        {:else if found.runs.length}
          <ul class="items">
            {#each found.runs as one (one.id)}
              <li>
                <Link href={`/runs/${encodeURIComponent(one.id)}`}>{one.question}</Link>
                <span class="meta"
                  >{one.outcome ? OUTCOMES[one.outcome] : 'In progress'} · {formatDateTime(
                    one.at,
                  )}</span
                >
              </li>
            {/each}
          </ul>
        {:else}
          <p class="quiet">No runs on this case yet.</p>
        {/if}
      {/snippet}
    </Tabs>
  </div>
</div>

<style>
  .case {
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
    font-family: var(--font-mono);
    font-size: var(--text-title);
  }

  .meta,
  .quiet,
  dt,
  time {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  dl {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: var(--spacing-3) 0 0;
  }

  dd {
    margin: 0;
  }

  /* Section labels as on the audit sheet and the assessment: small mono capitals. */
  .section {
    display: flex;
    align-items: center;
    gap: var(--spacing-1);
    margin: 0 0 var(--spacing-2);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .timeline,
  .items {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .timeline li {
    display: grid;
    grid-template-columns: 11rem minmax(0, 1fr);
    gap: var(--spacing-3);
  }

  .items li {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .scroll {
    overflow-x: auto;
  }

  /* Observations as a compact table (design system: 28 px rows, small type). */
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

  .cards {
    display: flex;
    flex-wrap: wrap;
    gap: var(--spacing-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
</style>
