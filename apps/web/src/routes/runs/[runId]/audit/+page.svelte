<script lang="ts">
  // The audit sheet (web-screens.md, /runs/[runId]/audit; design-system.md, Print; WP-UI-03,
  // part 3): a decided run as a printed A4 record. On screen it is a preview with one Print button;
  // in print only the sheet shows, black on white with 1 px rules.
  import { m } from '$lib/i18n/generated/messages.js';
  import AnswerBody from '$lib/ui/components/AnswerBody.svelte';
  import Button from '$lib/ui/components/Button.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import Logomark from '$lib/ui/components/Logomark.svelte';
  import QrCode from '$lib/ui/components/QrCode.svelte';
  import StageRail from '$lib/ui/components/StageRail.svelte';
  import { appHref } from '$lib/ui/app-href';
  import { formatDateTime, formatHashFull } from '$lib/ui/format';
  import { renderMarkdown } from '$lib/ui/markdown';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const events = $derived(data.run.events);
  const decision = $derived(events.findLast((event) => event.type === 'decision'));
  const receipt = $derived(events.findLast((event) => event.type === 'receipt')?.receipt);
  const checks = $derived(events.findLast((event) => event.type === 'sign-off')?.request.checks);
  const sources = $derived(
    events.flatMap((event) => (event.type === 'source' ? [event.source] : [])),
  );
  const text = $derived(
    events.flatMap((event) => (event.type === 'delta' ? [event.text] : [])).join(''),
  );
  const verb = $derived(
    decision?.outcome === 'released' ? 'Released' : decision?.reason ? 'Returned' : 'Withheld',
  );

  const VERDICTS = { pass: 'PASS', review: 'REVIEW', fail: 'FAIL' } as const;
  // Stamped again as the sheet prints, so a later or second print carries its own time.
  let printed = $state(formatDateTime(new Date()));
  const named = (role: string) => role.charAt(0).toUpperCase() + role.slice(1);
  // A check's sources, by their titles: the clauses its verdict rests on.
  const clauses = (cites: number[] = []) =>
    cites.map((index) => sources.find((one) => one.index === index)?.title ?? `[${index}]`);
</script>

<svelte:window onbeforeprint={() => (printed = formatDateTime(new Date()))} />

<svelte:head><title>{`Audit sheet: ${data.run.question} / ${m.app_name()}`}</title></svelte:head>

