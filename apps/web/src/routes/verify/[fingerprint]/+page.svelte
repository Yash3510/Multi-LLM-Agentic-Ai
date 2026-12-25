<script lang="ts">
  // The verification page (web-screens.md, /verify/[fingerprint]; WP-UI-11, parts 1 and 2): whether
  // a released text is in the ledger, unchanged, and when and by whom it was released. A check that
  // couldn't run is never shown as valid. It opens from its address, which the receipt's and the
  // audit sheet's QR codes carry. Anyone may open it; signed out or waiting for approval, it stands
  // outside the app shell without the run, subject or approver.
  import { m } from '$lib/i18n/generated/messages.js';
  import { getLocale } from '$lib/i18n/generated/runtime.js';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import Logomark from '$lib/ui/components/Logomark.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatDateTime, formatHashFull, toIntlLocale } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const locale = toIntlLocale(getLocale());
  const found = $derived(data.verification);
  const broken = $derived(found?.chain?.state === 'broken' ? found.chain.at : undefined);
  const result = $derived(
    data.malformed ? 'malformed' : broken !== undefined ? 'broken' : (found?.result ?? 'unchecked'),
  );
  const HEADINGS = {
    released: 'Released, unchanged',
    unknown: 'No record of this fingerprint',
    unchecked: 'Could not check',
    broken: 'Changed after it was written',
    malformed: "This isn't a fingerprint",
  };
  // An account waiting for approval has no app yet, so it gets the signed-out page.
  const approved = $derived(data.user && data.user.role !== 'pending');
  let copied = $state(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(data.fingerprint);
    } catch {
      return; // The clipboard is blocked: say nothing.
    }
    copied = true;
    setTimeout(() => (copied = false), 1600);
  }
</script>

<svelte:head><title>{`Verification / ${m.app_name()}`}</title></svelte:head>

<div class="verify">
  {#if approved}
    <TopBar title="Verification">
      {#snippet end()}
        <LiveEgress />
      {/snippet}
    </TopBar>
  {:else}
    <header class="bar">
      <Logomark size={24} />
      <span>Verification</span>
    </header>
  {/if}
  <div class="page">
    <section class="result" data-result={result}>
      {#if result === 'released'}<Icon name="signature-verified" size={32} />{/if}
      <h1>{HEADINGS[result]}</h1>
    </section>
    {#if data.malformed}
      <p class="quiet">
        A fingerprint is 64 hexadecimal characters; the address has <code>{data.fingerprint}</code>.
      </p>
    {:else}
      <div class="fingerprint">
        <code>{formatHashFull(data.fingerprint)}</code>
        <button type="button" class="copy" aria-label="Copy the fingerprint" onclick={copy}
          >{copied ? 'Copied' : 'Copy'}</button
        >
      </div>
      {#if found?.entry}
        <!-- The ledger needs an approved account, so anyone else gets the entry's number only. -->
        {#if approved}
          <p><Link href={`/ledger?at=${found.entry}`}>Ledger entry {found.entry}</Link></p>
        {:else}
          <p>Ledger entry {found.entry}</p>
        {/if}
        {#if broken !== undefined}
          <p class="stop" role="alert">Entry {broken} was changed after it was written.</p>
        {:else if found.chain?.state === 'intact'}
          <p>The chain is intact from entry {found.entry} through entry {found.chain.to}.</p>
        {/if}
        {#if found.checkpoint}
          <p class="quiet">
            {found.checkpoint.seq >= found.entry
              ? `Covered by a signed checkpoint: entry ${found.checkpoint.seq}, signed ${formatDateTime(found.checkpoint.at, { locale })}.`
              : `No signed checkpoint covers it yet: the latest signs entry ${found.checkpoint.seq}, ${formatDateTime(found.checkpoint.at, { locale })}.`}
          </p>
        {/if}
      {/if}
      {#if found?.release || found?.releasedAt}
        <dl>
          {#if found.release}
            <dt>Run</dt>
            <dd>
              <Link href={`/runs/${encodeURIComponent(found.release.runId)}`}
                >{found.release.runId}</Link
              >
            </dd>
            {#if found.release.subject}
              <dt>Subject</dt>
              <dd>{found.release.subject}</dd>
            {/if}
            <dt>Approved by</dt>
            <dd>{found.release.approver}</dd>
          {/if}
          {#if found.releasedAt}
            <dt>Released</dt>
            <dd>
              <time datetime={found.releasedAt}>{formatDateTime(found.releasedAt, { locale })}</time
              >
            </dd>
          {/if}
        </dl>
      {/if}
      {#if !data.user && found?.releasedAt}
        <p class="quiet">
          <Link href="/auth">Sign in</Link> to see the run, its subject and who approved it.
        </p>
      {/if}
    {/if}
  </div>
</div>

<style>
  .verify {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  /* Without the app shell, the mark and the page's name stand in for its top bar. */
  .bar {
    display: flex;
    align-items: center;
    gap: var(--spacing-2);
    padding: var(--spacing-3) var(--spacing-4);
    color: var(--color-ink-2);
    font-size: var(--text-body);
  }

  /* One column, as it is likely opened on a scanning device. */
  .page {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-3);
    inline-size: 100%;
    max-inline-size: 640px;
    margin-inline: auto;
    padding: var(--spacing-8) var(--spacing-4) var(--spacing-12);
  }

  .result {
    display: flex;
    align-items: center;
    gap: var(--spacing-3);
    color: var(--color-caution);
  }

  .result[data-result='released'] {
    color: var(--color-ok);
  }

  .result[data-result='unknown'],
  .result[data-result='broken'],
  .result[data-result='malformed'] {
    color: var(--color-stop);
  }

  h1 {
    margin: 0;
    font-size: var(--text-title);
  }

  p {
    margin: 0;
  }

  .quiet,
  dt {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .stop {
    color: var(--color-stop);
  }

  .fingerprint {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--spacing-2);
  }

  .fingerprint code {
    overflow-wrap: anywhere;
  }

  .copy {
    padding: 0;
    border: 0;
    background: none;
    color: var(--color-ink-3);
    font-size: var(--text-small);
    text-decoration: underline;
    cursor: pointer;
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
</style>
