<script lang="ts" module>
  import type { AccessRole, RunPack } from '$lib/data';
  import { working } from '$lib/ui/working-pack.svelte';

  /** The plan's access roles in its order (§7.3), with their core names. */
  export const ACCESS_ROLES: [AccessRole, string][] = [
    ['admin', 'Admin'],
    ['author', 'Author'],
    ['reviewer', 'Reviewer'],
    ['viewer', 'Viewer'],
    ['auditor', 'Auditor'],
    ['pack-author', 'Pack Author'],
    ['pack-approver', 'Pack Approver'],
    ['skill-approver', 'Skill Approver'],
  ];

  /**
   * A role in a pack's name: the pack a run was asked under when one is given, else the working
   * pack. One the pack doesn't rename keeps the core name.
   */
  export const roleName = (role: AccessRole, pack?: RunPack) =>
    (pack ? pack.roles : working.pack?.vocabulary.roles)?.[role] ??
    ACCESS_ROLES.find(([one]) => one === role)?.[1] ??
    role;
</script>

<script lang="ts">
  // Access roles (web-screens.md, /admin/users; WP-UI-15): who holds which of the plan's access
  // roles, in the working pack's names for them, and who can't sign in. Each change goes to the
  // data source, which writes a config.change ledger entry; the entry written, or the refusal's
  // reason, shows above the table. A person with no role is waiting for approval, which giving
  // them one grants.
  import type { DataSource, UserAccess } from '$lib/data';
  import { getLocale } from '$lib/i18n/generated/runtime.js';
  import { formatAgo, toIntlLocale } from '$lib/ui/format';
  import Button from './Button.svelte';
  import Checkbox from './Checkbox.svelte';
  import ConfirmDialog from './ConfirmDialog.svelte';
  import Dialog from './Dialog.svelte';

  let { source }: { source: DataSource } = $props();

  const locale = toIntlLocale(getLocale());

  let people = $state<UserAccess[]>([]);
  let editing = $state<UserAccess>();
  let open = $state(false);
  let chosen = $state<AccessRole[]>([]);
  let locking = $state<UserAccess>();
  let outcome = $state<{ refused: boolean; text: string }>();

  const refused = (error: unknown) => {
    outcome = { refused: true, text: error instanceof Error ? error.message : String(error) };
  };

  async function load() {
    try {
      people = await source.listAccess();
    } catch (error) {
      refused(error);
    }
  }

  $effect(() => {
    void load();
  });

  const renamed = (role: AccessRole) => working.pack?.vocabulary.roles?.[role] !== undefined;
  const named = (roles: AccessRole[]) =>
    ACCESS_ROLES.filter(([role]) => roles.includes(role))
      .map(([role]) => roleName(role))
      .join(', ');

  async function change(
    run: () => Promise<{ person: UserAccess; ledger?: number }>,
    said: (person: UserAccess) => string,
  ) {
    try {
      const { person, ledger } = await run();
      people = people.map((one) => (one.id === person.id ? person : one));
      // Without a number nothing was written, so no entry is claimed.
      const entry = ledger === undefined ? '' : `: ledger entry ${ledger} (config.change)`;
      outcome = { refused: false, text: `${said(person)}${entry}.` };
    } catch (error) {
      // The list may be out of date (the person gone, say): read it again, then say why.
      await load();
      refused(error);
    }
  }

  function edit(person: UserAccess) {
    editing = person;
    chosen = [...person.roles];
    open = true;
  }

  async function save() {
    open = false;
    const person = editing;
    if (!person) return;
    const roles = ACCESS_ROLES.map(([role]) => role).filter((role) => chosen.includes(role));
    // The server records nothing for the roles already held, so nothing is sent.
    if (roles.length === person.roles.length && roles.every((one) => person.roles.includes(one))) {
      const text = `No change to ${person.name}'s access roles: nothing recorded.`;
      outcome = { refused: false, text };
      return;
    }
    await change(
      () => source.setAccessRoles(person.id, roles),
      (one) => `${one.name}'s access roles are saved`,
    );
  }

  async function lock() {
    const person = locking;
    locking = undefined;
    if (!person) return;
    await change(
      () => source.setLocked(person.id, !person.locked),
      (one) => `${one.name} is ${one.locked ? 'locked' : 'unlocked'}`,
    );
  }
