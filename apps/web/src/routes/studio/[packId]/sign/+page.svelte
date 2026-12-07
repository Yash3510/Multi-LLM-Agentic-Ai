<script lang="ts">
  // Saving and signing a version (web-screens.md, /studio/[packId]/sign; WP-UI-14, part 3): the
  // draft's changes, its tests (all must pass), the new version and Sign for its author. Once
  // signed, the version, its hash and its ledger entry; a Pack Approver's signature, which makes
  // it installable, comes later.
  import { untrack } from 'svelte';
  import { data as source, FieldError } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import Button from '$lib/ui/components/Button.svelte';
  import Field from '$lib/ui/components/Field.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import LiveEgress from '$lib/ui/components/LiveEgress.svelte';
  import TextInput from '$lib/ui/components/TextInput.svelte';
  import TopBar from '$lib/ui/components/TopBar.svelte';
  import { formatHashShort } from '$lib/ui/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const draft = $derived(data.draft);
  const failing = $derived(
    draft.tests.filter((one) => one.got !== one.expect).map((one) => one.id),
  );
  // Why it can't be signed yet, if it can't.
  const blocked = $derived(
    failing.length
      ? `${failing.length > 1 ? `${failing.slice(0, -1).join(', ')} and ${failing.at(-1)} fail` : `${failing[0]} fails`}, so the draft can't be signed.`
      : draft.changes.length
        ? undefined
        : 'Nothing changed, so there is nothing to sign.',
  );
  // The next minor version is proposed; the author may choose another after the base.
  const next = (base: string) => {
    const [major = 0, minor = 0] = base.split('.').map(Number);
    return `${major}.${minor + 1}.0`;
  };
  let version = $state(untrack(() => next(data.draft.base.version)));
  let signing = $state(false);
  let signed = $state<{ version: string; hash: string; ledger: number }>();
  let refused = $state<string>();
  let versionRefused = $state<string>();

  async function sign() {
    signing = true;
    refused = undefined;
    versionRefused = undefined;
    try {
      signed = await source.signDraft(draft.packId, version.trim());
    } catch (error) {
      const text = error instanceof Error ? error.message : String(error);
      if (error instanceof FieldError) versionRefused = text;
      else refused = text;
    } finally {
      signing = false;
    }
  }
</script>

<svelte:head><title>{`Sign ${draft.title} / ${m.app_name()}`}</title></svelte:head>

<div class="sign">
  <TopBar title={`${draft.title} draft · Save and sign`}>
    {#snippet end()}
      <LiveEgress />
    {/snippet}
  </TopBar>
  <div class="page">
    <header>
      <p class="quiet">
        {#if signed}
          <!-- The draft has closed, so the way back is to Pack Studio. -->
          <Link href="/studio">Back to Pack Studio</Link>
        {:else}
          <Link href={`/studio/${encodeURIComponent(draft.packId)}`}>Back to the draft</Link>
        {/if}
      </p>
      <h1>Save and sign {draft.title}</h1>
      <p class="quiet">Draft from version {draft.base.version}</p>
    </header>
    <section aria-labelledby="sign-changes">
      <h2 id="sign-changes" class="section">Changes</h2>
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
        <p class="quiet">No changes.</p>
      {/if}
    </section>
    <section aria-labelledby="sign-tests">
      <h2 id="sign-tests" class="section">Tests</h2>
      <p data-failing={failing.length || undefined} class="summary">
        {draft.tests.length - failing.length} of {draft.tests.length} tests pass
      </p>
    </section>
    {#if signed}
      <div class="signed" role="status">
        <p>Signed version {signed.version} as its author.</p>
        <p class="quiet">
          Hash <code>{formatHashShort(signed.hash)}</code> ·
          <Link href={`/ledger?at=${signed.ledger}`}>Ledger entry {signed.ledger}</Link>
        </p>
        <p class="quiet">It becomes installable once a Pack Approver signs it too.</p>
      </div>
    {:else}
      {#if blocked}<p class="refused">{blocked}</p>{/if}
      {#if refused}<p class="refused" role="alert">{refused}</p>{/if}
      <form
        class="version"
        onsubmit={(event) => {
          event.preventDefault();
          void sign();
        }}
      >
        <Field label="New version" error={versionRefused}>
          <TextInput bind:value={version} />
        </Field>
        <Button
          type="submit"
          variant="primary"
          loading={signing}
          disabled={blocked !== undefined || signing}>Sign as author</Button
        >
      </form>
    {/if}
  </div>
</div>

<style>
  .sign {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-block-size: 0;
  }

  .page {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-5);
    inline-size: 100%;
    max-inline-size: 760px;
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

  .section {
    margin: 0 0 var(--spacing-2);
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .changes {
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

  .summary {
    color: var(--color-ok);
    font-size: var(--text-small);
  }

  .summary[data-failing],
  .refused {
    color: var(--color-stop);
    font-size: var(--text-small);
  }

  .version {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: var(--spacing-2);
  }

  .signed {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
  }
</style>
