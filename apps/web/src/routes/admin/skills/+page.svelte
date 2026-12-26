<script lang="ts">
  // The installed skills (web-screens.md, /admin/skills; WP-SK-05): where each came from, its
  // version, whether it's approved and for whom, and what it may do. An Admin or a Skill Approver
  // opens it; the backend decides who may change anything.
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import Skeleton from '$lib/ui/components/Skeleton.svelte';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import type { PageProps } from './$types';
  import { approvedFor, mayDo, SOURCES, statusOf } from './words';

  let { data }: PageProps = $props();
</script>

<div class="skills">
  <h1 class="text-title font-medium">Skills</h1>
  <p class="intro">
    The skills installed for the organisation: where each came from, whether it's approved and for
    whom, and what it may do.
  </p>
  {#await data.skills}
    <div class="loading" aria-busy="true">
      <span class="sr-only">Loading the skills…</span>
      {#each { length: 4 }, index (index)}
        <Skeleton block="tight" class="h-8 w-full" />
      {/each}
    </div>
  {:then list}
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Skill</th>
            <th scope="col">Source</th>
            <th scope="col">Version</th>
            <th scope="col">Status</th>
            <th scope="col">Approved for</th>
            <th scope="col">What it may do</th>
          </tr>
        </thead>
        <tbody>
          {#each list.skills as one (one.id)}
            <tr>
              <th scope="row"
                ><span class="name"
                  ><Icon name="skill" size={16} /><Link
                    href={`/admin/skills/${encodeURIComponent(one.id)}`}>{one.name}</Link
                  ></span
                ></th
              >
              <td>{SOURCES[one.source]}</td>
              <td><code>{one.version}</code></td>
              <td class:caution={one.status === 'draft'}>{statusOf(one)}</td>
              <td>{approvedFor(one.scope)}</td>
              <td class="wraps">{mayDo(one.permissions)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    {#if list.skills.every((one) => one.source === 'built-in')}
      <EmptyState
        icon="skill"
        title="Only the built-in skills are installed"
        detail="No skill from a pack, the organisation or a third party is installed."
      />
    {/if}
  {:catch error}
    <p class="refused" role="alert">{error instanceof Error ? error.message : String(error)}</p>
  {/await}
</div>

<style>
  .skills {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-4);
    inline-size: 100%;
    max-inline-size: 1040px;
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

  /* A short list at default density (design system: 32 px rows, the UI's type). */
  table {
    inline-size: 100%;
    border-collapse: collapse;
    font-size: var(--text-ui);
  }

  th,
  td {
    block-size: 32px;
    padding: var(--spacing-1) var(--spacing-2);
    border-block-end: 1px solid var(--color-line-1);
    text-align: start;
    white-space: nowrap;
  }

  thead th {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  /* What a skill may do can name several hosts: it wraps rather than widen the table. */
  .wraps {
    white-space: normal;
  }

  .name {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-2);
  }

  .caution {
    color: var(--color-caution);
  }
</style>
