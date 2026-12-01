<script lang="ts">
  // The pack switcher (web-screens.md, in the shell): the working pack's title and risk tier, and
  // with more than one active pack a menu to choose another. The screens' words follow the choice;
  // a switch that fails says why and leaves the previous pack.
  import { chooseWorkingPack, loadWorkingPack, working } from '$lib/ui/working-pack.svelte';
  import Menu from './Menu.svelte';

  let refused = $state<string>();
  const say = (error: unknown) => (error instanceof Error ? error.message : String(error));
  $effect(() => {
    loadWorkingPack().catch((error: unknown) => (refused = say(error)));
  });
  const name = (one: { title: string; tier: number }) => `${one.title} · tier ${one.tier}`;

  async function choose(id: string) {
    refused = undefined;
    try {
      await chooseWorkingPack(id);
    } catch (error) {
      refused = say(error);
    }
  }
</script>

{#if working.pack}
  <div class="switcher">
    {#if working.active.length > 1}
      <Menu
        label={name(working.pack)}
        backLabel="Back"
        items={[
          {
            type: 'choices',
            id: 'pack',
            label: 'Working pack',
            value: working.pack.id,
            options: working.active.map((one) => ({ value: one.id, label: name(one) })),
            onChange: (value) => void choose(value),
          },
        ]}
      />
    {:else}
      <span class="title">{name(working.pack)}</span>
    {/if}
    {#if refused}<p class="refused" role="alert">{refused}</p>{/if}
  </div>
{/if}

<style>
  .switcher {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    padding: var(--spacing-2) var(--spacing-3);
    font-size: var(--text-small);
  }

  .title {
    color: var(--color-ink-2);
  }

  .refused {
    margin: 0;
    color: var(--color-stop);
  }
</style>
