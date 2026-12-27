<script lang="ts">
  // The sign-in page (entry look E1): the ground, the corner mark at 40 px and the sign-in card.
  // A server with no account yet shows the first-account form instead, and one that takes sign-ups
  // offers a new account.
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { data, FieldError, ServerError } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import Logomark from '$lib/ui/components/Logomark.svelte';
  import SignInForm, { type SignInMode } from '$lib/ui/components/SignInForm.svelte';
  import { playIntro } from '$lib/ui/intro';
  import { returnPath } from './return-path';

  let mode = $state<SignInMode>('sign-in');
  let canSignUp = $state(false);

  $effect(() => {
    void data
      .setupStatus()
      .then(({ firstAccount, signUp }) => {
        if (firstAccount) mode = 'first-account';
        canSignUp = signUp;
      })
      // A server that can't be asked leaves sign-in showing, where submitting says why.
      .catch(() => undefined);
  });

  async function submit({
    name,
    email,
    password,
    code = '',
  }: {
    name: string;
    email: string;
    password: string;
    code?: string;
  }) {
    if (mode === 'first-account')
      await data.createFirstAccount(name, email, password, code).catch((failure: unknown) => {
        // Someone else set the server up first, so only signing in is left. The form says why.
        if (failure instanceof ServerError && failure.code === 'setup_done') mode = 'sign-in';
        throw failure;
      });
    else if (mode === 'sign-up')
      await data.signUp(name, email, password).catch((failure: unknown) => {
        // The server's state changed since the page asked: show the form that can still work.
        if (!(failure instanceof ServerError)) throw failure;
        if (failure.code === 'signup_closed') {
          mode = 'sign-in';
          canSignUp = false;
        }
        if (failure.code === 'setup_needed') {
          mode = 'first-account';
          // The blank setup code is what is missing now, so it is the field to mark.
          throw new FieldError('code', failure.message);
        }
        throw failure;
      });
    else await data.signIn(email, password);
    // The intro covers the switch into the app and lands on the sidebar logo (entry look E4).
    playIntro();
    await goto(returnPath(page.url.searchParams.get('return')), { invalidateAll: true });
  }
</script>

<svelte:head><title>{m.app_name()}</title></svelte:head>

<div class="page">
  <span class="corner"><Logomark size={24} /></span>
  <main class="column">
    <SignInForm
      {mode}
      product={m.app_name()}
      onsubmit={submit}
      onswitch={(next) => (mode = next)}
      {canSignUp}
    />
  </main>
</div>

<style>
  .page {
    position: relative;
    min-block-size: 100dvh;
    background-color: var(--color-white);
    color: var(--color-black);
  }

  :global([data-theme='dark']) .page {
    background-color: var(--color-black);
    color: var(--color-white);
  }

  .corner {
    position: fixed;
    inset-block-start: 40px;
    inset-inline-start: 40px;
    z-index: 50;
    display: inline-flex;
  }

  .column {
    display: flex;
    flex-direction: column;
    min-block-size: 100dvh;
    padding-inline: 40px;
  }
</style>
