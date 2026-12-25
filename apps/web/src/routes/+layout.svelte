<script lang="ts">
  import Toaster from '$lib/ui/components/Toaster.svelte';
  import '../app.css';
  import { onMount } from 'svelte';
  import { invalidateAll, onNavigate } from '$app/navigation';
  import { page } from '$app/state';
  import { sessionEvents } from '$lib/data';
  import AppShell from '$lib/ui/components/AppShell.svelte';
  import { removeSplash } from '$lib/ui/splash';
  import type { LayoutProps } from './$types';

  let { children, data }: LayoutProps = $props();

  onMount(removeSplash);

  // The server refused a call because the session changed under the page: run the load again,
  // which sends an ended session to sign-in and a waiting account to its page, and takes someone no
  // longer an Admin off the admin pages.
  onMount(() => {
    const reload = () => void invalidateAll();
    sessionEvents.addEventListener('change', reload);
    return () => sessionEvents.removeEventListener('change', reload);
  });

  // Routes crossfade where the browser has view transitions (ADR-0042). Only the page is named,
  // and only while it changes, so the sidebar stays still and nothing is restacked at rest.
  onNavigate((navigation) => {
    if (!document.startViewTransition) return;
    if (navigation.from?.url.pathname === navigation.to?.url.pathname) return;
    const root = document.documentElement;
    return new Promise((resolve) => {
      root.setAttribute('data-routing', '');
      const transition = document.startViewTransition(async () => {
        resolve();
        await navigation.complete;
      });
      void transition.finished.finally(() => root.removeAttribute('data-routing'));
    });
  });

  // The design reference draws its own page, as does the waiting page, and the verification page
  // for someone signed out or waiting for approval, who has no app; every other screen sits in the
  // app shell.
  const bare = $derived(
    page.route.id === '/auth' ||
      page.route.id === '/error' ||
      page.route.id === '/waiting' ||
      (page.route.id === '/verify/[fingerprint]' && (!data.user || data.user.role === 'pending')) ||
      (page.route.id?.startsWith('/ui') ?? false),
  );
</script>

{#if bare}
  {@render children()}
{:else}
  <AppShell chats={data.chats} userName={data.user?.name ?? ''} user={data.user}
    >{@render children()}</AppShell
  >
{/if}

<Toaster />
