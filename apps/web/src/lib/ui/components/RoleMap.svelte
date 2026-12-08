<script lang="ts">
  // The role names (web-screens.md, /admin/users; WP-UI-15, part 2): how each active pack names
  // the core access roles, read-only; a pack's names are edited in Pack Studio. A role a pack
  // doesn't rename keeps the core name, shown quieter.
  import type { DataSource, Pack } from '$lib/data';
  import { ACCESS_ROLES } from './AccessList.svelte';

  let { source }: { source: DataSource } = $props();

  let packs = $state<Pack[]>([]);

  $effect(() => {
    void source.listPacks().then((all) => (packs = all.filter((one) => one.active)));
  });
</script>

<div class="scroll">
  <table>
    <thead>
      <tr>
        <th scope="col">Core role</th>
        {#each packs as pack (pack.id)}<th scope="col">{pack.title}</th>{/each}
      </tr>
    </thead>
    <tbody>
      {#each ACCESS_ROLES as [role, label] (role)}
        <tr>
          <th scope="row">{label}</th>
          {#each packs as pack (pack.id)}
            {@const named = pack.vocabulary.roles?.[role]}
            <td class:quiet={!named}>{named ?? label}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .scroll {
    overflow-x: auto;
  }

  /* A list at default density (design system: 32 px rows, the UI's type). */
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

  .quiet {
    color: var(--color-ink-3);
  }
</style>
