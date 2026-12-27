<script lang="ts">
  // Approving a skill (web-screens.md, /admin/skills/[skillId]; WP-SK-05, part 6), for the whole
  // organisation or chosen groups. Neither is chosen beforehand, so it's never approved for more
  // people than meant; a second approval covers what the first did, so that comes filled in. The
  // source decides in the end, and a refusal shows here.
  import { untrack } from 'svelte';
  import { data as source, type Group, type InstalledSkill } from '$lib/data';
  import Button from '$lib/ui/components/Button.svelte';
  import Checkbox from '$lib/ui/components/Checkbox.svelte';
  import Dialog from '$lib/ui/components/Dialog.svelte';
  import RadioGroup from '$lib/ui/components/RadioGroup.svelte';
  import { mayDo } from '../words';

  type Props = {
    skill: InstalledSkill;
    onapproved: (skill: InstalledSkill, ledger: number) => void;
    onclose: () => void;
  };
  let { skill, onapproved, onclose }: Props = $props();

  // Whom the first of two approvers chose; a disabled skill starts again.
  const first = untrack(() => (skill.status === 'draft' ? skill.scope : undefined));
  let scope = $state(Array.isArray(first) ? 'groups' : (first ?? ''));
  let groups = $state<Group[]>([]);
  let chosen = $state<string[]>([]);
  let busy = $state(false);
  let refused = $state<string>();

  const refuse = (error: unknown) =>
    (refused = error instanceof Error ? error.message : String(error));

  source.listGroups().then((all) => {
    groups = all;
    if (Array.isArray(first))
      chosen = all.filter((one) => first.includes(one.name)).map((one) => one.id);
  }, refuse);

  async function approve() {
    busy = true;
    refused = undefined;
    try {
      const covers = scope === 'organisation' ? scope : $state.snapshot(chosen);
      const done = await source.approveSkill(skill.id, covers);
      onapproved(done.skill, done.ledger);
    } catch (error) {
      refuse(error);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog
  open
  title={`Approve ${skill.name} ${skill.version}`}
  closeLabel="Close"
  onOpenChange={(open) => !open && onclose()}
>
  <p>What it may do: {mayDo(skill.permissions)}.</p>
  {#if skill.approversNeeded === 2}
    <p>
      {#if skill.status === 'draft' && skill.approvers.length}
        {skill.approvers[0]} approved it first; it needs you to approve the same.
      {:else}
        It needs two approvers, so it stays a draft until someone else approves it too.
      {/if}
    </p>
  {/if}
  <RadioGroup
    aria-label="Approve it for"
    bind:value={scope}
    options={[
      { value: 'organisation', label: 'The whole organisation' },
      {
        value: 'groups',
        label: 'Chosen groups',
        description: groups.length ? undefined : 'There are no groups yet.',
        disabled: !groups.length,
      },
    ]}
  />
  {#if scope === 'groups'}
    <div class="groups" role="group" aria-label="Groups">
      {#each groups as one (one.id)}
        <Checkbox
          label={one.name}
          checked={chosen.includes(one.id)}
          onCheckedChange={(on) =>
            (chosen = on ? [...chosen, one.id] : chosen.filter((id) => id !== one.id))}
        />
      {/each}
    </div>
  {/if}
  {#if refused}<p class="refused" role="alert">{refused}</p>{/if}
  {#snippet actions()}
    <Button variant="decision" loading={busy} disabled={busy} onclick={approve}>Approve</Button>
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0 0 var(--spacing-3);
  }

  .groups {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    margin-block-start: var(--spacing-2);
    padding-inline-start: var(--spacing-6);
  }

  .refused {
    margin-block: var(--spacing-3) 0;
    color: var(--color-stop);
    font-size: var(--text-small);
  }
</style>
