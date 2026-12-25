// Registers the stored-locale strategy before any message renders.
import '$lib/i18n/locale';
import { resolve } from '$app/paths';
import { redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { LayoutLoad } from './$types';

// A static single-page app served by 4ce-server (ADR-0035 §2): no server rendering, no prerendering.
export const ssr = false;
export const prerender = false;

// Who is signed in, and the sidebar's chat list (web-data-contract.md). Everything but the
// sign-in page, the design reference and the verification page needs a signed-in person: a QR code
// on a deliverable opens the verification page for anyone who scans it (web-screens.md). An account
// waiting for approval gets those pages and /waiting, nothing else: the server would refuse it.
export const load: LayoutLoad = async ({ route, url, untrack, fetch }) => {
  const open =
    route.id === '/auth' ||
    route.id === '/error' ||
    route.id === '/verify/[fingerprint]' ||
    route.id?.startsWith('/ui');
  const user = await data.currentUser(fetch);
  if (!user && !open) {
    // Where signing in comes back to, without the base path (return-path.ts puts it back). Read
    // untracked, so the load doesn't run again on every change of address.
    const from = untrack(() => url.pathname.slice(resolve('/').length - 1) + url.search);
    // Home is where signing in leads anyway, and the waiting page is nowhere to come back to.
    const home = from === '/' || route.id === '/waiting';
    redirect(307, home ? '/auth' : `/auth?return=${encodeURIComponent(from)}`);
  }
  const pending = user?.role === 'pending';
  if (pending && !open && route.id !== '/waiting') redirect(307, '/waiting');
  if (user && !pending && route.id === '/waiting') redirect(307, '/');
  return { user, chats: user && !pending ? await data.listChats() : [] };
};
