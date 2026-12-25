// Registers the stored-locale strategy before any message renders.
import '$lib/i18n/locale';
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
export const load: LayoutLoad = async ({ route, fetch }) => {
  const open =
    route.id === '/auth' ||
    route.id === '/error' ||
    route.id === '/verify/[fingerprint]' ||
    route.id?.startsWith('/ui');
  const user = await data.currentUser(fetch);
  if (!user && !open) redirect(307, '/auth');
  const pending = user?.role === 'pending';
  if (pending && !open && route.id !== '/waiting') redirect(307, '/waiting');
  if (user && !pending && route.id === '/waiting') redirect(307, '/');
  return { user, chats: user && !pending ? await data.listChats() : [] };
};