<div class="preview">
  {#if decision}
    <div class="bar">
      <Link href={`/runs/${encodeURIComponent(data.run.id)}`}>Back to the run</Link>
      <Button variant="secondary" size="small" onclick={() => window.print()}>Print</Button>
    </div>
    <article class="sheet" aria-label="Audit sheet">
      <header class="head">
        <Logomark size={22} paper />
        {#if receipt?.classification}<p class="banner">{receipt.classification}</p>{/if}
        <b>Audit sheet</b>
      </header>
      <h1>{data.run.question}</h1>
      <StageRail {events} finished={data.run.finished} paced={false} paper />

      <section aria-labelledby="approval">
        <h2 id="approval">Approval</h2>
        <p>
          {verb} by {decision.by}, {formatDateTime(decision.at)}{#if decision.reason}:
            {decision.reason}{/if}
        </p>
        {#if receipt}<p class="hash">{formatHashFull(receipt.fingerprint)}</p>{/if}
      </section>

      <section aria-labelledby="review">
        <h2 id="review">The review shown</h2>
        <AnswerBody html={renderMarkdown(text, sources)} oncite={() => {}} />
        {#if checks?.length}
          <ul class="checks">
            {#each checks as check (check.label)}
              <li>
                <b>{VERDICTS[check.verdict]}</b>
                {check.label}{#if check.cites?.length}: {clauses(check.cites).join('; ')}{/if}
              </li>
            {/each}
          </ul>
        {/if}
      </section>

      {#if receipt}
        <section aria-labelledby="record">
          <h2 id="record">Record</h2>
          <dl>
            {#if receipt.pack}
              <dt>Pack</dt>
              <dd>
                {receipt.pack.name}
                {receipt.pack.version}<span class="hash">{formatHashFull(receipt.pack.hash)}</span>
              </dd>
            {/if}
            {#if receipt.routing?.length}
              <dt>Models</dt>
              <dd>{receipt.routing.map((row) => `${named(row.role)} ${row.model}`).join(' · ')}</dd>
            {/if}
            <dt>External connections</dt>
            <dd>{receipt.externalCalls ?? 'Not observed'} during the run</dd>
          </dl>
        </section>
      {/if}

      <footer class="foot">
        <span>
          {[
            `Printed ${printed}${data.user ? ` by ${data.user.name}` : ''}`,
            receipt?.ledger !== undefined ? `Ledger entry ${receipt.ledger}` : '',
          ]
            .filter(Boolean)
            .join(' · ')}
        </span>
        {#if receipt?.ledger !== undefined}
          <QrCode
            value={new URL(
              appHref(`/verify/${receipt.fingerprint}?at=${receipt.ledger}`),
              location.origin,
            ).href}
            label="QR code for this record's verification page"
            size={96}
          />
        {/if}
      </footer>
    </article>
  {:else}
    <p class="empty">
      This run hasn't been decided yet, so it has no audit sheet.
      <Link href={`/runs/${encodeURIComponent(data.run.id)}`}>Open the run</Link>
    </p>
  {/if}
</div>

<style>
  /* On screen, a preview: the A4 sheet on the sunken ground, framed in the page's own line. */
  .preview {
    flex: 1;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
    background-color: var(--color-surface-sunken);
    --sheet-frame: var(--color-line-1);
  }

  .bar,
  .sheet,
  .empty {
    max-inline-size: 210mm;
    margin-inline: auto;
  }

  .bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-block-end: var(--spacing-4);
    font-size: var(--text-small);
  }

  /* The paper is black on white in either theme, with 1 px rules and no fills (design system).
     What it shows draws with the colour roles, so on screen it takes paper's roles, as print gives
     them to the whole page (app.css), with the light theme's prose ink (theme.css); its logo and
     stage rail keep their light look (paper). */
  .sheet {
    color-scheme: light;
    --color-surface-page: var(--ref-white);
    --color-surface-raised: var(--ref-white);
    --color-surface-sunken: var(--ref-white);
    --color-surface-hover: var(--ref-white);
    --color-accent-soft: var(--ref-white);
    --color-ok-soft: var(--ref-white);
    --color-caution-soft: var(--ref-white);
    --color-stop-soft: var(--ref-white);
    --glass-soft: var(--ref-white);
    --color-ink-1: var(--ref-black);
    --color-ink-2: var(--ref-black);
    --color-ink-3: var(--ref-black);
    --color-prose: var(--prose-light);
    --color-line-1: var(--ref-black);
    --color-line-2: var(--ref-black);
    --color-line-control: var(--ref-black);
    --color-accent: var(--ref-black);
    --color-ok: var(--ref-black);
    --color-ok-mark: var(--ref-black);
    --color-caution: var(--ref-black);
    --color-caution-mark: var(--ref-black);
    --color-stop: var(--ref-black);
    --color-stop-mark: var(--ref-black);

    box-sizing: border-box;
    min-block-size: 297mm;
    padding: 16mm;
    border: 1px solid var(--sheet-frame);
    background-color: var(--ref-white);
    color: var(--ref-black);
    font-size: var(--text-small);
    line-height: 1.5;
  }

  .head {
    display: flex;
    align-items: center;
    gap: var(--spacing-3);
    padding-block-end: var(--spacing-3);
    border-block-end: 1px solid var(--ref-black);
  }

  .banner {
    flex: 1;
    margin: 0;
    font-family: var(--font-mono);
    letter-spacing: 0.12em;
    text-align: center;
    text-transform: uppercase;
  }

  h1 {
    margin-block: var(--spacing-4);
    font-size: var(--text-body);
    font-weight: var(--font-weight-medium);
  }

  section {
    padding-block: var(--spacing-3);
    border-block-start: 1px solid var(--ref-black);
  }

  h2,
  .checks b {
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
  }

  h2 {
    margin: 0 0 var(--spacing-2);
    text-transform: uppercase;
  }

  .hash {
    display: block;
    font-family: var(--font-mono);
    overflow-wrap: anywhere;
  }

  .checks {
    margin: var(--spacing-2) 0 0;
    padding: 0;
    list-style: none;
  }

  dl {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: 0;
  }

  dd {
    margin: 0;
  }

  .foot {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: var(--spacing-4);
    padding-block-start: var(--spacing-3);
    border-block-start: 1px solid var(--ref-black);
    font-size: var(--text-caption);
  }

  /* In print only the sheet shows, A4 portrait, without the preview's frame. */
  @media print {
    :global(body *) {
      visibility: hidden;
    }

    .bar {
      display: none;
    }

    .sheet,
    .sheet :global(*) {
      visibility: visible;
    }

    .sheet {
      position: absolute;
      inset: 0 auto auto 0;
      inline-size: 100%;
      min-block-size: 0;
      padding: 0;
      border: 0;
    }
  }

  @page {
    size: A4 portrait;
    margin: 16mm;
  }
</style>
