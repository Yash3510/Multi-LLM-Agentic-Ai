<script lang="ts">
  // Third-party notices (web-screens.md, /admin/notices; §2.7): every bundled component with its
  // version, licence, how it's used and where its source is, from the list the build writes. Each
  // row opens to its licence and notice text.
  import { SvelteSet } from 'svelte/reactivity';
  import type { Notice } from '$lib/data';
  import Link from '$lib/ui/components/Link.svelte';
  import Skeleton from '$lib/ui/components/Skeleton.svelte';
  import { MISSING } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  const open = new SvelteSet<string>();
  const key = (one: Notice) => `${one.name}@${one.version}`;

  function toggle(id: string) {
    if (!open.delete(id)) open.add(id);
  }

  // A name, licence or address as its words, each in pieces that end at a slash.
  const words = (text: string) => text.split(' ').map((word) => word.split(/(?<=\/)/));
</script>

<!-- A line may break at a space or between pieces (the browser offers no break after a slash). -->
{#snippet pieces(text: string)}
  {#each words(text) as word, w (w)}
    {w ? ' ' : ''}{#each word as piece, p (p)}{#if p}<wbr />{/if}<span>{piece}</span>{/each}
  {/each}
{/snippet}

<div class="notices">
  <h1 class="text-title font-medium">Third-party notices</h1>
  <p class="intro">
    Every component bundled with this release: its version, its licence and where its source is.
  </p>
  {#await data.notices}
    <div class="loading" aria-busy="true">
      <span class="sr-only">Loading the notices…</span>
      {#each { length: 6 }, index (index)}
        <Skeleton block="tight" class="h-7 w-full" />
      {/each}
    </div>
  {:then notices}
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Component</th>
            <th scope="col">Version</th>
            <th scope="col">Licence</th>
            <th scope="col">Used as</th>
            <th scope="col">Source</th>
            <th scope="col"><span class="sr-only">Text</span></th>
          </tr>
        </thead>
        <tbody>
          {#each notices as one (key(one))}
            {@const shown = open.has(key(one))}
            {@const service = one.use === 'service'}
            <tr>
              <th scope="row" class="wraps whole">{@render pieces(one.name)}</th>
              <td class="wraps">{one.version || MISSING}</td>
              <td class="wraps whole">
                {@render pieces(service ? 'In its notice' : (one.licence ?? MISSING))}
              </td>
              <td class="wraps">{service ? 'Separate service, unmodified' : 'Imported'}</td>
              <td class="wraps">
                {#if one.source}
                  <Link href={one.source} external externalLabel="leaves 4CE"
                    >{@render pieces(one.source.replace(/^https:\/\//, ''))}</Link
                  >
                {:else}{MISSING}{/if}
              </td>
              <td>
                <button
                  type="button"
                  class="toggle"
                  aria-expanded={shown}
                  aria-label={`${shown ? 'Close' : 'Open'} ${one.name} ${one.version}`}
                  onclick={() => toggle(key(one))}
                  ><Icon name={shown ? 'caret-up' : 'caret-down'} size={14} /></button
                >
              </td>
            </tr>
            {#if shown}
              <tr class="detail">
                <td colspan="6">
                  {#if one.image}<p class="image">Image <code>{one.image}</code></p>{/if}
                  <pre>{one.text}</pre>
                </td>
              </tr>
            {/if}
          {/each}
        </tbody>
      </table>
    </div>
  {:catch error}
    <p class="refused" role="alert">{error instanceof Error ? error.message : String(error)}</p>
  {/await}
</div>

<style>
  .notices {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-4);
    inline-size: 100%;
    max-inline-size: 1200px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  h1,
  .intro {
    margin: 0;
  }

  .intro {
    color: var(--color-ink-3);
  }

  .loading {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
  }

  .refused {
    margin: 0;
    color: var(--color-stop);
  }

  /* Positioned, so the table's screen-reader labels (absolute) scroll with it on a phone rather
     than widen the page. */
  .scroll {
    position: relative;
    overflow-x: auto;
  }

  /* A compact table (design system: 28 px rows, small type), as the list is long. */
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

  /* Long cells wrap rather than widen the table past the frame, but not inside a word as the app
     does elsewhere: that lets the table squeeze a column to a few letters. A name or licence
     breaks only between its pieces, keeping "lang-python" or "Apache-2.0" whole; an address or
     version may also break after a hyphen, as MinIO's release tag needs. */
  .wraps {
    white-space: normal;
    word-break: normal;
  }

  .whole span {
    white-space: nowrap;
  }

  .toggle {
    display: inline-flex;
    padding: var(--spacing-1);
    border: 0;
    background: none;
    color: var(--color-ink-3);
    cursor: pointer;
  }

  .detail td {
    block-size: auto;
    padding: var(--spacing-2) var(--spacing-4);
    white-space: normal;
  }

  .image {
    margin: 0 0 var(--spacing-2);
    color: var(--color-ink-3);
  }

  /* The licence and notice text as written, in Plex Mono (web-screens.md). */
  pre {
    max-block-size: 24rem;
    margin: 0;
    overflow: auto;
    font-family: var(--font-mono);
    font-size: var(--text-small);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
</style>
