<script lang="ts">
  // The waiting page (web-screens.md, /waiting), in the look of the backend-required page (entry
  // look E3): an account with no role yet gets no app. Check again reruns the root load, which
  // opens the app once an Admin has given the account a role.
  import { goto, invalidateAll } from '$app/navigation';
  import { resolve } from '$app/paths';
  import { data } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import { toast } from '$lib/ui/toast.svelte';

  async function signOut() {
    try {
      await data.signOut();
    } catch (error) {
      // The server still has the session, so say why and stay signed in.
      toast(error instanceof Error ? error.message : String(error), 'error');
      return;
    }
    await goto(resolve('/auth'), { invalidateAll: true });
  }
</script>

<svelte:head><title>{m.app_name()}</title></svelte:head>

<main>
  <h1>{m.waiting_title()}</h1>
  <p>{m.waiting_body()}</p>
  <div class="actions">
    <button type="button" class="check" onclick={() => invalidateAll()}
      >{m.waiting_check_again()}</button
    >
    <button type="button" class="out" onclick={signOut}>{m.sign_out()}</button>
  </div>
</main>

<style>
  main {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-block-size: 100dvh;
    padding-inline: var(--spacing-6);
    padding-block-end: 176px;
    text-align: center;
  }

  h1 {
    font-size: 24px;
    font-weight: 400;
    line-height: 32px;
  }

  p {
    max-inline-size: 448px;
    margin-block-start: var(--spacing-4);
    font-size: 14px;
    line-height: 20px;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: var(--spacing-2);
    margin-block-start: var(--spacing-6);
  }

  button {
    padding: var(--spacing-2) 20px;
    border-radius: var(--radius-pill);
    font-size: 14px;
  }

  .check {
    background-color: var(--color-gray-100);
    color: var(--color-black);
  }

  .check:hover {
    background-color: var(--color-gray-200);
  }

  .out:hover {
    background-color: color-mix(in srgb, currentcolor 10%, transparent);
  }

  button:focus-visible {
    outline: none;
    box-shadow: var(--shadow-focus);
  }
</style>
