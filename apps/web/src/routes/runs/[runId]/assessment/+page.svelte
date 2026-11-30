<script lang="ts">
  // The assessment (web-screens.md, /runs/[runId]/assessment; WP-UI-08): how the rules decided a
  // run, verdict by verdict, with every calculation step and the authority result. The Rule Engine
  // decides; the model never issues a verdict.
  import type { RuleVerdict } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import EgressIndicator from '$lib/ui/components/EgressIndicator.svelte';
  import IconButton from '$lib/ui/components/IconButton.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import StatusMark, { type Verdict } from '$lib/ui/components/StatusMark.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatHashShort } from '$lib/ui/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const MARKS: Record<RuleVerdict['verdict'], Verdict> = {
    PASS: 'pass',
    REVIEW: 'review',
    FAIL: 'fail',
    'NO DATA': 'no-data',
  };
  // Rows opened to show their rule as written.
  let open = $state<Record<string, boolean>>({});
  const reading = (one: { value?: string; unit?: string }) =>
    [one.value, one.unit].filter(Boolean).join(' ');
</script>

<svelte:head><title>{`Assessment / ${m.app_name()}`}</title></svelte:head>

<div class="assessment">
  <TopBar title="Assessment">
    {#snippet end()}
      <EgressIndicator />
    {/snippet}
  </TopBar>
  <div class="page">
    <h1 class="sr-only">Assessment: {data.run.question}</h1>
    <p class="meta">
      <Link href={`/runs/${encodeURIComponent(data.run.id)}`}>Back to the run</Link>
    </p>
    {#if data.assessment}
      {@const pack = data.assessment.pack}
      <p class="meta">
        Rules from <code>{pack.name}@{pack.version}</code>, pack hash
        <code>{formatHashShort(pack.hash)}</code>
      </p>
      <h2 class="section">Verdicts</h2>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Rule</th>
              <th scope="col">Parameter</th>
              <th scope="col">Value</th>
              <th scope="col">Limits</th>
              <th scope="col">Verdict</th>
              <th scope="col">Clause</th>
              <th scope="col">Disposition</th>
              <th scope="col"><span class="sr-only">Rule as written</span></th>
            </tr>
          </thead>
          <tbody>
            {#each data.assessment.verdicts as one (one.rule)}
              <tr>
                <th scope="row">{one.rule}</th>
                <td>{one.parameter}</td>
                <td>
                  {#if one.observation}
                    <Link
                      href={`/evidence/${encodeURIComponent(one.observation.evidenceId)}?box=${one.observation.index}`}
                      >{reading(one)}</Link
                    >
                  {:else if one.value}{reading(one)}{:else}<span class="quiet">Not read</span>{/if}
                </td>
                <td>{one.limits ?? ''}</td>
                <td><StatusMark verdict={MARKS[one.verdict]} /></td>
                <td>{one.clause}</td>
                <td>{one.disposition ?? ''}</td>
                <td>
                  <IconButton
                    icon={open[one.rule] ? 'caret-up' : 'caret-down'}
                    label={`Rule ${one.rule} as written`}
                    size="small"
                    aria-expanded={open[one.rule] ?? false}
                    aria-controls={`rule-${one.rule}`}
                    onclick={() => (open[one.rule] = !open[one.rule])}
                  />
                </td>
              </tr>
              {#if open[one.rule]}
                <tr id={`rule-${one.rule}`} class="definition">
                  <td colspan="8">
                    <ul>
                      {#each one.definition as line, index (index)}<li>{line}</li>{/each}
                    </ul>
                  </td>
                </tr>
              {/if}
            {/each}
          </tbody>
        </table>
      </div>
      {#if data.assessment.calculations?.length}
        <h2 class="section">Calculations</h2>
        {#each data.assessment.calculations as calculation, index (index)}
          <section class="block" aria-labelledby={`calculation-${index}`}>
            <h3 id={`calculation-${index}`}>{calculation.name}</h3>
            <dl>
              <dt>Inputs</dt>
              <dd>
                {#each calculation.inputs as input, at (at)}
                  <span class="input"
                    >{input.name} <span class="figure">{reading(input)}</span></span
                  >
                {/each}
              </dd>
              <dt>Steps</dt>
              <dd>
                <ol class="steps">
                  {#each calculation.steps as step, at (at)}<li>{step}</li>{/each}
                </ol>
              </dd>
              <dt>Output</dt>
              <dd class="figure">{reading(calculation.output)}</dd>
              {#if calculation.workbook}
                <dt>Workbook</dt>
                <dd>{calculation.workbook}</dd>
              {/if}
            </dl>
          </section>
        {/each}
      {/if}
      {#if data.assessment.authority}
        {@const authority = data.assessment.authority}
        <section class="block" aria-labelledby="authority">
          <h2 id="authority" class="section">Authority result</h2>
          <dl>
            <dt>{authority.parameter}</dt>
            <dd class="figure">{reading(authority)}</dd>
            <dt>Matched</dt>
            <dd>{authority.row}</dd>
            <dt>Clause</dt>
            <dd>{authority.clause} ({authority.rule})</dd>
            <dt>Requires</dt>
            <dd><strong>{authority.role}</strong></dd>
          </dl>
        </section>
      {/if}
    {:else}
      <p class="quiet">No rules applied to this run.</p>
    {/if}
  </div>
</div>

<style>
  .assessment {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  .page {
    inline-size: 100%;
    max-inline-size: 1040px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  .meta {
    margin-block-end: var(--spacing-4);
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .scroll {
    overflow-x: auto;
  }

  /* A compact table (design system: 28 px rows, small type), as for rules and observations. */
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
    vertical-align: middle;
    white-space: nowrap;
  }

  thead th {
    color: var(--color-ink-3);
  }

  tbody th {
    font-family: var(--font-mono);
  }

  .definition td {
    background-color: var(--color-tint);
    white-space: normal;
  }

  .definition ul {
    margin: 0;
    padding-inline-start: var(--spacing-4);
  }

  .quiet {
    color: var(--color-ink-3);
  }

  /* Section labels as on the audit sheet: small mono capitals. */
  .section {
    margin: var(--spacing-6) 0 var(--spacing-2);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .block {
    margin-block-end: var(--spacing-3);
    padding: var(--spacing-3) var(--spacing-4);
    border: 1px solid var(--color-line-1);
    border-radius: var(--radius-control);
    font-size: var(--text-small);
  }

  .block .section {
    margin-block-start: 0;
  }

  h3 {
    margin: 0 0 var(--spacing-2);
    font-size: var(--text-small);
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
  }

  .input + .input::before {
    content: ' · ';
    color: var(--color-ink-3);
  }

  .figure {
    font-variant-numeric: tabular-nums;
  }

  .steps {
    margin: 0;
    padding-inline-start: var(--spacing-4);
    font-family: var(--font-mono);
  }
</style>
