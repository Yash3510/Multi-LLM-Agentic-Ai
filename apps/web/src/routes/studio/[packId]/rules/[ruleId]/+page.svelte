<script lang="ts">
  // The rule editor (web-screens.md, /studio/[packId]/rules/[ruleId]; WP-UI-14, part 2): one rule,
  // each band with its limit, verdict, clause and disposition, the limits applied one at a time.
  // The rule's tests stay beside it, rerun after each change, and the changes against the signed
  // version are marked. A refused limit says why on its field.
  import { untrack } from 'svelte';
  import { data as source, FieldError } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import Button from '$lib/ui/components/Button.svelte';
  import Field from '$lib/ui/components/Field.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import StatusMark, { RULE_VERDICTS } from '$lib/ui/components/StatusMark.svelte';
  import TextInput from '$lib/ui/components/TextInput.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const WORDS = { PASS: 'Pass', REVIEW: 'Review', FAIL: 'Fail' };

  let draft = $state(untrack(() => data.draft));
  const rule = $derived(draft.rules.find((one) => one.id === data.ruleId));
  const bands = $derived(rule?.bands ?? []);
  const tests = $derived(draft.tests.filter((one) => one.rule === data.ruleId));
  const passing = $derived(tests.filter((one) => one.got === one.expect).length);
  const changes = $derived(draft.changes.filter((one) => one.rule === data.ruleId));
  let limits = $state<string[]>(
    untrack(() =>
      (data.draft.rules.find((one) => one.id === data.ruleId)?.bands ?? []).map((band) =>
        band.upTo === undefined ? '' : String(band.upTo),
      ),
    ),
  );
  let refused = $state<Record<number, string>>({});
  let applying = $state<number>();
  const label = (index: number) =>
    `Band ${index + 1}'s limit${rule?.unit ? ` (${rule.unit})` : ''}`;

  async function apply(index: number) {
    applying = index;
    try {
      draft = await source.setBandLimit(
        draft.packId,
        data.ruleId,
        index,
        Number(limits[index].trim() || Number.NaN),
      );
      refused = { ...refused, [index]: '' };
    } catch (error) {
      const text = error instanceof Error ? error.message : String(error);
      refused = { ...refused, [index]: error instanceof FieldError ? text : text };
    } finally {
      applying = undefined;
    }
  }
</script>

<svelte:head><title>{`${data.ruleId} / ${draft.title} draft / ${m.app_name()}`}</title></svelte:head
>

<div class="editor">
  <TopBar title={`${draft.title} draft · ${data.ruleId}`}>
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <header>
      <p class="quiet">
        <Link href={`/studio/${encodeURIComponent(draft.packId)}`}>Back to the draft</Link>
      </p>
      <h1>{data.ruleId} · {rule?.parameter}</h1>
      <p class="quiet">{rule?.type} rule{rule?.unit ? `, in ${rule.unit}` : ''}</p>
    </header>
    <div class="columns">
      <div class="main">
        <ol class="bands" aria-label="Bands">
          {#each bands as band, index (index)}
            <li>
              {#if band.upTo !== undefined}
                <form
                  class="limit"
                  onsubmit={(event) => {
                    event.preventDefault();
                    void apply(index);
                  }}
                >
                  <Field label={label(index)} error={refused[index] || undefined}>
                    <TextInput bind:value={limits[index]} inputmode="decimal" />
                  </Field>
                  <Button
                    type="submit"
                    size="small"
                    loading={applying === index}
                    aria-label={`Apply band ${index + 1}'s limit`}>Apply</Button
                  >
                </form>
              {:else}
                <p class="above">Above the band before</p>
              {/if}
              <p class="gives">
                <StatusMark verdict={RULE_VERDICTS[band.verdict]} />
                clause {band.clause}{band.disposition ? ` · ${band.disposition}` : ''}
              </p>
            </li>
          {/each}
        </ol>
        <section aria-labelledby="rule-changes">
          <h2 id="rule-changes" class="section">
            Changes against version {draft.base.version}
          </h2>
          {#if changes.length}
            <ul class="changes">
              {#each changes as one, index (index)}
                <li>{one.what}: <del>{one.before}</del> → <ins>{one.after}</ins></li>
              {/each}
            </ul>
          {:else}
            <p class="quiet">No changes to this rule yet.</p>
          {/if}
        </section>
      </div>
      <aside aria-label={`Tests of ${data.ruleId}`} class="tests">
        <h2 class="section">Tests of {data.ruleId}</h2>
        <p class="summary" data-failing={passing < tests.length || undefined}>
          {passing} of {tests.length} tests pass
        </p>
        <ul>
          {#each tests as one (one.id)}
            <li data-failing={one.got !== one.expect || undefined}>
              <span>{one.name}</span>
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
  .editor {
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

  .quiet,
  .above {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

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

  .bands {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-4);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .bands li {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
    padding-block-end: var(--spacing-4);
    border-block-end: 1px solid var(--color-line-1);
  }

  .limit {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: var(--spacing-2);
  }

  .gives,
  .result {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-1);
    color: var(--color-ink-3);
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

  li[data-failing] .result {
    color: var(--color-stop);
  }
</style>
