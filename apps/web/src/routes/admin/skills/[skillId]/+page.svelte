<script lang="ts">
  // A skill (web-screens.md, /admin/skills/[skillId]; WP-SK-05, part 5): what an approver weighs
  // before approving it: where it came from, what it may do, what the scan found, its instructions
  // and every file. Its files are untrusted, so they show as text, with nothing in them hidden.
  // Approving, disabling and uninstalling sit here rather than in the list (part 6), so nobody
  // decides on a skill without this in view. The source decides in the end; a refusal says why.
  import type { Snippet } from 'svelte';
  import { asWritten } from '$lib/as-written';
  import { data as source, type InstalledSkill, type SkillDetail } from '$lib/data';
  import { ago } from '$lib/ui/ago';
  import AnswerBody from '$lib/ui/components/AnswerBody.svelte';
  import Button from '$lib/ui/components/Button.svelte';
  import ConfirmDialog from '$lib/ui/components/ConfirmDialog.svelte';
  import Disclosure from '$lib/ui/components/Disclosure.svelte';
  import EmptyState from '$lib/ui/components/EmptyState.svelte';
  import Link from '$lib/ui/components/Link.svelte';
  import SegmentedControl from '$lib/ui/components/SegmentedControl.svelte';
  import Skeleton from '$lib/ui/components/Skeleton.svelte';
  import Tabs from '$lib/ui/components/Tabs.svelte';
  import { formatHashFull, MISSING } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import { fileSize } from '$lib/ui/knowledge';
  import { renderUntrusted } from '$lib/ui/markdown';
  import type { PageProps } from './$types';
  import { approvedFor, mayDo, partsOf, SOURCES, statusOf } from '../words';
  import ApproveDialog from './ApproveDialog.svelte';

  let { params }: PageProps = $props();

  // Nothing while it loads; `missing` once the source says there is no such skill.
  let detail = $state<SkillDetail>();
  let missing = $state(false);
  let failed = $state<string>();
  let tab = $state('instructions');
  let shown = $state('text');
  // What is being asked, and what came of the last answer.
  let asking = $state<'approve' | 'disable' | 'uninstall'>();
  let outcome = $state<{ refused: boolean; text: string }>();
  let gone = $state(false);

  // Shows the skill as the action left it, then reads its approvals and ledger entries again.
  function changed(skill: InstalledSkill, text: string) {
    outcome = { refused: false, text };
    if (detail) detail = { ...detail, skill };
    source.getInstalledSkill(skill.id).then(
      (found) => {
        if (found?.skill.id === params.skillId) detail = found;
      },
      () => {},
    );
  }

  function approved(skill: InstalledSkill, ledger: number) {
    asking = undefined;
    const entry = `ledger entry ${ledger} (skill.approve).`;
    changed(
      skill,
      skill.status === 'approved'
        ? `${skill.name} is approved: ${entry}`
        : `Your approval is recorded: ${entry} It needs a second approver.`,
    );
  }

  const refuse = (error: unknown) =>
    (outcome = { refused: true, text: error instanceof Error ? error.message : String(error) });

  async function disable(id: string) {
    asking = undefined;
    try {
      const { skill, ledger } = await source.disableSkill(id);
      changed(skill, `${skill.name} is disabled: ledger entry ${ledger} (skill.disable).`);
    } catch (error) {
      refuse(error);
    }
  }

  async function uninstall({ id, name }: InstalledSkill) {
    asking = undefined;
    try {
      const { ledger } = await source.uninstallSkill(id);
      gone = true;
      const text = `${name} is uninstalled: ledger entry ${ledger} (skill.uninstall).`;
      outcome = { refused: false, text };
    } catch (error) {
      refuse(error);
    }
  }

  $effect(() => {
    const id = params.skillId;
    let left = false;
    detail = undefined;
    missing = false;
    failed = undefined;
    outcome = undefined;
    gone = false;
    source.getInstalledSkill(id).then(
      (found) => {
        // An answer that arrives after leaving belongs to the skill left.
        if (left) return;
        detail = found;
        missing = !found;
      },
      (error: unknown) => {
        if (!left) failed = error instanceof Error ? error.message : String(error);
      },
    );
    return () => (left = true);
  });
</script>