</script>

<div class="access">
  {#if outcome}
    <p
      class="outcome"
      role={outcome.refused ? 'alert' : 'status'}
      data-refused={outcome.refused || undefined}
    >
      {outcome.text}
    </p>
  {/if}
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th scope="col">Person</th>
          <th scope="col">Access roles</th>
          <th scope="col">Groups</th>
          <th scope="col">Last sign-in</th>
          <th scope="col">Locked</th>
          <th scope="col"><span class="sr-only">Actions</span></th>
        </tr>
      </thead>
      <tbody>
        {#each people as one (one.id)}
          <tr>
            <th scope="row">
              <span class="who">{one.name} <span class="quiet">{one.email}</span></span>
            </th>
            <td>{named(one.roles) || 'Waiting for approval'}</td>
            <td>{one.groups.length ? one.groups.join(', ') : 'No groups'}</td>
            <td>
              {#if one.lastSignIn}
                <time datetime={one.lastSignIn.toISOString()}
                  >{formatAgo(one.lastSignIn, { locale })}</time
                >
              {:else}Never{/if}
            </td>
            <td
              >{#if one.locked}<span class="caution">Locked</span>{:else}Can sign in{/if}</td
            >
            <td>
              <span class="actions">
                <Button
                  size="small"
                  aria-label={`Edit roles for ${one.name}`}
                  onclick={() => edit(one)}>Edit roles</Button
                >
                <Button
                  size="small"
                  aria-label={`${one.locked ? 'Unlock' : 'Lock'} ${one.name}`}
                  onclick={() => (locking = one)}>{one.locked ? 'Unlock' : 'Lock'}</Button
                >
              </span>
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</div>

<!-- Two people may share a name, so both dialogs give the person's email as well. -->
<Dialog
  bind:open
  title={editing ? `Access roles for ${editing.name}` : 'Access roles'}
  description={editing?.email}
  closeLabel="Close"
  size="small"
>
  <div class="roles">
    {#each ACCESS_ROLES as [role, label] (role)}
      <Checkbox
        label={roleName(role)}
        description={renamed(role) ? label : undefined}
        checked={chosen.includes(role)}
        onCheckedChange={(on) =>
          (chosen = on ? [...chosen, role] : chosen.filter((one) => one !== role))}
      />
    {/each}
  </div>
  {#snippet actions({ close })}
    <Button variant="primary" onclick={save}>Save roles</Button>
    <Button onclick={close}>Cancel</Button>
  {/snippet}
</Dialog>

<ConfirmDialog
  open={locking !== undefined}
  title={locking ? `${locking.locked ? 'Unlock' : 'Lock'} ${locking.name}?` : ''}
  message={locking
    ? `${locking.email} ${locking.locked ? 'will be able to sign in again' : "won't be able to sign in until unlocked"}. This writes the ledger entry config.change.`
    : ''}
  confirmLabel={locking?.locked ? 'Unlock' : 'Lock'}
  onconfirm={lock}
  oncancel={() => (locking = undefined)}
/>

<style>
  .access {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-4);
  }

  .outcome {
    margin: 0;
    color: var(--color-ok);
    font-size: var(--text-small);
  }

  .outcome[data-refused] {
    color: var(--color-stop);
  }

  /* Positioned, so the hidden Actions label (absolute) scrolls with the table rather than widen the
     page. */
  .scroll {
    position: relative;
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
    font-size: var(--text-small);
    font-weight: normal;
  }

  .caution {
    color: var(--color-caution);
  }

  .actions {
    display: inline-flex;
    gap: var(--spacing-2);
  }

  .roles {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
  }
</style>
