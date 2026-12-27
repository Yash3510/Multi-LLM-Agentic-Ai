<script lang="ts">
  // Installing a skill (web-screens.md, /admin/skills; WP-SK-05, part 8), from its folder or a zip
  // of it: each step shows its result as it ends, one at work at a time, up to the draft, which is
  // approved on the skill's own page. A refusal shows at its step, and another choice starts again.
  import { onDestroy } from 'svelte';
  import { asWritten } from '$lib/as-written';
  import { data as source, type SkillInstallStep } from '$lib/data';
  import Button from '$lib/ui/components/Button.svelte';
  import Dialog from '$lib/ui/components/Dialog.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import WorkingDots from '$lib/ui/components/WorkingDots.svelte';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import { mayDo } from './words';

  type Props = { oninstalled: () => void; onclose: () => void };
  let { oninstalled, onclose }: Props = $props();

  type From = 'folder' | 'zip';
  const STEPS: { step: SkillInstallStep['step']; label: string }[] = [
    { step: 'validate', label: 'Validate' },
    { step: 'scan', label: 'Scan' },
    { step: 'permissions', label: 'Permissions' },
    { step: 'dependencies', label: 'Dependencies' },
    { step: 'draft', label: 'Draft' },
  ];

  let folder = $state<HTMLInputElement>();
  let zip = $state<HTMLInputElement>();
  // Which choice is being installed, the steps it has ended, and why the next was refused.
  let working = $state<From>();
  let ended = $state<SkillInstallStep[]>([]);
  let refused = $state<string>();

  // Leaving before the last step keeps nothing.
  const leaving = new AbortController();
  onDestroy(() => leaving.abort());

  async function install(from: From, picker: HTMLInputElement) {
    const files = [...(picker.files ?? [])];
    // Cleared, so that the same folder can be chosen again once it's put right.
    picker.value = '';
    working = from;
    ended = [];
    refused = undefined;
    try {
      for await (const step of source.installSkill(files, leaving.signal)) {
        ended.push(step);
        if (step.step === 'draft') oninstalled();
      }
    } catch (error) {
      refused = error instanceof Error ? error.message : String(error);
    } finally {
      working = undefined;
    }
  }
</script>

{#snippet result(step: SkillInstallStep)}
  {#if step.step === 'validate'}
    <p>{step.name} {step.version}, {step.files === 1 ? 'one file' : `${step.files} files`}</p>
  {:else if step.step === 'scan'}
    {@const flagged = step.findings.filter((one) => one.level === 'flag').length}
    <p>{flagged ? `${flagged} flagged, for its approver to weigh` : 'Nothing flagged'}</p>
  {:else if step.step === 'permissions'}
    <p>{mayDo(step.permissions)}</p>
  {:else if step.step === 'dependencies'}
    <p>No packages to install</p>
  {:else}
    <p>
      Installed as a draft: ledger entry {step.ledger} (skill.install). Only you can use it until it's
      approved.
    </p>
    <p>
      <Link href={`/admin/skills/${encodeURIComponent(step.skill.id)}`}>Open {step.skill.name}</Link
      >
    </p>
  {/if}
{/snippet}

<Dialog
  open
  title="Install a skill"
  closeLabel="Close"
  dismissible={!working}
  onOpenChange={(open) => !open && onclose()}
>
  <p>Choose the skill's folder, with SKILL.md at its top, or a zip of it.</p>
  <input
    bind:this={folder}
    type="file"
    webkitdirectory
    hidden
    aria-label="The skill's folder"
    onchange={(event) => install('folder', event.currentTarget)}
  />
  <input
    bind:this={zip}
    type="file"
    accept=".zip"
    hidden
    aria-label="A zip of the skill"
    onchange={(event) => install('zip', event.currentTarget)}
  />
  <div class="choices">
    <Button
      variant="primary"
      loading={working === 'folder'}
      disabled={working === 'zip'}
      onclick={() => folder?.click()}>Choose a folder</Button
    >
    <Button loading={working === 'zip'} disabled={working === 'folder'} onclick={() => zip?.click()}
      >Choose a zip</Button
    >
  </div>
  {#if working || refused || ended.length}
    <ol aria-label="Steps" aria-live="polite">
      {#each STEPS as { step, label }, index (step)}
        {@const done = ended[index]}
        {@const next = index === ended.length}
        <li aria-current={next && working ? 'step' : undefined} class:waiting={!done && !next}>
          <span class="mark" class:stop={next && refused}>
            {#if done}
              <Icon name="check" size={14} />
            {:else if next && refused}
              <Icon name="x" size={14} />
            {:else if next}
              <WorkingDots />
            {/if}
          </span>
          <div class="step">
            <p>{label}</p>
            {#if done}
              <div class="result">{@render result(done)}</div>
            {:else if next && refused}
              <p class="stop" role="alert">{asWritten(refused)} Nothing was installed.</p>
            {/if}
          </div>
        </li>
      {/each}
    </ol>
  {/if}
</Dialog>

<style>
  p {
    margin: 0;
  }

  .choices {
    display: flex;
    flex-wrap: wrap;
    gap: var(--spacing-2);
    margin-block-start: var(--spacing-4);
  }

  ol {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-3);
    margin: var(--spacing-6) 0 0;
    padding: 0;
    list-style: none;
  }

  /* Room for each result from the start, so the steps below stay put as it arrives. */
  li {
    display: flex;
    gap: var(--spacing-2);
    min-block-size: 2lh;
  }

  /* As tall as the label's line, so the mark sits level with it. */
  .mark {
    display: inline-flex;
    flex-shrink: 0;
    align-items: center;
    inline-size: 14px;
    block-size: 1lh;
    color: var(--color-ink-3);
  }

  .step {
    min-inline-size: 0;
  }

  .result {
    color: var(--color-ink-2);
    font-size: var(--text-small);
    overflow-wrap: anywhere;
  }

  .waiting {
    color: var(--color-ink-3);
  }

  .stop {
    color: var(--color-stop);
  }

  p.stop {
    font-size: var(--text-small);
    overflow-wrap: anywhere;
  }
</style>