{#snippet table(columns: string[], rows: Snippet)}
  <div class="scroll">
    <table>
      <thead>
        <tr
          >{#each columns as one (one)}<th scope="col">{one}</th>{/each}</tr
        >
      </thead>
      <tbody>{@render rows()}</tbody>
    </table>
  </div>
{/snippet}

<div class="skill">
  <p class="back"><Link href="/admin/skills">Back to Skills</Link></p>
  {#if outcome}
    <p class={outcome.refused ? 'stop' : 'ok'} role={outcome.refused ? 'alert' : 'status'}>
      {outcome.text}
    </p>
  {/if}
  {#if gone}
    <h1 class="sr-only">Skill</h1>
  {:else if failed}
    <h1 class="sr-only">Skill</h1>
    <p class="stop" role="alert">{failed}</p>
  {:else if missing}
    <h1 class="sr-only">Skill</h1>
    <EmptyState
      icon="skill"
      title="Skill not found"
      detail="No installed skill has this address."
    />
  {:else if !detail}
    <div class="loading" aria-busy="true">
      <span class="sr-only">Loading the skill…</span>
      {#each { length: 4 }, index (index)}
        <Skeleton block="tight" class="h-7 w-full" />
      {/each}
    </div>
  {:else}
    {@const { skill, instructions, files, findings, tests, versions, ledger, mayApprove } = detail}
    <header>
      <h1><Icon name="skill" size={20} />{skill.name}</h1>
      <p>{skill.description}</p>
      <dl>
        <dt>Source</dt>
        <dd>
          {SOURCES[skill.source]}, installed by {skill.installedBy}
          {ago(skill.installed)}
        </dd>
        <dt>Version</dt>
        <dd><code>{skill.version}</code></dd>
        <dt>Status</dt>
        <dd class:caution={skill.status === 'draft'}>{statusOf(skill)}</dd>
        <dt>Approved for</dt>
        <dd>{approvedFor(skill.scope)}</dd>
        <dt>Approved by</dt>
        <dd>{skill.approvers.join(', ') || MISSING}</dd>
        <dt>What it may do</dt>
        <dd>{mayDo(skill.permissions)}</dd>
      </dl>
    </header>
    <section aria-labelledby="scan">
      <h2 id="scan">What the scan found</h2>
      {#if !findings.some((one) => one.level === 'flag')}
        <p class="quiet">The scan flagged nothing.</p>
      {/if}
      {#if findings.length}
        <ul>
          {#each findings as one, index (index)}
            <li>
              <span class="level" class:caution={one.level === 'flag'}
                ><Icon name={one.level === 'flag' ? 'warning' : 'info'} size={16} />{one.level ===
                'flag'
                  ? 'Flagged'
                  : 'Note'}</span
              >
              <code>{one.file}</code>
              <span>{asWritten(one.text)}</span>
            </li>
          {/each}
        </ul>
      {/if}
    </section>
    <div class="actions">
      {#if skill.status === 'approved'}
        <Button onclick={() => (asking = 'disable')}>Disable</Button>
      {:else if mayApprove}
        <Button variant="primary" onclick={() => (asking = 'approve')}>Approve</Button>
      {/if}
      {#if skill.source !== 'built-in' && skill.source !== 'pack'}
        <Button onclick={() => (asking = 'uninstall')}>Uninstall</Button>
      {/if}
      {#if skill.status !== 'approved' && !mayApprove}
        <p class="quiet">Approving it needs the Skill Approver role.</p>
      {/if}
    </div>
    <Tabs
      label="Skill"
      bind:value={tab}
      tabs={[
        { value: 'instructions', label: 'Instructions' },
        { value: 'files', label: 'Files', count: files.length },
        { value: 'tests', label: 'Tests', count: tests.length },
        { value: 'versions', label: 'Versions', count: versions.length },
        { value: 'ledger', label: 'Ledger', count: ledger.length },
      ]}
    >
      {#snippet panel(item)}
        {#if item.value === 'instructions'}
          {@const parts = partsOf(instructions)}
          <div class="instructions">
            <SegmentedControl
              aria-label="Show SKILL.md"
              bind:value={shown}
              options={[
                { value: 'text', label: 'As text' },
                { value: 'written', label: 'As written' },
              ]}
            />
            {#if shown === 'written'}
              <pre>{asWritten(instructions)}</pre>
            {:else}
              {#if parts.front}<pre>{asWritten(parts.front)}</pre>{/if}
              <AnswerBody html={renderUntrusted(parts.instructions)} oncite={() => {}} />
            {/if}
          </div>
        {:else if item.value === 'files'}
          {#each files as one (one.path)}
            <Disclosure label={one.path} detail={fileSize(one.size)}>
              <pre>{asWritten(one.text)}</pre>
            </Disclosure>
          {/each}
        {:else if item.value === 'tests' && tests.length}
          {#snippet rows()}
            {#each tests as one (one.name)}
              <tr>
                <th scope="row">{one.name}</th>
                {#if one.passed === undefined}
                  <td>Not run</td>
                {:else}
                  <td class={one.passed ? 'ok' : 'stop'}>{one.passed ? 'Passed' : 'Failed'}</td>
                {/if}
              </tr>
            {/each}
          {/snippet}
          {@render table(['Test', 'Result'], rows)}
        {:else if item.value === 'versions'}
          {#snippet rows()}
            {#each versions as one (one.version)}
              <tr>
                <th scope="row"><code>{one.version}</code></th>
                <td class="wraps"><code>{formatHashFull(one.hash)}</code></td>
                <td>{ago(one.installed)}</td>
              </tr>
            {/each}
          {/snippet}
          {@render table(['Version', 'Hash', 'Installed'], rows)}
        {:else if item.value === 'ledger' && ledger.length}
          {#snippet rows()}
            {#each ledger as one (one.seq)}
              <tr>
                <th scope="row"><Link href={`/ledger?at=${one.seq}`}>{one.seq}</Link></th>
                <td><code>{one.type}</code></td>
                <td>{ago(new Date(one.at))}</td>
                <td>{one.actor}</td>
              </tr>
            {/each}
          {/snippet}
          {@render table(['Entry', 'Type', 'When', 'By'], rows)}
        {:else}
          <p class="quiet">
            {item.value === 'tests' ? 'This skill has no tests.' : 'No ledger entries yet.'}
          </p>
        {/if}
      {/snippet}
    </Tabs>
    {#if asking === 'approve'}
      <ApproveDialog {skill} onapproved={approved} onclose={() => (asking = undefined)} />
    {/if}
    <ConfirmDialog
      open={asking === 'disable'}
      title={`Disable ${skill.name} ${skill.version}?`}
      message="Nobody can use it until it's approved again. This writes the ledger entry skill.disable."
      confirmLabel="Disable"
      onconfirm={() => disable(skill.id)}
      oncancel={() => (asking = undefined)}
    />
    <ConfirmDialog
      open={asking === 'uninstall'}
      title={`Uninstall ${skill.name} ${skill.version}?`}
      message="Its files go, and only installing it brings it back. This writes the ledger entry skill.uninstall."
      confirmLabel="Uninstall"
      onconfirm={() => uninstall(skill)}
      oncancel={() => (asking = undefined)}
    />
  {/if}
</div>

<style>
  .skill {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-6);
    inline-size: 100%;
    max-inline-size: 1040px;
    margin-inline: auto;
    padding: var(--spacing-6) var(--spacing-4) var(--spacing-12);
  }

  h1 {
    display: flex;
    align-items: center;
    gap: var(--spacing-2);
    margin: 0;
    font-size: var(--text-title);
  }

  h2 {
    margin: 0;
    font-size: var(--text-ui);
  }

  p,
  dd {
    margin: 0;
  }

  .back {
    font-size: var(--text-small);
  }

  header p {
    margin-block-start: var(--spacing-1);
    color: var(--color-ink-2);
  }

  /* Label and value, as the pack detail's header. */
  dl {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    gap: var(--spacing-1) var(--spacing-4);
    margin: var(--spacing-3) 0 0;
  }

  dt,
  .quiet {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  .loading,
  section,
  .instructions {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
  }

  .instructions {
    align-items: flex-start;
    gap: var(--spacing-4);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--spacing-2);
  }

  ul {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--spacing-1) var(--spacing-3);
  }

  .level {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-1);
  }

  /* The whole file: long lines wrap, so nothing sits out of sight to the side. */
  pre {
    box-sizing: border-box;
    inline-size: 100%;
    margin: 0;
    padding: var(--spacing-3);
    border-radius: var(--radius-inset);
    background-color: var(--color-code-ground);
    color: var(--color-code-ink);
    font-size: var(--text-small);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .scroll {
    overflow-x: auto;
  }

  /* Compact tables (design system: 28 px rows, small type). */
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

  .wraps {
    white-space: normal;
  }

  .ok {
    color: var(--color-ok);
  }

  .caution {
    color: var(--color-caution);
  }

  .stop {
    color: var(--color-stop);
  }
</style>
